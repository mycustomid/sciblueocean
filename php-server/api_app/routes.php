<?php
/* HTTP routes. Paths, status codes and messages match the previous service. */
declare(strict_types=1);

function is_post(): bool { return method() === 'POST'; }
function allow_methods(string ...$allowed): void
{
    $actual = method() === 'HEAD' ? 'GET' : method();
    if (!in_array($actual, $allowed, true)) { fail('Method not allowed', 405); }
}

/* A browser on another site may not drive unsafe requests. */
function check_origin(string $path): void
{
    if (in_array(method(), ['GET', 'HEAD', 'OPTIONS'], true) || $path === '/api/booking/nokash/callback') { return; }
    $origin = header_value('Origin');
    $scheme = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http';
    if ($origin !== '' && $origin !== $scheme . '://' . ($_SERVER['HTTP_HOST'] ?? '')) { fail('Origin denied', 403); }
    if (header_value('Sec-Fetch-Site') === 'cross-site') { fail('Cross-site request denied', 403); }
}

function route(string $path): void
{
    check_origin($path);
    if (str_starts_with($path, '/api/staff/')) { staff_route(substr($path, 11)); }
    if (str_starts_with($path, '/api/booking/')) { booking_route(substr($path, 13)); }
    fail('Unknown API endpoint', 404);
}

function staff_route(string $route): void
{
    if ($route === 'login') { allow_methods('POST'); sign_in(); }
    if ($route === 'session') {
        allow_methods('GET');
        $s = guard();
        reply(['username' => $s['username'], 'authenticated' => true, 'role' => $s['role'], 'property' => 'MIAGUE', 'csrf' => $s['csrf']]);
    }
    if (str_starts_with($route, 'mfa/')) { fail('Endpoint retired. Sign in with your personal username and password.', 410); }
    if ($route === 'me') {
        allow_methods('GET');
        $s = guard();
        reply(['username' => $s['username'], 'role' => $s['role'], 'property' => $s['role'] === 'owner' ? 'ALL' : 'MIAGUE', 'views' => views_for($s['role']), 'csrf' => $s['csrf'], 'mode' => 'OPERATIONS_LOCAL']);
    }
    if ($route === 'logout') {
        allow_methods('POST');
        $s = session(false);
        if (!$s) { fail('Authentication required', 401); }
        if (!csrf_ok($s)) { fail('CSRF token required', 403); }
        run('DELETE FROM staff_sessions WHERE token_hash=?', [$s['token_hash']]);
        security_audit($s['username'], 'logout');
        send_cookie('', 1);
        reply(['ok' => true]);
    }
    if ($route === 'proformas') {
        allow_methods('POST');
        $s = staff_only(['reception', 'manager', 'finance']);
        $p = body();
        reply(['record' => tx(fn() => create_proforma($p['booking_id'] ?? null, $p['discount_percent'] ?? null, $s['username']))], 201);
    }
    if (preg_match('#\Aproformas/([^/]+)\z#', $route, $m)) {
        allow_methods('GET');
        staff_only(['reception', 'manager', 'finance']);
        reply(['record' => read_proforma($m[1])]);
    }
    if ($route === 'booking/discount') {
        allow_methods('POST');
        $s = staff_only(['reception', 'manager']);
        $p = body();
        reply(['record' => tx(fn() => apply_discount($p['booking_id'] ?? null, $p['discount_percent'] ?? null, $s['username']))]);
    }
    if ($route === 'guest-messages') {
        allow_methods('GET');
        staff_only(['reception', 'manager']);
        $offset = $_GET['offset'] ?? '0';
        if (!is_string($offset) || !preg_match('/\A\d{1,7}\z/', $offset) || (int)$offset > 1000000) { fail('Invalid offset', 400); }
        $offset = (int)$offset;
        $records = rows("SELECT * FROM (SELECT id,'contact' AS kind,reference,guest,email,reason AS subject,'' AS movein,message,created_at FROM enquiries UNION ALL SELECT id,'interest' AS kind,reference,guest,email,property AS subject,COALESCE(movein,'') AS movein,message,created_at FROM interests) ORDER BY created_at DESC,kind DESC,id DESC LIMIT 101 OFFSET ?", [$offset]);
        reply(['messages' => array_slice($records, 0, 100), 'next_offset' => count($records) > 100 ? $offset + 100 : null]);
    }
    if ($route === 'snapshot') {
        allow_methods('GET');
        $s = guard();
        $role = $s['role'];
        $out = snapshot($role);
        if (in_array($role, ['reception', 'manager', 'owner'], true)) { $out['rooms'] = list_rooms(); }
        $finance = in_array($role, ['manager', 'finance'], true);
        $out['payments'] = $finance ? staff_payments() : [];
        $out['payouts'] = $finance ? staff_payouts() : [];
        if (!in_array($role, ['manager', 'finance', 'owner'], true)) {
            unset($out['metrics']['billed'], $out['metrics']['settled'], $out['metrics']['revenue'], $out['metrics']['folios_open']);
        } else {
            $out['metrics']['revenue'] = $out['metrics']['settled'];
        }
        reply($out + ['mode' => 'OPERATIONS_LOCAL', 'simulated_settlement_enabled' => false, 'payment' => gateway_config()['payment_flag'],
            'payment_gateway' => public_gateway_info(), 'upstream_pms' => 'LOCAL_DATABASE']);
    }
    if ($route === 'rooms/catalog') {
        allow_methods('GET', 'POST');
        $s = staff_only(['manager']);
        if (!is_post()) { reply(['rooms' => list_rooms()]); }
        $p = body();
        reply(['room' => tx(fn() => write_room($p, $s['username']))]);
    }
    if ($route === 'properties') {
        allow_methods('GET', 'POST');
        $s = staff_only(is_post() ? ['owner'] : ['owner', 'manager']);
        if (!is_post()) { reply(['properties' => list_properties(), 'can_edit' => $s['role'] === 'owner']); }
        $p = body();
        reply(['property' => tx(fn() => write_property($p, $s['username']))]);
    }
    if ($route === 'users') {
        allow_methods('GET', 'POST');
        $s = staff_only(is_post() ? ['owner'] : ['owner', 'manager']);
        if (!is_post()) {
            $roles = ROLES;
            sort($roles);
            reply(['users' => list_users(), 'can_edit' => $s['role'] === 'owner', 'me' => $s['user_id'], 'roles' => $roles]);
        }
        $p = body();
        $created = ($p['action'] ?? null) === 'create';
        $record = tx(fn() => $created ? create_user($p, $s['username']) : update_user($p, $s['user_id'], $s['username']));
        reply(['user' => $record], $created ? 201 : 200);
    }
    if ($route === 'account/password') {
        allow_methods('POST');
        $s = guard();
        if (!allow([['own-password:' . $s['username'], 5, 900]])) { fail('Too many requests', 429); }
        $p = body();
        [$raw, $csrf] = tx(fn() => new_session(change_own_password($s['user_id'], $p)));
        send_cookie($raw, time() + ABSOLUTE);
        reply(['ok' => true, 'csrf' => $csrf]);
    }
    if ($route === 'system') {
        allow_methods('GET');
        $s = staff_only(['owner', 'manager']);
        reply(['gateway' => public_gateway_info(), 'callback_configured' => gateway_config()['callback_url'] !== '',
            'counts' => ['bookings' => scalar('SELECT count(*) FROM bookings'), 'payments' => scalar('SELECT count(*) FROM payment_intents'),
                'accounts' => scalar('SELECT count(*) FROM staff_users WHERE active=1'), 'blocked_addresses' => scalar('SELECT count(*) FROM login_ip_bans')],
            'residences' => list_properties(), 'can_unblock' => $s['role'] === 'owner']);
    }
    if ($route === 'security/unblock') {
        allow_methods('POST');
        $s = staff_only(['owner']);
        reply(['ok' => true, 'cleared' => tx(fn() => clear_login_blocks($s['username']))]);
    }
    if ($route === 'analytics/summary') {
        allow_methods('GET');
        staff_only(['manager', 'owner']);
        reply(['counts' => rows('SELECT status event,COUNT(*) count FROM bookings GROUP BY status'),
            'daily' => rows('SELECT substr(created_at,1,10) day,status event,COUNT(*) count FROM bookings GROUP BY day,status ORDER BY day DESC LIMIT 120'),
            'identity_tracking' => false, 'mode' => 'OPERATIONS_LOCAL']);
    }
    if (str_starts_with($route, 'payments/nokash/')) { staff_payment_route(substr($route, 16)); }
    if (!is_post()) { fail('Unknown API endpoint', 404); }
    staff_write($route);
}

function staff_payment_route(string $name): void
{
    if (!in_array($name, ['payin', 'sync', 'payout', 'balance', 'options'], true)) { fail('Endpoint unavailable', 404); }
    allow_methods(in_array($name, ['balance', 'options'], true) ? 'GET' : 'POST');
    $s = staff_only(['manager', 'finance']);
    if (!gateway_config()['enabled']) { fail('Online payments are not connected', 503); }
    if ($name === 'balance') { reply(['balance' => (object)nk_balance()]); }
    if ($name === 'options') { reply(['payin' => (object)nk_options('payin'), 'payout' => (object)nk_options('payout')]); }
    $p = body();
    $optional = fn(string $key) => ($p[$key] ?? null) === null || $p[$key] === '' ? null : whole($p[$key]);
    if ($name === 'payin') {
        if (strtoupper(text($p['payment_method'] ?? null)) === 'I_CARD') { reply(start_card_payin(whole($p['booking_id'] ?? null), $s['username'], $optional('test_amount_xaf')), 201); }
        reply(start_payin(whole($p['booking_id'] ?? null), text($p['phone'] ?? null), text($p['payment_method'] ?? null), $s['username'], $optional('test_amount_xaf')), 201);
    }
    if ($name === 'sync') {
        if (($p['payout_id'] ?? null) !== null) { reply(sync_payout(whole($p['payout_id']), $s['username'], true)); }
        reply(sync_intent(whole($p['booking_id'] ?? null), $s['username'], true));
    }
    reply(['record' => start_payout(whole($p['amount_xaf'] ?? null), text($p['phone'] ?? null), text($p['payment_method'] ?? null), text($p['reason'] ?? null),
        $s['username'], $optional('booking_id'), ($p['auto_transfer_allow'] ?? null) === true)], 201);
}

function staff_write(string $route): void
{
    $p = body();
    $actions = ['booking/create' => 'booking:create', 'booking/transition' => 'booking:' . text($p['action'] ?? null), 'task/create' => 'task:create',
        'task/update' => 'task:update', 'maintenance/create' => 'maintenance:create', 'maintenance/update' => 'maintenance:update',
        'folio/charge' => 'folio:charge', 'pricing/rate' => 'pricing:write', 'inventory/block' => 'inventory:block'];
    if (!isset($actions[$route])) { fail('Endpoint unavailable', 404); }
    $action = $actions[$route];
    $s = guard($action);
    try {
        $record = tx(function () use ($route, $p, $s, $action) {
            $record = write_step($route, $p, $s['username']);
            if (!in_array($route, ['booking/create', 'booking/transition'], true)) { audit($s['username'], $action, $route, (string)$record['id']); }
            return $record;
        });
    } catch (Invalid $error) {
        fail($error->getMessage(), $error->status === 413 ? 413 : 409);
    }
    reply(['ok' => true, 'record' => $record, 'mode' => 'OPERATIONS_LOCAL']);
}

function required(array $p, string $key): mixed
{
    if (!array_key_exists($key, $p)) { throw new Invalid("'$key'"); }
    return $p[$key];
}
function residence_of(array $p): string
{
    $code = strtoupper(text($p['property'] ?? null) ?: 'MIAGUE');
    if (!in_array($code, PROPERTY_CODES, true)) { throw new Invalid('Unknown residence'); }
    return $code;
}

function write_step(string $route, array $p, string $actor): array
{
    if ($route === 'booking/create') { return create_booking($p, $actor); }
    if ($route === 'booking/transition') {
        $id = whole(required($p, 'id'));
        if (($p['action'] ?? null) === 'confirm') {
            $room = text($p['room_number'] ?? null);
            $booking = one('SELECT * FROM bookings WHERE id=?', [$id]);
            if (!$booking) { throw new NotFound('Reservation not found'); }
            if (!valid_room($room, $booking['property'])) { throw new Invalid('Choose an available room of this residence before confirming'); }
            if (room_conflict($room, $booking['checkin'], $booking['checkout'], $id)) { throw new Invalid('That room is already assigned for overlapping dates'); }
            run('UPDATE bookings SET room_number=? WHERE id=?', [$room, $id]);
        }
        return transition($id, text(required($p, 'action')), $actor, $p['early_checkin_confirmed'] ?? false);
    }
    if ($route === 'task/create' || $route === 'maintenance/create') {
        $title = clean($p['title'] ?? null, 120);
        $room = clean($p['room'] ?? null, 32);
        if ($title === '' || $room === '') { throw new Invalid('Room and title required'); }
        $residence = residence_of($p);
        if ($route === 'task/create') {
            run('INSERT INTO tasks(property,room,title,created_at) VALUES(?,?,?,?)', [$residence, $room, $title, utcnow()]);
            return one('SELECT * FROM tasks WHERE id=?', [insert_id()]);
        }
        $priority = $p['priority'] ?? 'normal';
        if (!in_array($priority, ['low', 'normal', 'urgent'], true)) { throw new Invalid('Invalid priority'); }
        run('INSERT INTO maintenance(property,room,title,priority,created_at) VALUES(?,?,?,?,?)', [$residence, $room, $title, $priority, utcnow()]);
        return one('SELECT * FROM maintenance WHERE id=?', [insert_id()]);
    }
    if ($route === 'task/update' || $route === 'maintenance/update') {
        $table = $route === 'task/update' ? 'tasks' : 'maintenance';
        $last = $table === 'tasks' ? 'done' : 'resolved';
        $state = $p['status'] ?? null;
        if (!in_array($state, ['open', 'in_progress', $last], true)) { throw new Invalid('Invalid status'); }
        $id = whole(required($p, 'id'));
        $record = one("SELECT * FROM $table WHERE id=?", [$id]);
        if (!$record) { throw new NotFound('Record not found'); }
        if ((['open' => 'in_progress', 'in_progress' => $last][$record['status']] ?? null) !== $state) { throw new Invalid('Invalid status transition'); }
        run("UPDATE $table SET status=? WHERE id=?", [$state, $id]);
        return one("SELECT * FROM $table WHERE id=?", [$id]);
    }
    if ($route === 'folio/charge') {
        $amount = whole(required($p, 'amount_xaf'));
        $booking = whole(required($p, 'booking_id'));
        $label = clean($p['label'] ?? null, 110);
        if ($amount <= 0 || $amount > 5000000 || $label === '') { throw new Invalid('Valid amount and label required'); }
        if (!scalar("SELECT 1 FROM bookings WHERE id=? AND status IN ('confirmed','checked_in','checked_out')", [$booking])) { throw new NotFound('Eligible booking not found'); }
        run('INSERT INTO charges(booking_id,label,amount_xaf,created_at) VALUES(?,?,?,?)', [$booking, $label, $amount, utcnow()]);
        return one('SELECT * FROM charges WHERE id=?', [insert_id()]);
    }
    if ($route === 'pricing/rate') {
        $day = iso_date(required($p, 'day'));
        $rate = whole(required($p, 'rate_xaf'));
        $reason = clean($p['reason'] ?? null, 120);
        if ($rate < 1000 || $rate > 10000000 || length($reason) < 4) { throw new Invalid('Valid rate and reason required'); }
        run('INSERT INTO rate_overrides VALUES(?,?,?,?) ON CONFLICT(day) DO UPDATE SET rate_xaf=excluded.rate_xaf,reason=excluded.reason,updated_at=excluded.updated_at', [$day, $rate, $reason, utcnow()]);
        return ['id' => $day, 'rate_xaf' => $rate];
    }
    $a = required($p, 'checkin');
    $b = required($p, 'checkout');
    $reason = clean($p['reason'] ?? null, 120);
    stay_nights($a, $b);
    $residence = residence_of($p);
    if (length($reason) < 4 || scalar("SELECT 1 FROM bookings WHERE property=? AND status IN ('pending','confirmed','checked_in') AND checkin<? AND checkout>? LIMIT 1", [$residence, $b, $a])) {
        throw new Invalid('Valid reason and unoccupied dates required');
    }
    run('INSERT INTO inventory_blocks(from_date,to_date,reason,created_at,property) VALUES(?,?,?,?,?)', [$a, $b, $reason, utcnow(), $residence]);
    return ['id' => insert_id()];
}

function lookup_receipt(array $params): never
{
    throttle('lookup', 10, 300);
    $reference = clean($params['reference'] ?? null, 24);
    $email = mb_strtolower(clean($params['email'] ?? null, 160));
    $record = one('SELECT id,reference,property,status,checkin,checkout,guests,estimate_xaf,phone FROM bookings WHERE reference=? AND email=?', [$reference, $email]);
    if (!$record) { fail('No matching request', 404); }
    $intent = intent_view($record['id']);
    $record['payable_xaf'] = payable_amount($record);
    $record['payment'] = $intent;
    $record['payment_gateway'] = public_gateway_info();
    $record['phone_hint'] = $record['phone'] ?: '';
    $record['can_pay'] = gateway_config()['enabled'] && in_array($record['status'], ['confirmed', 'checked_in'], true)
        && !in_array($intent['state'], ['paid', 'pending', 'submitting', 'unknown', 'partial'], true);
    unset($record['id'], $record['phone']);
    reply(['booking' => $record]);
}

function guest_booking_id(array $p): int
{
    $id = scalar('SELECT id FROM bookings WHERE reference=? AND email=?', [clean($p['reference'] ?? null, 24), mb_strtolower(clean($p['email'] ?? null, 160))]);
    if (!$id) { throw new NotFound('No matching request'); }
    return (int)$id;
}

function sorted_deep(mixed $value): mixed
{
    if (!is_array($value)) { return $value; }
    if (!array_is_list($value)) { ksort($value); }
    return array_map('sorted_deep', $value);
}

function booking_route(string $route): void
{
    if ($route === 'health') {
        allow_methods('GET');
        reply(['ok' => true, 'mode' => 'OPERATIONS_LOCAL', 'payment' => gateway_config()['payment_flag'], 'payment_gateway' => public_gateway_info(), 'property' => 'MIAGUE']);
    }
    if ($route === 'nokash/callback') {
        allow_methods('POST');
        $raw = (string)file_get_contents('php://input', false, null, 0, 12001);
        $payload = strlen($raw) <= 12000 && str_starts_with(ltrim($raw), '{') ? json_decode($raw, true, 32) : null;
        if (!is_array($payload)) { fail('Invalid body', 400); }
        try {
            [$result, $status] = process_callback($payload, header_value('hmac-signature'));
        } catch (GatewayError) {
            fail('Verification unavailable', 503);
        }
        reply($result, $status);
    }
    if (str_starts_with($route, 'public/nokash/')) {
        $name = substr($route, 14);
        if (!in_array($name, ['payin', 'integration-checkout', 'status'], true)) { fail('Endpoint unavailable', 404); }
        allow_methods('POST');
        if ($name === 'integration-checkout') {
            if (config('NOKASH_TEST_CHECKOUT') !== 'YES') { fail('Endpoint unavailable', 404); }
            throttle('nokash-integration', 6, 300);
            if (!gateway_config()['enabled']) { fail('Online payments are not connected', 503); }
            if (!gateway_config()['integration_mode']) { fail('Integration 200 XAF checkout is disabled in production mode', 403); }
            $p = body();
            if (empty($p['request_id']) && header_value('Idempotency-Key') !== '') { $p['request_id'] = header_value('Idempotency-Key'); }
            $result = test_checkout($p);
            reply($result, empty($result['repeated']) ? 201 : 200);
        }
        throttle('nokash-' . $name, $name === 'payin' ? 6 : 30, 300);
        if (!gateway_config()['enabled']) { fail('Online payments are not connected', 503); }
        $p = body();
        $id = guest_booking_id($p);
        if ($name === 'payin' && strtoupper(text($p['payment_method'] ?? null)) === 'I_CARD') { reply(start_card_payin($id, 'guest'), 201); }
        if ($name === 'payin') { reply(start_payin($id, text($p['phone'] ?? null), text($p['payment_method'] ?? null), 'guest'), 201); }
        reply(sync_intent($id, 'guest'));
    }
    if ($route === 'public/google-reviews') { google_reviews_route(); }
    if ($route === 'public/lookup' && is_post()) { lookup_receipt(body()); }
    if (!preg_match('#\Apublic/([^/]+)\z#', $route, $m)) { fail('Unknown API endpoint', 404); }
    allow_methods('GET', 'POST');
    is_post() ? public_write($m[1]) : public_read($m[1]);
}

function public_read(string $name): never
{
    throttle('public-read', 120, 60);
    if ($name === 'quote' || $name === 'availability') {
        $query = fn(string $key, ?string $default = null) => isset($_GET[$key]) && is_string($_GET[$key]) ? $_GET[$key] : $default;
        $wanted = $query('property', 'miague');
        $monthly = isset(MONTHLY_RATE_XAF[strtoupper($wanted)]);
        $quote = $monthly ? monthly_quote($wanted, $query('checkin'), $query('months'), $query('guests', '1'))
            : price_quote($query('checkin'), $query('checkout'), $query('guests', '1'), $wanted);
        $enabled = booking_enabled($monthly ? strtoupper($wanted) : 'MIAGUE');
        $quote = array_merge($quote, ['quote_status' => 'INDICATIVE_AWAITING_STAFF', 'inventory_source' => 'OPERATIONS_LOCAL_SQLITE', 'booking_enabled' => $enabled]);
        if (!$enabled) { $quote['available'] = false; $quote['available_rooms'] = 0; }
        if ($name === 'availability') {
            reply(['property' => $quote['property'], 'available' => $quote['available'], 'available_rooms' => $quote['available_rooms'], 'room_count' => $quote['room_count'],
                'nights' => $quote['nights'], 'total_indicative_xaf' => $quote['total_estimate_xaf'], 'currency' => 'XAF', 'not_a_guaranteed_booking' => true, 'breakdown' => $quote]);
        }
        reply($quote);
    }
    if ($name === 'lookup') { lookup_receipt($_GET); }
    if ($name === 'properties') { reply(['properties' => public_properties()]); }
    fail('Endpoint unavailable', 404);
}

function public_write(string $name): never
{
    throttle('public-write', 12, 300);
    if (!in_array($name, ['request', 'interest', 'contact'], true)) { fail('Payment and external delivery are not configured', 503); }
    $p = body();
    if (clean($p['website'] ?? null) !== '') { reply(['status' => 'received'], 202); }
    [$data, $status] = tx(function () use ($name, $p) {
        if ($name === 'request') {
            if (!matches('\+?[0-9][0-9 ()-]{6,30}', clean($p['phone'] ?? null, 32))) { throw new Invalid('A valid phone number is required'); }
            $key = header_value('Idempotency-Key') ?: ($p['request_id'] ?? null);
            $print = null;
            if ($key) {
                if (!is_string($key) || !matches('[A-Za-z0-9_.:-]{16,128}', $key)) { throw new Invalid('A valid request identifier is required'); }
                $canonical = $p;
                unset($canonical['request_id']);
                $print = digest((string)json_encode(sorted_deep($canonical), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION));
                $previous = one('SELECT * FROM booking_submissions WHERE key_hash=?', [digest($key)]);
                if ($previous) {
                    if (!hash_equals($previous['payload_hash'], $print)) { return [['error' => 'Request identifier already used for different booking details'], 409]; }
                    $record = one('SELECT reference,status,estimate_xaf,checkin,checkout,nights FROM bookings WHERE id=?', [$previous['booking_id']]);
                    return [$record + ['mode' => 'OPERATIONS_LOCAL', 'repeated' => true], 200];
                }
            }
            $record = create_booking($p, 'guest');
            if ($key) { run('INSERT INTO booking_submissions VALUES(?,?,?)', [digest($key), $print, $record['id']]); }
            return [['reference' => $record['reference'], 'status' => 'pending', 'estimate_xaf' => $record['estimate_xaf'], 'checkin' => $record['checkin'],
                'checkout' => $record['checkout'], 'nights' => $record['nights'], 'mode' => 'OPERATIONS_LOCAL'], 201];
        }
        $guest = clean($p['guest'] ?? null, 100);
        $email = mb_strtolower(clean($p['email'] ?? null, 160));
        if (length($guest) < 2 || !is_email($email)) { throw new Invalid('Valid guest name and email required'); }
        $reference = ($name === 'interest' ? 'INT-' : 'MSG-') . strtoupper(bin2hex(random_bytes(8)));
        if ($name === 'interest') {
            $residence = $p['property'] ?? null;
            if (!in_array($residence, ['ebene', 'amara'], true)) { throw new Invalid('Only future residences accept interest'); }
            if (!booking_enabled(strtoupper($residence))) { throw new Invalid('This residence is not accepting requests yet'); }
            $movein = clean($p['movein'] ?? null, 10);
            if ($movein !== '') { iso_date($movein); }
            run('INSERT INTO interests(reference,property,guest,email,movein,message,created_at) VALUES(?,?,?,?,?,?,?)', [$reference, $residence, $guest, $email, $movein, clean($p['message'] ?? null, 1500), utcnow()]);
        } else {
            $message = clean($p['message'] ?? null, 1500);
            if (length($message) < 6) { throw new Invalid('Message too short'); }
            run('INSERT INTO enquiries(reference,guest,email,reason,message,created_at) VALUES(?,?,?,?,?,?)', [$reference, $guest, $email, clean($p['reason'] ?? null, 80), $message, utcnow()]);
        }
        return [['reference' => $reference, 'status' => 'received', 'mode' => 'OPERATIONS_LOCAL'], 201];
    });
    reply($data, $status);
}
