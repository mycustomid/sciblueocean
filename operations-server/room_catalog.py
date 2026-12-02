"""Manager-maintained labels for the rooms of every residence.

Callers must enforce manager-only access and CSRF before invoking write_room.
Stable room numbers remain authoritative for assignment and conflict checks.
"""
from datetime import datetime, timezone

def migrate(cx):
    cx.execute('''CREATE TABLE IF NOT EXISTS room_catalog (
        room_number TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )''')

def list_rooms(cx):
    from pricing import PROPERTY_CODES, room_codes
    stored = {row['room_number']: dict(row) for row in cx.execute(
        'SELECT room_number,display_name,updated_at FROM room_catalog')}
    return [stored.get(number, {
        'room_number': number, 'display_name': f"Chambre {number.rsplit('-', 1)[1]}",
        'updated_at': None}) for code in PROPERTY_CODES for number in room_codes(cx, code)]

def write_room(cx, payload, actor):
    number = str(payload.get('room_number', ''))
    name = str(payload.get('display_name', '')).strip()
    from pricing import valid_room
    if not valid_room(cx, number, number.split('-')[0]):
        raise ValueError('Unknown room')
    if not 1 <= len(name) <= 80 or any(ord(c) < 32 for c in name):
        raise ValueError('Room name must contain 1 to 80 characters')
    now = datetime.now(timezone.utc).isoformat()
    cx.execute('''INSERT INTO room_catalog(room_number, display_name, updated_at)
                  VALUES(?,?,?) ON CONFLICT(room_number) DO UPDATE SET
                  display_name=excluded.display_name, updated_at=excluded.updated_at''',
               (number, name, now))
    cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)',
               (actor, 'room:rename', 'room', number, now))
    return {'room_number':number, 'display_name':name, 'updated_at':now}
