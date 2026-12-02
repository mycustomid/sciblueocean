"""Staff accounts managed from the Studio.

Callers must enforce authentication, CSRF and the owner role (except for a
person changing their own password). Every change ends the affected sessions.
"""
import re

from argon2.exceptions import InvalidHashError, VerificationError

USERNAME = re.compile(r'[a-z0-9][a-z0-9_.-]{2,63}')
EMAIL = re.compile(r'[a-z0-9.!#$%&*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}')
MIN_PASSWORD, MAX_PASSWORD = 16, 256


def check_username(value):
    name = str(value or '').strip().lower()
    if len(name) > 254 or not (USERNAME.fullmatch(name) or EMAIL.fullmatch(name)):
        raise ValueError('Use a 3–64 character username or a valid email identifier')
    return name


def check_password(value):
    if not isinstance(value, str) or not MIN_PASSWORD <= len(value) <= MAX_PASSWORD:
        raise ValueError('Password must contain 16–256 characters')
    return value


def _audit(cx, actor, action, now):
    cx.execute('INSERT INTO staff_security_audit(username,action,created_at) VALUES(?,?,?)', (actor, action, now))


def _end_sessions(cx, user_id):
    cx.execute('UPDATE staff_users SET epoch=epoch+1 WHERE id=?', (user_id,))
    cx.execute('DELETE FROM staff_sessions WHERE user_id=?', (user_id,))


def list_users(cx):
    return [{'id': row['id'], 'username': row['username'], 'role': row['role'], 'active': bool(row['active'])}
            for row in cx.execute('SELECT id,username,role,active FROM staff_users ORDER BY active DESC,role,username')]


def create_user(cx, hasher, roles, payload, actor, now):
    name = check_username(payload.get('username'))
    password = check_password(payload.get('password'))
    role = payload.get('role')
    if role not in roles:
        raise ValueError('Unknown role')
    if cx.execute('SELECT 1 FROM staff_users WHERE username=?', (name,)).fetchone():
        raise ValueError('This username already exists')
    cx.execute('INSERT INTO staff_users(username,password_hash,role) VALUES(?,?,?)', (name, hasher.hash(password), role))
    _audit(cx, actor, f'account_created:{name}:{role}', now)
    return next(row for row in list_users(cx) if row['username'] == name)


def update_user(cx, hasher, roles, payload, actor_id, actor, now):
    """action: password, role (value) or active (value)."""
    user_id, action = payload.get('id'), payload.get('action')
    if type(user_id) is not int:
        raise ValueError('Unknown account')
    row = cx.execute('SELECT * FROM staff_users WHERE id=?', (user_id,)).fetchone()
    if not row:
        raise LookupError('Staff account not found')
    if user_id == actor_id:
        raise ValueError('Use "Change my password" for your own account')
    value = payload.get('value')
    if action == 'password':
        encoded = hasher.hash(check_password(payload.get('password')))
        cx.execute('UPDATE staff_users SET password_hash=? WHERE id=?', (encoded, user_id))
        cx.execute('DELETE FROM login_failures')
        detail = 'password_reset'
    elif action == 'role':
        if value not in roles:
            raise ValueError('Unknown role')
        cx.execute('UPDATE staff_users SET role=? WHERE id=?', (value, user_id))
        detail = f'role:{row["role"]}->{value}'
    elif action == 'active':
        if type(value) is not bool:
            raise ValueError('Active must be true or false')
        cx.execute('UPDATE staff_users SET active=? WHERE id=?', (int(value), user_id))
        detail = 'enabled' if value else 'disabled'
    else:
        raise ValueError('Unknown action')
    if not cx.execute("SELECT 1 FROM staff_users WHERE role='owner' AND active=1").fetchone():
        raise ValueError('At least one active owner account is required')
    _end_sessions(cx, user_id)
    _audit(cx, actor, f'account_{detail}:{row["username"]}', now)
    return next(item for item in list_users(cx) if item['id'] == user_id)


def change_own_password(cx, hasher, user_id, payload, now):
    row = cx.execute('SELECT * FROM staff_users WHERE id=? AND active=1', (user_id,)).fetchone()
    if not row:
        raise LookupError('Staff account not found')
    current = payload.get('current_password')
    try:
        valid = isinstance(current, str) and len(current) <= MAX_PASSWORD and hasher.verify(row['password_hash'], current)
    except (VerificationError, InvalidHashError):
        valid = False
    if not valid:
        raise ValueError('Current password is incorrect')
    new = check_password(payload.get('new_password'))
    if new == current:
        raise ValueError('Choose a password different from the current one')
    cx.execute('UPDATE staff_users SET password_hash=? WHERE id=?', (hasher.hash(new), user_id))
    _end_sessions(cx, user_id)
    _audit(cx, row['username'], 'password_changed', now)
    return dict(cx.execute('SELECT * FROM staff_users WHERE id=?', (user_id,)).fetchone())


def clear_login_blocks(cx, actor, now):
    cleared = cx.execute('SELECT count(*) FROM login_ip_bans').fetchone()[0]
    cx.execute('DELETE FROM login_ip_bans')
    cx.execute('DELETE FROM login_ip_failures')
    cx.execute('DELETE FROM login_failures')
    _audit(cx, actor, f'login_blocks_cleared:{cleared}', now)
    return cleared
