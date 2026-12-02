"""Owner switch and room count per building.

Callers must enforce owner-only access and CSRF before invoking write_property.
Disabled means the public cannot order; existing reservations stay manageable.
Miague is booked per night, Ebène and Amara per month. Staff confirm a request
and assign a room before the guest pays.
"""
from datetime import datetime, timezone

from pricing import MAX_UNITS, MONTHLY_RATE_XAF

NAMES = {'MIAGUE': 'Résidence Miague', 'EBENE': 'Résidence Ebène', 'AMARA': 'Résidence Amara'}


def list_properties(cx):
    stored = {row['code']: row for row in cx.execute('SELECT code,enabled,units,updated_at FROM properties')}
    return [{'code': code, 'name': name, 'enabled': bool(stored[code]['enabled']), 'units': stored[code]['units'],
             'billing': 'monthly' if code in MONTHLY_RATE_XAF else 'nightly',
             'monthly_rate_xaf': MONTHLY_RATE_XAF.get(code), 'updated_at': stored[code]['updated_at']}
            for code, name in NAMES.items()]


def public_properties(cx):
    return [{key: row[key] for key in ('code', 'name', 'enabled', 'units', 'billing', 'monthly_rate_xaf')}
            for row in list_properties(cx)]


def _minimum_units(cx, code, today):
    """Fewest units that still honour every current and future reservation."""
    highest, events = 0, {}
    query = '''SELECT checkin,checkout,room_number,status FROM bookings WHERE property=?
        AND status IN ('pending','confirmed','checked_in') AND (checkout>? OR status='checked_in')'''
    for row in cx.execute(query, (code, today)):
        if row['room_number']:
            highest = max(highest, int(row['room_number'].rsplit('-', 1)[1]))
        events[row['checkin']] = events.get(row['checkin'], 0) + 1
        events[row['checkout']] = events.get(row['checkout'], 0) - 1
    active = peak = 0
    for day in sorted(events):
        active += events[day]
        peak = max(peak, active)
    return max(highest, peak)


def write_property(cx, payload, actor, today):
    code = str(payload.get('code', ''))
    if code not in NAMES:
        raise ValueError('Unknown property')
    enabled = payload.get('enabled')
    if type(enabled) is not bool:
        raise ValueError('Enabled must be true or false')
    units = payload.get('units')
    if type(units) is not int or not 0 <= units <= MAX_UNITS:
        raise ValueError(f'Units must be a whole number from 0 to {MAX_UNITS}')
    if enabled and units < 1:
        raise ValueError('An enabled building needs at least 1 room')
    # Miague always keeps one room; the others may return to zero while empty.
    minimum = max(_minimum_units(cx, code, today), 1 if code == 'MIAGUE' else 0)
    if units < minimum:
        raise ValueError(f'Current reservations need at least {minimum} rooms')
    before = cx.execute('SELECT enabled,units FROM properties WHERE code=?', (code,)).fetchone()
    now = datetime.now(timezone.utc).isoformat()
    cx.execute('UPDATE properties SET enabled=?,units=?,updated_at=?,updated_by=? WHERE code=?',
               (int(enabled), units, now, actor, code))
    state = {0: 'disabled', 1: 'enabled'}
    change = f"property:{state[before['enabled']]}/{before['units']}->{state[int(enabled)]}/{units}"
    cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)',
               (actor, change, 'property', code, now))
    return next(row for row in list_properties(cx) if row['code'] == code)
