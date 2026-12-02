<?php
/* Residences, prices, availability and the reservation life cycle. */
declare(strict_types=1);

const BASE_RATE_XAF = 40000;
const MAX_NIGHTS = 180;
const MAX_UNITS = 99;
const MAX_MONTHS = 12;
const PROPERTY_CODES = ['MIAGUE', 'EBENE', 'AMARA'];
const MONTHLY_RATE_XAF = ['EBENE' => 400000, 'AMARA' => 450000];
const PROPERTY_NAMES = ['MIAGUE' => 'Résidence Miague', 'EBENE' => 'Résidence Ebène', 'AMARA' => 'Résidence Amara'];

function room_count(string $code = 'MIAGUE'): int
{
    $units = scalar('SELECT units FROM properties WHERE code=?', [$code]);
    return $units !== null ? (int)$units : ($code === 'MIAGUE' ? 25 : 0);
}
function booking_enabled(string $code = 'MIAGUE'): bool { return (bool)scalar('SELECT enabled FROM properties WHERE code=?', [$code]); }
function room_codes(string $code = 'MIAGUE'): array
{
    $list = [];
    for ($n = 1, $max = room_count($code); $n <= $max; $n++) { $list[] = sprintf('%s-%02d', $code, $n); }
    return $list;
}
function valid_room(string $number, string $code = 'MIAGUE'): bool { return in_array($number, room_codes($code), true); }

function blocked(string $checkin, string $checkout, string $code = 'MIAGUE'): bool
{
    return (bool)scalar('SELECT 1 FROM inventory_blocks WHERE property=? AND from_date<? AND to_date>? LIMIT 1', [$code, $checkout, $checkin]);
}

/* Assigned rooms count once; unassigned holds count at their busiest night. */
function available_rooms(string $checkin, string $checkout, ?int $excluded = null, string $code = 'MIAGUE'): int
{
    $sql = "SELECT checkin,checkout,room_number FROM bookings WHERE property=? AND status IN ('pending','confirmed','checked_in') AND checkin<? AND checkout>?";
    $args = [$code, $checkout, $checkin];
    if ($excluded !== null) { $sql .= ' AND id<>?'; $args[] = $excluded; }
    $assigned = [];
    $events = [];
    foreach (rows($sql, $args) as $row) {
        if ($row['room_number']) { $assigned[$row['room_number']] = true; continue; }
        $start = max($row['checkin'], $checkin);
        $end = min($row['checkout'], $checkout);
        $events[$start] = ($events[$start] ?? 0) + 1;
        $events[$end] = ($events[$end] ?? 0) - 1;
    }
    ksort($events);
    $active = $peak = 0;
    foreach ($events as $change) { $active += $change; $peak = max($peak, $active); }
    return max(0, room_count($code) - count($assigned) - $peak);
}

function add_months(string $start, int $months): string
{
    [$y, $m, $d] = array_map('intval', explode('-', $start));
    $index = $m - 1 + $months;
    $year = $y + intdiv($index, 12);
    $month = $index % 12 + 1;
    $last = (int)(new DateTimeImmutable(sprintf('%04d-%02d-01', $year, $month)))->format('t');
    return sprintf('%04d-%02d-%02d', $year, $month, min($d, $last));
}

function monthly_quote(string $property, mixed $checkin, mixed $months, mixed $guests = 1): array
{
    $code = strtoupper($property);
    if (!isset(MONTHLY_RATE_XAF[$code])) { throw new Invalid('Monthly stays are offered for Ebène and Amara only'); }
    $message = 'Choose a valid start date, number of months and number of guests';
    $start = iso_date($checkin, $message);
    if (is_float($months) || is_bool($months)) { throw new Invalid($message); }
    $term = whole($months, $message);
    $count = whole($guests, $message);
    if ($start < utc_today()) { throw new Invalid('Check-in date cannot be in the past'); }
    if ((int)substr($start, 0, 4) > 2099) { throw new Invalid('Invalid check-in/check-out date format'); }
    if ($term < 1 || $term > MAX_MONTHS) { throw new Invalid('Choose a stay of 1 to 12 months'); }
    if ($count < 1 || $count > 2) { throw new Invalid('Monthly residences accept 1 or 2 guests'); }
    $end = add_months($start, $term);
    $remaining = blocked($start, $end, $code) ? 0 : available_rooms($start, $end, null, $code);
    $total = $term * MONTHLY_RATE_XAF[$code];
    return ['property' => strtolower($code), 'billing' => 'monthly', 'currency' => 'XAF', 'checkin' => $start, 'checkout' => $end,
        'months' => $term, 'guests' => $count, 'nights' => days_between($start, $end), 'monthly_rate_xaf' => MONTHLY_RATE_XAF[$code],
        'subtotal_xaf' => $total, 'total_estimate_xaf' => $total, 'available' => $remaining > 0, 'room_count' => room_count($code),
        'available_rooms' => $remaining, 'tax_status' => 'NOT_CONFIGURED', 'final_total_confirmed' => false];
}

function price_quote(mixed $checkin, mixed $checkout, mixed $guests = 1, string $property = 'miague'): array
{
    if (!in_array($property, ['miague', 'miague-studio'], true)) {
        throw new Invalid('Only Miague studio is bookable. Ebène/Amara accept expressions of interest.');
    }
    $a = iso_date($checkin, 'Invalid check-in/check-out date format');
    $b = iso_date($checkout, 'Invalid check-in/check-out date format');
    if ($a < utc_today()) { throw new Invalid('Check-in date cannot be in the past'); }
    $n = days_between($a, $b);
    if ($n < 1 || $n > MAX_NIGHTS) { throw new Invalid('Choose a stay of 1 to 180 nights'); }
    $count = whole($guests, 'Guests must be an integer');
    if ($count < 1 || $count > 2) { throw new Invalid('Miague studios accommodate 1 or 2 guests'); }
    $overrides = [];
    foreach (rows('SELECT day,rate_xaf FROM rate_overrides WHERE day>=? AND day<?', [$a, $b]) as $row) { $overrides[$row['day']] = (int)$row['rate_xaf']; }
    $days = [];
    for ($i = 0; $i < $n; $i++) { $day = add_days($a, $i); $days[] = ['date' => $day, 'rate_xaf' => $overrides[$day] ?? BASE_RATE_XAF]; }
    $subtotal = array_sum(array_column($days, 'rate_xaf'));
    $settings = [];
    foreach (rows('SELECT key,value FROM pricing_settings') as $row) { $settings[$row['key']] = (int)$row['value']; }
    $fee = $settings['mandatory_fee_xaf'] ?? 0;
    $verified = !empty($settings['tax_config_verified']);
    $tax = $verified ? ($settings['verified_tax_xaf'] ?? 0) : 0;
    $remaining = blocked($a, $b) ? 0 : available_rooms($a, $b);
    return ['property' => 'miague', 'currency' => 'XAF', 'checkin' => $a, 'checkout' => $b, 'guests' => $count, 'nights' => $n,
        'nightly_rates' => $days, 'subtotal_xaf' => $subtotal, 'mandatory_fees_xaf' => $fee, 'configured_tax_xaf' => $tax,
        'tax_status' => $verified ? 'verified_configuration' : 'NOT_CONFIGURED', 'total_estimate_xaf' => $subtotal + $fee + $tax,
        'available' => $remaining > 0, 'room_count' => room_count(), 'available_rooms' => $remaining,
        'quote_status' => 'INDICATIVE_DEMO_NOT_FINAL', 'final_total_confirmed' => false,
        'inventory_source' => 'ISOLATED_DEMO_SQLITE_NOT_LIVE_PMS',
        'notice' => 'Final guest capacity, taxes, policies and pricing require property confirmation.'];
}

function stay_nights(mixed $a, mixed $b): int
{
    $from = iso_date($a);
    $to = iso_date($b);
    if ($from < today()) { throw new Invalid('Arrival date must be today or later'); }
    $n = days_between($from, $to);
    if ($n < 1 || $n > MAX_NIGHTS) { throw new Invalid('Length of stay must be 1–180 nights'); }
    return $n;
}

function contact_of(array $payload): array
{
    $guest = clean($payload['guest'] ?? null, 100);
    $email = mb_strtolower(clean($payload['email'] ?? null, 160));
    if (length($guest) < 2 || !is_email($email)) { throw new Invalid('Valid guest name and email are required'); }
    return [$guest, $email];
}

function identity_of(array $payload, string $actor): array
{
    $type = $actor !== 'guest' ? clean($payload['identity_type'] ?? null, 16) : '';
    $number = $actor !== 'guest' ? clean($payload['identity_number'] ?? null, 100) : '';
    if (($type !== '' || $number !== '') && (!in_array($type, ['CNI', 'PASSPORT'], true) || $number === '')) {
        throw new Invalid('Valid identity document type and number are required');
    }
    return [$type, $number];
}

function new_reference(): string { return 'BO-' . strtoupper(bin2hex(random_bytes(4))); }

/* Call inside tx(). */
function create_booking(array $payload, string $actor = 'guest'): array
{
    $requested = strtolower(text($payload['property'] ?? null) ?: 'miague');
    $code = strtoupper($requested);
    if (isset(MONTHLY_RATE_XAF[$code])) {
        [$guest, $email] = contact_of($payload);
        if ($actor === 'guest' && !booking_enabled($code)) { throw new Invalid('Booking is currently closed for this residence'); }
        $quote = monthly_quote($code, clean($payload['checkin'] ?? null, 10), $payload['months'] ?? null, $payload['guests'] ?? 1);
        if (!$quote['available']) { throw new Invalid('No room is available for these months'); }
        $stay = [$quote['checkin'], $quote['checkout'], $quote['guests'], $quote['nights']];
    } else {
        if (!in_array($requested, ['miague', 'miague-studio'], true)) { throw new Invalid('Unknown residence'); }
        $code = 'MIAGUE';
        $a = clean($payload['checkin'] ?? null, 10);
        $b = clean($payload['checkout'] ?? null, 10);
        $n = stay_nights($a, $b);
        [$guest, $email] = contact_of($payload);
        $guests = whole($payload['guests'] ?? 1, 'Guests must be an integer');
        if ($guests < 1 || $guests > 2) { throw new Invalid('Miague studios accommodate 1 or 2 guests'); }
        if ($actor === 'guest' && !booking_enabled()) { throw new Invalid('Booking is currently closed for this residence'); }
        $quote = price_quote($a, $b, $guests);
        if (!$quote['available']) { throw new Invalid('Dates unavailable in demo inventory'); }
        $stay = [$a, $b, $guests, $n];
    }
    $phone = clean($payload['phone'] ?? null, 32);
    [$type, $number] = identity_of($payload, $actor);
    $reference = new_reference();
    $now = utcnow();
    run('INSERT INTO bookings(reference,property,guest,email,phone,checkin,checkout,guests,nights,estimate_xaf,created_at,updated_at,identity_type,identity_number,subtotal_xaf) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        [$reference, $code, $guest, $email, $phone, $stay[0], $stay[1], $stay[2], $stay[3], $quote['total_estimate_xaf'], $now, $now, $type, $number, $quote['subtotal_xaf']]);
    audit($actor, 'booking:create', 'booking', $reference, $now);
    return one('SELECT * FROM bookings WHERE reference=?', [$reference]);
}

function room_conflict(string $room, string $checkin, string $checkout, ?int $exclude = null): bool
{
    return (bool)scalar("SELECT 1 FROM bookings WHERE room_number=? AND status IN ('confirmed','checked_in') AND checkin<? AND checkout>? AND (? IS NULL OR id<>?) LIMIT 1",
        [$room, $checkout, $checkin, $exclude, $exclude]);
}

/* Call inside tx(). */
function transition(int $id, string $action, string $actor, mixed $early_confirmed = false): array
{
    $item = one('SELECT * FROM bookings WHERE id=?', [$id]);
    if (!$item) { throw new NotFound('Reservation not found'); }
    $table = ['confirm' => ['pending', 'confirmed'], 'cancel' => ['pending', 'cancelled'], 'checkin' => ['confirmed', 'checked_in'], 'checkout' => ['checked_in', 'checked_out']];
    if (!isset($table[$action])) { throw new Invalid('Unknown transition'); }
    [$before, $after] = $table[$action];
    if ($item['status'] !== $before) { throw new Invalid("Cannot $action from {$item['status']}"); }
    $today = today();
    $early = $action === 'checkin' && $item['checkin'] > $today;
    if ($early && $early_confirmed !== true) { throw new Invalid('Early check-in requires explicit confirmation'); }
    if ($early && $item['room_number'] && room_conflict($item['room_number'], $today, $item['checkout'], $id)) {
        throw new Invalid('Assigned room is already occupied for early check-in dates');
    }
    if ($action === 'confirm' && (blocked($item['checkin'], $item['checkout'], $item['property']) || available_rooms($item['checkin'], $item['checkout'], $id, $item['property']) <= 0)) {
        throw new Invalid('Confirmed stay overlaps an existing booking');
    }
    $checkin = $early ? $today : $item['checkin'];
    $nights = $early ? max(1, days_between($checkin, $item['checkout'])) : $item['nights'];
    run('UPDATE bookings SET status=?,checkin=?,nights=?,updated_at=? WHERE id=?', [$after, $checkin, $nights, utcnow(), $id]);
    audit($actor, 'booking:' . $action, 'booking', $item['reference']);
    if ($early) { audit($actor, 'booking:early_checkin_confirmed', 'booking', $item['reference']); }
    return one('SELECT * FROM bookings WHERE id=?', [$id]);
}

function snapshot(string $role): array
{
    $bookings = rows('SELECT id,reference,property,guest,email,phone,checkin,checkout,guests,nights,estimate_xaf,discount_percent,discount_xaf,status,room_number,created_at FROM bookings ORDER BY id DESC');
    if (in_array($role, ['reception', 'manager'], true)) {
        $identities = [];
        foreach (rows('SELECT id,identity_type,identity_number FROM bookings') as $row) { $identities[$row['id']] = $row; }
        foreach ($bookings as &$booking) { $booking = array_merge($booking, $identities[$booking['id']] ?? []); }
        unset($booking);
    }
    foreach ($bookings as &$booking) {
        $booking['available_room_numbers'] = [];
        if ($booking['status'] !== 'pending' || blocked($booking['checkin'], $booking['checkout'], $booking['property'])) { continue; }
        $taken = array_column(rows("SELECT room_number FROM bookings WHERE status IN ('confirmed','checked_in') AND checkin<? AND checkout>? AND room_number<>''", [$booking['checkout'], $booking['checkin']]), 'room_number');
        $booking['available_room_numbers'] = array_values(array_diff(room_codes($booking['property']), $taken));
    }
    unset($booking);
    $tasks = rows('SELECT * FROM tasks ORDER BY id DESC');
    $maintenance = rows('SELECT * FROM maintenance ORDER BY id DESC');
    $charges = rows('SELECT c.*,b.reference,b.status booking_status FROM charges c JOIN bookings b ON b.id=c.booking_id ORDER BY c.id DESC');
    $today = today();
    $count = fn(array $list, callable $test) => count(array_filter($list, $test));
    $units = $free = 0;
    foreach (PROPERTY_CODES as $code) { $units += room_count($code); $free += available_rooms($today, add_days($today, 1), null, $code); }
    $metrics = [
        'arrivals' => $count($bookings, fn($x) => $x['status'] === 'confirmed' && $x['checkin'] === $today),
        'departures' => $count($bookings, fn($x) => $x['status'] === 'checked_in' && $x['checkout'] === $today),
        'pending' => $count($bookings, fn($x) => $x['status'] === 'pending'),
        'units' => $units, 'units_available' => $free,
        'tasks_open' => $count($tasks, fn($x) => $x['status'] === 'open'),
        'tasks_progress' => $count($tasks, fn($x) => $x['status'] === 'in_progress'),
        'tasks_done' => $count($tasks, fn($x) => $x['status'] === 'done'),
        'folios_open' => $count($bookings, fn($x) => in_array($x['status'], ['checked_in', 'confirmed'], true)),
        'billed' => array_sum(array_column($charges, 'amount_xaf')),
        'settled' => (int)scalar("SELECT COALESCE(SUM(amount_xaf),0) FROM payment_intents WHERE state='paid'"),
        'revenue' => 0, 'total_requests' => count($bookings),
        'confirmed' => $count($bookings, fn($x) => in_array($x['status'], ['confirmed', 'checked_in', 'checked_out'], true)),
        'cancelled' => $count($bookings, fn($x) => $x['status'] === 'cancelled'),
    ];
    if ($role === 'housekeeping') { $bookings = []; $charges = []; $maintenance = []; }
    if ($role === 'maintenance') { $bookings = []; $charges = []; $tasks = []; }
    if ($role === 'owner') { $tasks = []; $maintenance = []; }
    if ($role === 'finance') { $tasks = []; $maintenance = []; $bookings = array_map(function ($b) { unset($b['phone']); return $b; }, $bookings); }
    if ($role === 'reception') { $charges = []; }
    $calendar = in_array($role, ['reception', 'manager', 'owner'], true);
    $daily = in_array($role, ['owner', 'manager', 'finance'], true)
        ? array_reverse(rows('SELECT substr(created_at,1,10) AS day,COUNT(*) AS count FROM bookings GROUP BY substr(created_at,1,10) ORDER BY day DESC LIMIT 12')) : [];
    return [
        'residences' => rows("SELECT code,enabled,units FROM properties ORDER BY CASE code WHEN 'MIAGUE' THEN 0 WHEN 'EBENE' THEN 1 ELSE 2 END"),
        'bookings' => $bookings,
        'calendar_bookings' => $calendar ? rows("SELECT checkin,checkout,status,room_number,property FROM bookings WHERE status IN ('pending','confirmed','checked_in','checked_out')") : [],
        'calendar_blocks' => $calendar ? rows('SELECT from_date,to_date,property FROM inventory_blocks') : [],
        'report_daily' => $daily, 'today' => $today, 'tasks' => $tasks, 'maintenance' => $maintenance,
        'charges' => $charges, 'metrics' => $metrics, 'currency' => 'XAF',
    ];
}

/* ---------- room names and building switches ---------- */
function list_rooms(): array
{
    $stored = [];
    foreach (rows('SELECT room_number,display_name,updated_at FROM room_catalog') as $row) { $stored[$row['room_number']] = $row; }
    $list = [];
    foreach (PROPERTY_CODES as $code) {
        foreach (room_codes($code) as $number) {
            $list[] = $stored[$number] ?? ['room_number' => $number, 'display_name' => 'Chambre ' . substr($number, strrpos($number, '-') + 1), 'updated_at' => null];
        }
    }
    return $list;
}

function write_room(array $payload, string $actor): array
{
    $number = text($payload['room_number'] ?? null);
    $name = trimmed(text($payload['display_name'] ?? null));
    if (!valid_room($number, explode('-', $number)[0])) { throw new Invalid('Unknown room'); }
    if (length($name) < 1 || length($name) > 80 || preg_match('/[\x00-\x1f]/', $name)) { throw new Invalid('Room name must contain 1 to 80 characters'); }
    $now = utcnow();
    run('INSERT INTO room_catalog(room_number,display_name,updated_at) VALUES(?,?,?) ON CONFLICT(room_number) DO UPDATE SET display_name=excluded.display_name,updated_at=excluded.updated_at', [$number, $name, $now]);
    audit($actor, 'room:rename', 'room', $number, $now);
    return ['room_number' => $number, 'display_name' => $name, 'updated_at' => $now];
}

function list_properties(): array
{
    $stored = [];
    foreach (rows('SELECT code,enabled,units,updated_at FROM properties') as $row) { $stored[$row['code']] = $row; }
    $list = [];
    foreach (PROPERTY_NAMES as $code => $name) {
        $list[] = ['code' => $code, 'name' => $name, 'enabled' => (bool)$stored[$code]['enabled'], 'units' => (int)$stored[$code]['units'],
            'billing' => isset(MONTHLY_RATE_XAF[$code]) ? 'monthly' : 'nightly', 'monthly_rate_xaf' => MONTHLY_RATE_XAF[$code] ?? null,
            'updated_at' => $stored[$code]['updated_at']];
    }
    return $list;
}
function public_properties(): array { return array_map(function ($row) { unset($row['updated_at']); return $row; }, list_properties()); }

/* Fewest rooms that still honour every current and future reservation. */
function minimum_units(string $code, string $today): int
{
    $highest = 0;
    $events = [];
    foreach (rows("SELECT checkin,checkout,room_number,status FROM bookings WHERE property=? AND status IN ('pending','confirmed','checked_in') AND (checkout>? OR status='checked_in')", [$code, $today]) as $row) {
        if ($row['room_number']) { $highest = max($highest, (int)substr($row['room_number'], strrpos($row['room_number'], '-') + 1)); }
        $events[$row['checkin']] = ($events[$row['checkin']] ?? 0) + 1;
        $events[$row['checkout']] = ($events[$row['checkout']] ?? 0) - 1;
    }
    ksort($events);
    $active = $peak = 0;
    foreach ($events as $change) { $active += $change; $peak = max($peak, $active); }
    return max($highest, $peak);
}

function write_property(array $payload, string $actor): array
{
    $code = text($payload['code'] ?? null);
    if (!isset(PROPERTY_NAMES[$code])) { throw new Invalid('Unknown property'); }
    $enabled = $payload['enabled'] ?? null;
    if (!is_bool($enabled)) { throw new Invalid('Enabled must be true or false'); }
    $units = $payload['units'] ?? null;
    if (!is_int($units) || $units < 0 || $units > MAX_UNITS) { throw new Invalid('Units must be a whole number from 0 to ' . MAX_UNITS); }
    if ($enabled && $units < 1) { throw new Invalid('An enabled building needs at least 1 room'); }
    $minimum = max(minimum_units($code, today()), $code === 'MIAGUE' ? 1 : 0);
    if ($units < $minimum) { throw new Invalid("Current reservations need at least $minimum rooms"); }
    $before = one('SELECT enabled,units FROM properties WHERE code=?', [$code]);
    $now = utcnow();
    run('UPDATE properties SET enabled=?,units=?,updated_at=?,updated_by=? WHERE code=?', [(int)$enabled, $units, $now, $actor, $code]);
    $state = [0 => 'disabled', 1 => 'enabled'];
    audit($actor, "property:{$state[(int)$before['enabled']]}/{$before['units']}->{$state[(int)$enabled]}/$units", 'property', $code, $now);
    foreach (list_properties() as $row) { if ($row['code'] === $code) { return $row; } }
    throw new NotFound('Unknown property');
}

/* ---------- discounts and pro forma ---------- */
function apply_discount(mixed $id, mixed $percent, string $actor): array
{
    $allowed = array_merge([0], range(5, 20));
    if (!is_int($id) || $id < 1) { throw new Invalid('Invalid booking'); }
    if (!is_int($percent) || !in_array($percent, $allowed, true)) { throw new Invalid('La remise doit être 0 ou comprise entre 5 et 20 pour cent.'); }
    $item = one('SELECT id,reference,status,estimate_xaf,subtotal_xaf,original_estimate_xaf,discount_percent,discount_xaf FROM bookings WHERE id=?', [$id]);
    if (!$item) { throw new NotFound('Réservation introuvable.'); }
    if (!in_array($item['status'], ['pending', 'confirmed', 'checked_in'], true)) { throw new Conflict('La remise ne peut pas modifier une réservation annulée ou terminée.'); }
    if (scalar('SELECT 1 FROM payment_intents WHERE booking_id=? LIMIT 1', [$id])) { throw new Conflict('Une intention de paiement existe déjà : la remise ne peut pas être modifiée.'); }
    $subtotal = $item['subtotal_xaf'];
    if ($subtotal === null) { throw new Conflict('Sous-total hébergement historique indisponible ; remise impossible.'); }
    if (!is_int($subtotal) || $subtotal < 0) { throw new Conflict('Sous-total hébergement invalide.'); }
    $old = $item['discount_percent'];
    $oldAmount = $item['discount_xaf'];
    $original = $item['original_estimate_xaf'];
    $current = $item['estimate_xaf'];
    if ($original === null) {
        if ($old !== 0 || $oldAmount !== 0) { throw new Conflict('Données de remise incohérentes.'); }
        $original = $current;
    }
    if (!is_int($original) || $original < $subtotal || !in_array($old, $allowed, true) || $oldAmount !== intdiv($subtotal * $old + 50, 100) || $current !== $original - $oldAmount) {
        throw new Conflict('Montant ou remise enregistrée incohérents.');
    }
    $discount = intdiv($subtotal * $percent + 50, 100);
    $total = $original - $discount;
    $result = ['id' => $id, 'reference' => $item['reference'], 'discount_percent' => $percent, 'discount_xaf' => $discount, 'estimate_xaf' => $total];
    if ($percent === $old) { return $result; }
    $now = utcnow();
    run('UPDATE bookings SET original_estimate_xaf=?,discount_percent=?,discount_xaf=?,estimate_xaf=?,updated_at=? WHERE id=?', [$original, $percent, $discount, $total, $now, $id]);
    run('INSERT INTO booking_discount_audit(booking_id,actor,previous_percent,new_percent,previous_amount_xaf,new_amount_xaf,original_estimate_xaf,created_at) VALUES(?,?,?,?,?,?,?,?)',
        [$id, $actor, $old, $percent, $oldAmount, $discount, $original, $now]);
    audit($actor, 'booking:discount', 'booking', $item['reference'], $now);
    return $result;
}

function create_proforma(mixed $id, mixed $percent, string $actor): array
{
    if (!is_int($id) || $id < 1) { throw new Invalid('Invalid booking'); }
    $booking = one('SELECT id,reference,guest,email,checkin,checkout,guests,nights,estimate_xaf,subtotal_xaf,original_estimate_xaf,discount_percent,discount_xaf,status,room_number,property FROM bookings WHERE id=?', [$id]);
    if (!$booking || $booking['status'] === 'cancelled') { throw new NotFound('Booking not found or cancelled'); }
    $net = (int)$booking['estimate_xaf'];
    $applied = $booking['discount_percent'];
    $discount = $booking['discount_xaf'];
    $original = $booking['original_estimate_xaf'];
    if ($percent !== null && (!is_int($percent) || $percent !== $applied)) { throw new Invalid('Appliquez d’abord la remise à la réservation avant de créer le pro forma.'); }
    if ($net < 0 || !in_array($applied, array_merge([0], range(5, 20)), true)) { throw new Invalid('Invalid stored estimate'); }
    if ($original === null) {
        if ($applied !== 0 || $discount !== 0) { throw new Invalid('Invalid stored discount'); }
        $original = $net;
    }
    $subtotal = $booking['subtotal_xaf'];
    if ($subtotal !== null && (!is_int($subtotal) || $subtotal < 0 || $subtotal > $original)) { throw new Invalid('Invalid accommodation subtotal'); }
    if ($applied && $subtotal === null) { throw new Invalid('Sous-total hébergement indisponible pour cette réservation ; remise impossible.'); }
    if ($discount !== intdiv(($subtotal ?? 0) * $applied + 50, 100) || $net !== $original - $discount) { throw new Invalid('Montant ou remise enregistrée incohérents.'); }
    $charges = rows('SELECT label,amount_xaf FROM charges WHERE booking_id=? ORDER BY id', [$id]);
    $extra = array_sum(array_column($charges, 'amount_xaf'));
    $reference = 'PF-' . strtoupper(bin2hex(random_bytes(8)));
    $now = utcnow();
    $record = ['reference' => $reference, 'created_at' => $now, 'booking' => $booking, 'discount_percent' => $applied, 'estimate_xaf' => $original,
        'subtotal_xaf' => $subtotal, 'discount_xaf' => $discount, 'charges' => $charges, 'charges_xaf' => $extra, 'total_xaf' => $net + $extra,
        'notice' => 'Pro forma indicative, hors taxes non configurées. La remise affichée est déjà enregistrée sur la réservation. Ce document ne confirme aucun paiement et ne constitue pas une facture fiscale.'];
    run('INSERT INTO proformas(reference,booking_id,created_at,created_by,snapshot) VALUES(?,?,?,?,?)', [$reference, $id, $now, $actor, json_encode($record, JSON_UNESCAPED_UNICODE)]);
    audit($actor, 'proforma:create', 'booking', $reference, $now);
    return $record;
}

function read_proforma(string $reference): array
{
    $snapshot = preg_match('/\APF-[A-F0-9]{16}\z/', $reference) ? scalar('SELECT snapshot FROM proformas WHERE reference=?', [$reference]) : null;
    if ($snapshot === null) { throw new NotFound('Pro forma not found'); }
    return json_decode((string)$snapshot, true);
}
