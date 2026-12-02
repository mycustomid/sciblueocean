<?php
/* Sign-in and staff accounts. */
declare(strict_types=1);

const DUMMY_HASH = '$argon2id$v=19$m=65536,t=3,p=1$STZ1MzVKeW45a0d0ZDlKVQ$Jyzy0jtlG87CPbJV9hzThuQLLjOj7aj70u5JPZddEBU';

function login_blocked(float $seconds = 900): never
{
    header('Retry-After: ' . max(1, (int)$seconds));
    fail('Too many failed attempts. Try again later.', 429);
}

function sign_in(): never
{
    $payload = body();
    $username = mb_substr(mb_strtolower(trim(text($payload['username'] ?? null))), 0, 254);
    $password = text($payload['password'] ?? null);
    /* The write lock serialises checking and failure counting, so guesses cannot outrun the limit. */
    $outcome = tx(function () use ($username, $password) {
        $now = microtime(true);
        run('DELETE FROM login_failures WHERE window_start<? AND blocked_until<=?', [$now - 900, $now]);
        $buckets = [digest('login-account:' . $username), digest('login-ip:' . client_ip())];
        if (scalar('SELECT 1 FROM login_ip_bans WHERE ip_hash=?', [$buckets[1]])) { return ['banned']; }
        foreach ($buckets as $bucket) {
            $row = one('SELECT * FROM login_failures WHERE bucket=?', [$bucket]);
            if ($row && $row['blocked_until'] > $now) { return ['blocked', $row['blocked_until'] - $now + 1]; }
        }
        $user = one('SELECT * FROM staff_users WHERE username=? AND active=1', [$username]);
        $valid = strlen($password) <= 1024 && mb_strlen($password) <= 256 && password_verify($password, $user['password_hash'] ?? DUMMY_HASH);
        if (!$valid || !$user) {
            $blocked = false;
            run('INSERT INTO login_ip_failures VALUES(?,1) ON CONFLICT(ip_hash) DO UPDATE SET failures=failures+1', [$buckets[1]]);
            $failures = scalar('SELECT failures FROM login_ip_failures WHERE ip_hash=?', [$buckets[1]]);
            foreach ($buckets as $bucket) {
                $row = one('SELECT * FROM login_failures WHERE bucket=?', [$bucket]);
                $recent = $row && $row['window_start'] > $now - 900;
                $count = $recent ? $row['failures'] + 1 : 1;
                $started = $recent ? $row['window_start'] : $now;
                $until = $count >= 10 ? $now + 900 : 0;
                $blocked = $blocked || $until > 0;
                run('INSERT INTO login_failures VALUES(?,?,?,?) ON CONFLICT(bucket) DO UPDATE SET failures=excluded.failures,window_start=excluded.window_start,blocked_until=excluded.blocked_until', [$bucket, $count, $started, $until]);
            }
            if ($failures >= 10) { run('INSERT OR IGNORE INTO login_ip_bans(ip_hash,created_at) VALUES(?,?)', [$buckets[1], $now]); }
            security_audit($username, 'login_failed');
            if (scalar('SELECT 1 FROM login_ip_bans WHERE ip_hash=?', [$buckets[1]])) {
                security_audit($username, 'login_ip_permanently_banned');
                return ['banned'];
            }
            return $blocked ? ['blocked', 900] : ['invalid'];
        }
        run('DELETE FROM staff_sessions WHERE token_hash=? OR expires<?', [digest((string)($_COOKIE[COOKIE] ?? '')), $now]);
        [$raw, $csrf] = new_session($user);
        security_audit($username, 'login_password_verified');
        return ['ok', $raw, $csrf, $user['role']];
    });
    if ($outcome[0] === 'banned') { reply(['error' => 'This IP is permanently blocked. Contact your administrator.', 'code' => 'IP_PERMANENTLY_BLOCKED'], 403); }
    if ($outcome[0] === 'blocked') { login_blocked($outcome[1]); }
    if ($outcome[0] === 'invalid') { fail('Invalid credentials', 401); }
    [, $raw, $csrf, $role] = $outcome;
    send_cookie($raw, time() + ABSOLUTE);
    reply(['ok' => true, 'authenticated' => true, 'csrf' => $csrf, 'username' => $username, 'role' => $role, 'property' => 'MIAGUE', 'views' => views_for($role)]);
}

function check_username(mixed $value): string
{
    $name = mb_strtolower(trim(text($value)));
    $plain = matches('[a-z0-9][a-z0-9_.-]{2,63}', $name);
    $email = matches('[a-z0-9.!#$%&*+\/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}', $name);
    if (length($name) > 254 || !($plain || $email)) { throw new Invalid('Use a 3–64 character username or a valid email identifier'); }
    return $name;
}
function check_password(mixed $value): string
{
    if (!is_string($value) || mb_strlen($value) < 16 || mb_strlen($value) > 256) { throw new Invalid('Password must contain 16–256 characters'); }
    return $value;
}
function hash_password(string $password): string { return password_hash($password, PASSWORD_ARGON2ID, ARGON); }
function end_sessions(int $userId): void
{
    run('UPDATE staff_users SET epoch=epoch+1 WHERE id=?', [$userId]);
    run('DELETE FROM staff_sessions WHERE user_id=?', [$userId]);
}
function list_users(): array
{
    return array_map(fn($r) => ['id' => $r['id'], 'username' => $r['username'], 'role' => $r['role'], 'active' => (bool)$r['active']],
        rows('SELECT id,username,role,active FROM staff_users ORDER BY active DESC,role,username'));
}
function user_by(string $field, mixed $value): array
{
    foreach (list_users() as $row) { if ($row[$field] === $value) { return $row; } }
    throw new NotFound('Staff account not found');
}

/* Call inside tx(). */
function create_user(array $payload, string $actor): array
{
    $name = check_username($payload['username'] ?? null);
    $password = check_password($payload['password'] ?? null);
    $role = $payload['role'] ?? null;
    if (!in_array($role, ROLES, true)) { throw new Invalid('Unknown role'); }
    if (scalar('SELECT 1 FROM staff_users WHERE username=?', [$name])) { throw new Invalid('This username already exists'); }
    run('INSERT INTO staff_users(username,password_hash,role) VALUES(?,?,?)', [$name, hash_password($password), $role]);
    security_audit($actor, "account_created:$name:$role");
    return user_by('username', $name);
}

/* Call inside tx(). action: password, role or active. */
function update_user(array $payload, int $actorId, string $actor): array
{
    $id = $payload['id'] ?? null;
    $action = $payload['action'] ?? null;
    if (!is_int($id)) { throw new Invalid('Unknown account'); }
    $row = one('SELECT * FROM staff_users WHERE id=?', [$id]);
    if (!$row) { throw new NotFound('Staff account not found'); }
    if ($id === $actorId) { throw new Invalid('Use "Change my password" for your own account'); }
    $value = $payload['value'] ?? null;
    if ($action === 'password') {
        run('UPDATE staff_users SET password_hash=? WHERE id=?', [hash_password(check_password($payload['password'] ?? null)), $id]);
        run('DELETE FROM login_failures');
        $detail = 'password_reset';
    } elseif ($action === 'role') {
        if (!in_array($value, ROLES, true)) { throw new Invalid('Unknown role'); }
        run('UPDATE staff_users SET role=? WHERE id=?', [$value, $id]);
        $detail = "role:{$row['role']}->$value";
    } elseif ($action === 'active') {
        if (!is_bool($value)) { throw new Invalid('Active must be true or false'); }
        run('UPDATE staff_users SET active=? WHERE id=?', [(int)$value, $id]);
        $detail = $value ? 'enabled' : 'disabled';
    } else {
        throw new Invalid('Unknown action');
    }
    if (!scalar("SELECT 1 FROM staff_users WHERE role='owner' AND active=1")) { throw new Invalid('At least one active owner account is required'); }
    end_sessions($id);
    security_audit($actor, "account_$detail:{$row['username']}");
    return user_by('id', $id);
}

/* Call inside tx(). */
function change_own_password(int $userId, array $payload): array
{
    $row = one('SELECT * FROM staff_users WHERE id=? AND active=1', [$userId]);
    if (!$row) { throw new NotFound('Staff account not found'); }
    $current = $payload['current_password'] ?? null;
    if (!is_string($current) || mb_strlen($current) > 256 || !password_verify($current, $row['password_hash'])) { throw new Invalid('Current password is incorrect'); }
    $new = check_password($payload['new_password'] ?? null);
    if ($new === $current) { throw new Invalid('Choose a password different from the current one'); }
    run('UPDATE staff_users SET password_hash=? WHERE id=?', [hash_password($new), $userId]);
    end_sessions($userId);
    security_audit($row['username'], 'password_changed');
    return one('SELECT * FROM staff_users WHERE id=?', [$userId]);
}

function clear_login_blocks(string $actor): int
{
    $cleared = (int)scalar('SELECT count(*) FROM login_ip_bans');
    run('DELETE FROM login_ip_bans');
    run('DELETE FROM login_ip_failures');
    run('DELETE FROM login_failures');
    security_audit($actor, "login_blocks_cleared:$cleared");
    return $cleared;
}
