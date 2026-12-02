"""Server-authoritative demo pricing, XAF integers only; no synthetic legal tax.

Designed for isolated localhost demonstrations, NOT a deployed PMS.
Per-night overrides are explicitly configured by an authorized manager.
Any charge/tax not configured in the system is NOT represented as zero tax liability.
"""
from calendar import monthrange
from datetime import date, timedelta

BASE_RATE_XAF = 40000  # Public reference price: Miague from 40,000 FCFA/night
MAX_NIGHTS = 180
MIAGUE_ROOM_COUNT = 25  # initial value; the owner can change it in `properties`
MAX_UNITS = 99  # room codes are two digits (MIAGUE-01 .. MIAGUE-99)
PROPERTY_CODES = ('MIAGUE', 'EBENE', 'AMARA')
MONTHLY_RATE_XAF = {'EBENE': 400000, 'AMARA': 450000}  # published monthly rates
MAX_MONTHS = 12


def room_count(cx, code='MIAGUE'):
    row = cx.execute('SELECT units FROM properties WHERE code=?', (code,)).fetchone()
    if row:
        return row[0]
    return MIAGUE_ROOM_COUNT if code == 'MIAGUE' else 0


def booking_enabled(cx, code='MIAGUE'):
    """Owner switch: whether the public may order from this residence."""
    row = cx.execute('SELECT enabled FROM properties WHERE code=?', (code,)).fetchone()
    return bool(row and row[0])


def room_codes(cx, code='MIAGUE'):
    return [f'{code}-{n:02d}' for n in range(1, room_count(cx, code) + 1)]


def valid_room(cx, number, code='MIAGUE'):
    return number in room_codes(cx, code)


def migrate(cx):
    cx.executescript('''
        CREATE TABLE IF NOT EXISTS rate_overrides (
            day TEXT PRIMARY KEY, rate_xaf INTEGER NOT NULL CHECK(rate_xaf BETWEEN 1000 AND 10000000),
            reason TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS inventory_blocks (
            id INTEGER PRIMARY KEY, from_date TEXT NOT NULL, to_date TEXT NOT NULL,
            reason TEXT NOT NULL, created_at TEXT NOT NULL,
            property TEXT NOT NULL DEFAULT 'MIAGUE',
            CHECK(to_date > from_date));
        CREATE TABLE IF NOT EXISTS conversion_events (
            id INTEGER PRIMARY KEY, event TEXT NOT NULL, property TEXT NOT NULL,
            locale TEXT NOT NULL, path TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS pricing_settings (
            key TEXT PRIMARY KEY, value INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS properties (
            code TEXT PRIMARY KEY, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
            units INTEGER NOT NULL CHECK(units BETWEEN 0 AND 99),
            updated_at TEXT, updated_by TEXT);
    ''')
    if 'property' not in [row[1] for row in cx.execute('PRAGMA table_info(inventory_blocks)')]:
        cx.execute("ALTER TABLE inventory_blocks ADD COLUMN property TEXT NOT NULL DEFAULT 'MIAGUE'")
    cx.executemany('INSERT OR IGNORE INTO properties(code,enabled,units) VALUES (?,?,?)',
                   [('MIAGUE', 1, MIAGUE_ROOM_COUNT), ('EBENE', 0, 0), ('AMARA', 0, 0)])
    cx.execute('INSERT OR IGNORE INTO pricing_settings(key,value) VALUES (?,?)', ('mandatory_fee_xaf', 0))
    cx.execute('INSERT OR IGNORE INTO pricing_settings(key,value) VALUES (?,?)', ('verified_tax_xaf', 0))
    cx.execute('INSERT OR IGNORE INTO pricing_settings(key,value) VALUES (?,?)', ('tax_config_verified', 0))


def date_window(checkin, checkout, today=None):
    try:
        a, b = date.fromisoformat(checkin), date.fromisoformat(checkout)
    except (ValueError, TypeError):
        raise ValueError('Invalid check-in/check-out date format')
    if a < (today or date.today()):
        raise ValueError('Check-in date cannot be in the past')
    count = (b - a).days
    if count < 1 or count > MAX_NIGHTS:
        raise ValueError('Choose a stay of 1 to 180 nights')
    return a, b, count


def blocked(cx, checkin, checkout, code='MIAGUE'):
    return bool(cx.execute('SELECT 1 FROM inventory_blocks WHERE property=? AND from_date<? AND to_date>? LIMIT 1',
                           (code, checkout, checkin)).fetchone())


def occupied(cx, checkin, checkout, excluded=None, code='MIAGUE'):
    return available_rooms(cx, checkin, checkout, excluded, code) <= 0


def any_booking_overlap(cx, checkin, checkout):
    """Whether a global block would overlap any active reservation."""
    return bool(cx.execute('''SELECT 1 FROM bookings WHERE property='MIAGUE'
        AND status IN ('pending','confirmed','checked_in')
        AND checkin<? AND checkout>? LIMIT 1''', (checkout, checkin)).fetchone())


def available_rooms(cx, checkin, checkout, excluded=None, code='MIAGUE'):
    """Rooms available for the whole stay, conservatively accounting for holds.

    Assigned rooms are unavailable if used at any point in the interval. For
    unassigned holds, reserve the maximum simultaneous count, allowing holds
    on consecutive nights to share the same eventual room allocation.
    """
    q = '''SELECT checkin,checkout,room_number FROM bookings WHERE property=?
        AND status IN ('pending','confirmed','checked_in') AND checkin<? AND checkout>?'''
    args = [code, checkout, checkin]
    if excluded is not None:
        q += ' AND id<>?'
        args.append(excluded)
    assigned = set()
    events = {}
    for start, end, room in cx.execute(q, args):
        if room:
            assigned.add(room)
        else:
            start = max(start, checkin)
            end = min(end, checkout)
            events[start] = events.get(start, 0) + 1
            events[end] = events.get(end, 0) - 1
    active = peak = 0
    for day in sorted(events):
        active += events[day]
        peak = max(peak, active)
    return max(0, room_count(cx, code) - len(assigned) - peak)


def add_months(start, months):
    """Same day N months later, clamped to the end of a shorter month."""
    year, month = divmod(start.month - 1 + months, 12)
    year, month = start.year + year, month + 1
    return date(year, month, min(start.day, monthrange(year, month)[1]))


def monthly_quote(cx, property_id, checkin, months, guests=1, today=None):
    code = str(property_id).upper()
    if code not in MONTHLY_RATE_XAF:
        raise ValueError('Monthly stays are offered for Ebène and Amara only')
    try:
        start = date.fromisoformat(checkin)
        term, count = int(str(months)), int(str(guests))
    except (ValueError, TypeError):
        raise ValueError('Choose a valid start date, number of months and number of guests')
    if start < (today or date.today()):
        raise ValueError('Check-in date cannot be in the past')
    if start.year > 2099:
        raise ValueError('Invalid check-in/check-out date format')
    if not 1 <= term <= MAX_MONTHS:
        raise ValueError('Choose a stay of 1 to 12 months')
    if not 1 <= count <= 2:
        raise ValueError('Monthly residences accept 1 or 2 guests')
    end = add_months(start, term)
    first, last = start.isoformat(), end.isoformat()
    remaining = 0 if blocked(cx, first, last, code) else available_rooms(cx, first, last, code=code)
    total = term * MONTHLY_RATE_XAF[code]
    return {
        'property': code.lower(), 'billing': 'monthly', 'currency': 'XAF',
        'checkin': start.isoformat(), 'checkout': end.isoformat(), 'months': term, 'guests': count,
        'nights': (end - start).days, 'monthly_rate_xaf': MONTHLY_RATE_XAF[code],
        'subtotal_xaf': total, 'total_estimate_xaf': total, 'available': remaining > 0,
        'room_count': room_count(cx, code), 'available_rooms': remaining,
        'tax_status': 'NOT_CONFIGURED', 'final_total_confirmed': False}


def price_quote(cx, checkin, checkout, guests=1, property_id='miague', today=None):
    if property_id not in ('miague', 'miague-studio'):
        raise ValueError('Only Miague studio is bookable. Ebène/Amara accept expressions of interest.')
    a, _, n = date_window(checkin, checkout, today=today)
    try:
        count = int(guests)
    except (TypeError, ValueError):
        raise ValueError('Guests must be an integer')
    if not 1 <= count <= 2:
        raise ValueError('Miague studios accommodate 1 or 2 guests')
    overrides = {row[0]: row[1] for row in cx.execute('SELECT day,rate_xaf FROM rate_overrides WHERE day>=? AND day<?',
                                                       (checkin, checkout)).fetchall()}
    days = [{'date': (a + timedelta(days=i)).isoformat(),
             'rate_xaf': overrides.get((a + timedelta(days=i)).isoformat(), BASE_RATE_XAF)} for i in range(n)]
    subtotal = sum(item['rate_xaf'] for item in days)
    cfg = dict(cx.execute('SELECT key,value FROM pricing_settings').fetchall())
    mandatory_fee = cfg.get('mandatory_fee_xaf', 0)
    verified_tax = cfg.get('verified_tax_xaf', 0) if cfg.get('tax_config_verified', 0) else 0
    estimated = subtotal + mandatory_fee + verified_tax
    remaining = 0 if blocked(cx,checkin,checkout) else available_rooms(cx,checkin,checkout)
    availability = remaining > 0
    return {
        'property':'miague','currency':'XAF','checkin':checkin,'checkout':checkout,'guests':count,
        'nights':n, 'nightly_rates':days, 'subtotal_xaf':subtotal,
        'mandatory_fees_xaf':mandatory_fee, 'configured_tax_xaf':verified_tax,
        'tax_status':'verified_configuration' if cfg.get('tax_config_verified', 0) else 'NOT_CONFIGURED',
        'total_estimate_xaf':estimated,'available':availability,
        'room_count':room_count(cx),'available_rooms':remaining,
        'quote_status':'INDICATIVE_DEMO_NOT_FINAL','final_total_confirmed':False,
        'inventory_source':'ISOLATED_DEMO_SQLITE_NOT_LIVE_PMS',
        'notice':'Final guest capacity, taxes, policies and pricing require property confirmation.'}
