<?php
/* Payment orchestration, callback verification and reconciliation. */
declare(strict_types=1);

const TERMINAL_STATES = ['paid', 'partial', 'failed', 'canceled', 'timeout'];
const CHECKOUT_TEST_XAF = 200;

function secret_setting(string $name): string
{
    $value = trim(config($name));
    return str_starts_with($value, 'REPLACE_WITH_') ? '' : $value;
}

function gateway_config(): array
{
    $flag = in_array(strtoupper(trim(config('NOKASH_ENABLED', 'NO'))), ['1', 'YES', 'TRUE', 'ON'], true);
    $integrator = secret_setting('NOKASH_I_SPACE_KEY');
    $app = secret_setting('NOKASH_APP_SPACE_KEY');
    $header = secret_setting('NOKASH_INTEGRATION_HEADER');
    $card = in_array(strtoupper(trim(config('NOKASH_CARD_ENABLED', 'YES'))), ['1', 'YES', 'TRUE', 'ON'], true);
    $callback = trim(config('NOKASH_CALLBACK_URL'));
    if (!str_starts_with($callback, 'https://')) { $callback = ''; }
    $enabled = $flag && $integrator !== '' && $app !== '';
    $mode = !$enabled ? 'disabled' : ($header !== '' ? 'integration' : 'production');
    return ['enabled' => $enabled, 'mode' => $mode,
        'payment_flag' => ['disabled' => 'DISABLED', 'integration' => 'NOKASH_INTEGRATION', 'production' => 'NOKASH_LIVE'][$mode],
        'integration_mode' => $header !== '', 'i_space_key' => $integrator, 'app_space_key' => $app,
        'integration_header' => $header, 'callback_url' => $callback, 'card_enabled' => $enabled && $card];
}

function public_gateway_info(): array
{
    $c = gateway_config();
    return ['provider' => 'nokash', 'enabled' => $c['enabled'], 'mode' => $c['mode'], 'integration_mode' => $c['integration_mode'],
        'currency' => 'XAF', 'country' => 'CM', 'methods' => $c['card_enabled'] ? ['MTN_MOMO', 'ORANGE_MONEY', 'I_CARD'] : ['MTN_MOMO', 'ORANGE_MONEY'],
        'card_enabled' => $c['card_enabled'], 'min_amount_xaf' => 200,
        'max_amount_xaf' => $c['integration_mode'] ? NK_INTEGRATION_MAX : 10000000, 'poll_min_interval_seconds' => NK_POLL_SECONDS];
}
function require_gateway(): void { if (!gateway_config()['enabled']) { throw new Conflict('NOKASH payment gateway is not configured'); } }
function require_card(): void { if (!gateway_config()['card_enabled']) { throw new Conflict('Card payment is not available'); } }

function mask_phone(?string $phone): string
{
    $digits = (string)preg_replace('/\D+/', '', (string)$phone);
    return strlen($digits) < 8 ? $digits : substr($digits, 0, 5) . '****' . substr($digits, -3);
}

function payable_amount(array $booking): int
{
    return (int)$booking['estimate_xaf'] + (int)scalar('SELECT COALESCE(SUM(amount_xaf),0) FROM charges WHERE booking_id=?', [$booking['id']]);
}

function intent_view(int $bookingId): array
{
    $row = one('SELECT provider,external_reference,amount_xaf,currency,state,provider_transaction_id,payment_method,payer_phone,status_reason,updated_at,paid_at,attempt_count,checkout_url FROM payment_intents WHERE booking_id=?', [$bookingId]);
    if (!$row) { return ['state' => 'not_initiated', 'currency' => 'XAF']; }
    $row['payer_phone_masked'] = mask_phone($row['payer_phone']);
    unset($row['payer_phone']);
    /* Only a card payment that is still open exposes its dedicated NOKASH page. */
    if ($row['payment_method'] !== 'I_CARD' || $row['state'] !== 'pending') { unset($row['checkout_url']); }
    return $row;
}

function staff_payments(): array
{
    return rows('SELECT p.id,p.booking_id,p.provider,p.external_reference,p.amount_xaf,p.currency,p.state,p.provider_transaction_id,p.payment_method,p.payer_phone,p.status_reason,p.updated_at,p.paid_at,p.attempt_count,b.reference AS booking_reference,b.guest AS guest FROM payment_intents p JOIN bookings b ON b.id=p.booking_id ORDER BY p.id DESC');
}
function staff_payouts(): array
{
    return rows('SELECT po.*,b.reference AS booking_reference FROM payment_payouts po LEFT JOIN bookings b ON b.id=po.booking_id ORDER BY po.id DESC');
}

function ussd(string $method): array
{
    return $method === 'ORANGE_MONEY'
        ? ['code' => '#150#', 'fr' => 'Validez la demande Orange Money sur votre téléphone (#150#) avec votre code secret.', 'en' => 'Approve the Orange Money prompt on your phone (#150#) with your PIN.']
        : ['code' => '*126#', 'fr' => 'Validez la demande MTN Mobile Money sur votre téléphone (*126#) avec votre code PIN.', 'en' => 'Approve the MTN Mobile Money prompt on your phone (*126#) with your PIN.'];
}

function payment_event(string $direction, string $transaction, string $reference, string $status, int $amount, string $phone, string $reason, int $signed, string $source, string $raw): void
{
    run("INSERT OR IGNORE INTO payment_events(provider,direction,provider_transaction_id,external_reference,status,amount_xaf,phone,status_reason,signature_valid,source,raw_payload,created_at) VALUES('NOKASH',?,?,?,?,?,?,?,?,?,?,?)",
        [$direction, $transaction, $reference, $status, $amount, $phone, $reason, $signed, $source, $raw, utcnow()]);
}

/* Applies a verified provider status to a payin or payout row. Call inside tx(). */
function reconcile(string $kind, array $row, array $data, string $source, string $actor, int $signed = 0, string $raw = ''): array
{
    $payin = $kind === 'payin';
    $table = $payin ? 'payment_intents' : 'payment_payouts';
    $entity = $payin ? 'payment' : 'payout';
    $storedPhone = $payin ? $row['payer_phone'] : $row['beneficiary_phone'];
    $now = utcnow();
    $txid = text($data['id'] ?? null);
    $order = text($data['orderId'] ?? null);
    $status = strtoupper(trim(text($data['status'] ?? null)));
    $reason = trim(text($data['statusReason'] ?? null));
    $phone = text($data['phone'] ?? null);
    $amount = nk_parse_amount($data['amount'] ?? null) ?? -1;
    $card = $payin && ($row['payment_method'] ?? '') === 'I_CARD'; /* card payments carry no phone number */
    $mismatch = $txid === '' || $order !== $row['external_reference'] || $amount !== (int)$row['amount_xaf'] || (!$card && $phone !== $storedPhone)
        || (($row['provider_transaction_id'] ?? '') !== '' && $row['provider_transaction_id'] !== $txid);
    run("UPDATE $table SET last_status_check_at=? WHERE id=?", [microtime(true), $row['id']]);

    if ($status === 'PENDING' && in_array($row['state'], ['unknown', 'submitting'], true)) {
        if ($mismatch) { throw new GatewayError('Pending transaction verification mismatch'); }
        run("UPDATE $table SET provider_transaction_id=?,state='pending',status_reason='',updated_at=? WHERE id=?", [$txid, $now, $row['id']]);
    }
    if ($status === 'SUCCESS') {
        if ($mismatch) { throw new GatewayError('NOKASH verification mismatch on orderId or amount', 'fix_request'); }
        payment_event($kind, $txid, $row['external_reference'], 'SUCCESS', $amount, $phone, '', $signed, $source, $raw);
        if ($payin && $row['state'] !== 'paid') {
            $booking = one('SELECT * FROM bookings WHERE id=?', [$row['booking_id']]);
            $full = $booking && $amount >= payable_amount($booking);
            run('UPDATE payment_intents SET state=?,status_reason=?,paid_at=?,updated_at=?,provider_transaction_id=? WHERE id=?',
                [$full ? 'paid' : 'partial', $full ? '' : 'Payment does not cover booking total; reconcile manually', $full ? $now : '', $now, $txid, $row['id']]);
            audit($actor, $full ? 'payment:nokash_paid' : 'payment:nokash_partial', 'payment', $row['external_reference'], $now);
        } elseif (!$payin && $row['state'] !== 'paid') {
            run("UPDATE payment_payouts SET state='paid',status_reason='',updated_at=?,provider_transaction_id=? WHERE id=?", [$now, $txid, $row['id']]);
            audit($actor, 'payout:nokash_paid', 'payout', $row['external_reference'], $now);
        }
    } elseif (in_array($status, NK_FAILURES, true)) {
        if ($mismatch) { throw new GatewayError('Failed transaction verification mismatch'); }
        payment_event($kind, $txid, $row['external_reference'], $status, max(0, $amount), $phone, $reason, $signed, $source, $raw);
        if (!in_array($row['state'], $payin ? ['paid', 'partial'] : ['paid'], true)) {
            $state = strtolower($status);
            run("UPDATE $table SET state=?,status_reason=?,updated_at=? WHERE id=?", [$state, $reason, $now, $row['id']]);
            audit($actor, "$entity:nokash_$state", $entity, $row['external_reference'], $now);
        }
    }
    return one("SELECT * FROM $table WHERE id=?", [$row['id']]);
}

/* A refusal that moved no money may be retried; anything uncertain must be reconciled. */
function after_failed_submit(Throwable $error): array
{
    return $error instanceof GatewayError && !$error->moneyMayHaveMoved
        ? ['failed', 'Rejected by NOKASH; no money moved'] : ['unknown', 'Reconcile with NOKASH before retry'];
}

/* Reserves the unique order durably before the gateway is contacted. $validate($order, $amount) returns [payer phone, payment method]. */
function reserve_payin(int $bookingId, string $actor, ?int $testAmount, callable $validate): array
{
    $gateway = gateway_config();
    $now = utcnow();
    return tx(function () use ($bookingId, $actor, $testAmount, $validate, $gateway, $now) {
        $booking = one('SELECT * FROM bookings WHERE id=?', [$bookingId]);
        if (!$booking) { throw new NotFound('Reservation not found'); }
        if (!in_array($booking['status'], ['confirmed', 'checked_in'], true)) { throw new Conflict('Reservation must be confirmed before payment can start'); }
        $existing = one('SELECT * FROM payment_intents WHERE booking_id=?', [$bookingId]);
        if ($existing && $existing['state'] === 'paid') { throw new Conflict('Booking is already paid'); }
        if ($existing && in_array($existing['state'], ['pending', 'submitting', 'unknown', 'partial'], true)) { throw new Conflict('A payment is already pending or requires reconciliation'); }
        $attempt = $existing ? (int)($existing['attempt_count'] ?: 1) + 1 : 1;
        $amount = payable_amount($booking);
        if ($testAmount !== null) {
            if ($actor === 'guest' || !$gateway['integration_mode']) { throw new Invalid('Custom integration test amounts require staff access in integration mode'); }
            if ($testAmount < 200 || $testAmount > NK_INTEGRATION_MAX) { throw new Invalid('Integration test amount must be between 200 and 1,000 XAF'); }
            if ($testAmount !== $amount) { throw new Invalid('Test amount must equal the full booking balance; partial settlement is not supported'); }
        }
        $order = "BO-NK-{$booking['reference']}-$attempt-" . strtoupper(bin2hex(random_bytes(3)));
        [$normalized, $resolved] = $validate($order, $amount);
        run("INSERT INTO payment_intents(booking_id,provider,external_reference,amount_xaf,currency,state,provider_transaction_id,checkout_url,updated_at,payment_method,payer_phone,status_reason,last_status_check_at,paid_at,attempt_count) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(booking_id) DO UPDATE SET provider=excluded.provider,external_reference=excluded.external_reference,amount_xaf=excluded.amount_xaf,currency=excluded.currency,state=excluded.state,provider_transaction_id='',checkout_url='',updated_at=excluded.updated_at,payment_method=excluded.payment_method,payer_phone=excluded.payer_phone,status_reason='',last_status_check_at=0,paid_at='',attempt_count=excluded.attempt_count",
            [$bookingId, 'NOKASH', $order, $amount, 'XAF', 'submitting', '', '', $now, $resolved, $normalized, '', 0, '', $attempt]);
        audit($actor, 'payment:nokash_submitting', 'payment', $order, $now);
        return [$booking, $order, $amount, $normalized, $resolved];
    });
}

function start_payin(int $bookingId, string $phone, string $method, string $actor = 'guest', ?int $testAmount = null): array
{
    $gateway = gateway_config();
    require_gateway();
    [$booking, $order, $amount, $normalized, $method] = reserve_payin($bookingId, $actor, $testAmount,
        fn(string $order, int $amount) => nk_validate($order, $amount, $phone, $method, $gateway['callback_url']));
    try {
        $result = nk_payin($order, $amount, $normalized, $method, $booking['guest'], $booking['email']);
        if ($result['order_id'] !== $order || $result['amount_xaf'] !== $amount || $result['phone'] !== $normalized) {
            throw new GatewayError('Gateway response does not match request', 'check_status_before_retry', true);
        }
    } catch (Throwable $error) {
        [$state, $reason] = after_failed_submit($error);
        run("UPDATE payment_intents SET state=?,status_reason=?,updated_at=? WHERE external_reference=? AND state='submitting'", [$state, $reason, utcnow(), $order]);
        throw $error;
    }
    $view = tx(function () use ($result, $order, $bookingId) {
        run("UPDATE payment_intents SET state=CASE WHEN state IN ('submitting','unknown') THEN 'pending' ELSE state END,provider_transaction_id=CASE WHEN provider_transaction_id='' THEN ? ELSE provider_transaction_id END,updated_at=?,last_status_check_at=? WHERE external_reference=?",
            [$result['transaction_id'], utcnow(), microtime(true), $order]);
        return intent_view($bookingId);
    });
    return ['provider' => 'nokash', 'booking_reference' => $booking['reference'], 'intent' => $view, 'payment_method' => $method,
        'phone_masked' => mask_phone($normalized), 'instructions' => ussd($method)];
}

/* Card payment (I_CARD): same ledger and status flow, but the guest completes it on the NOKASH page (payment_url). */
function start_card_payin(int $bookingId, string $actor = 'guest', ?int $testAmount = null): array
{
    $gateway = gateway_config();
    require_gateway();
    require_card();
    [$booking, $order, $amount] = reserve_payin($bookingId, $actor, $testAmount, function (string $order, int $amount) use ($gateway) {
        nk_validate_order($order, $amount, $gateway['callback_url']);
        return ['', 'I_CARD'];
    });
    try {
        $result = nk_card_payin($order, $amount, $booking['guest'], $booking['email']);
        if ($result['order_id'] !== $order || $result['amount_xaf'] !== $amount) {
            throw new GatewayError('Gateway response does not match request', 'check_status_before_retry', true);
        }
    } catch (Throwable $error) {
        [$state, $reason] = after_failed_submit($error);
        run("UPDATE payment_intents SET state=?,status_reason=?,updated_at=? WHERE external_reference=? AND state='submitting'", [$state, $reason, utcnow(), $order]);
        throw $error;
    }
    $view = tx(function () use ($result, $order, $bookingId) {
        run("UPDATE payment_intents SET state=CASE WHEN state IN ('submitting','unknown') THEN 'pending' ELSE state END,provider_transaction_id=CASE WHEN provider_transaction_id='' THEN ? ELSE provider_transaction_id END,checkout_url=?,updated_at=?,last_status_check_at=? WHERE external_reference=?",
            [$result['transaction_id'], $result['payment_url'], utcnow(), microtime(true), $order]);
        return intent_view($bookingId);
    });
    return ['provider' => 'nokash', 'booking_reference' => $booking['reference'], 'intent' => $view, 'payment_method' => 'I_CARD',
        'payment_url' => $result['payment_url']];
}

function sync_intent(int $bookingId, string $actor, bool $force = false): array
{
    require_gateway();
    $intent = one('SELECT * FROM payment_intents WHERE booking_id=?', [$bookingId]);
    if (!$intent) { return ['intent' => ['state' => 'not_initiated', 'currency' => 'XAF'], 'checked' => false, 'final' => false]; }
    $final = in_array($intent['state'], TERMINAL_STATES, true);
    if ($final || !$intent['provider_transaction_id']) { return ['intent' => intent_view($bookingId), 'checked' => false, 'final' => $final]; }
    $elapsed = microtime(true) - (float)$intent['last_status_check_at'];
    if (!$force && $elapsed < NK_POLL_SECONDS) {
        return ['intent' => intent_view($bookingId), 'checked' => false, 'final' => false, 'next_poll_in_seconds' => (int)(NK_POLL_SECONDS - $elapsed) + 1];
    }
    $data = nk_status($intent['provider_transaction_id']);
    return tx(function () use ($intent, $data, $actor, $bookingId) {
        $fresh = one('SELECT * FROM payment_intents WHERE id=?', [$intent['id']]);
        $updated = reconcile('payin', $fresh, $data, 'status_611', $actor);
        return ['intent' => intent_view($bookingId), 'checked' => true, 'final' => in_array($updated['state'], TERMINAL_STATES, true)];
    });
}

function start_payout(int $amount, string $phone, string $method, string $reason, string $actor, ?int $bookingId, bool $autoTransfer): array
{
    $gateway = gateway_config();
    require_gateway();
    $reason = mb_substr(trimmed($reason), 0, 160);
    if (length($reason) < 4) { throw new Invalid('Payout reason must contain at least 4 characters'); }
    if ($bookingId !== null && !scalar('SELECT 1 FROM bookings WHERE id=?', [$bookingId])) { throw new NotFound('Referenced booking not found'); }
    $order = 'BO-PO-' . strtoupper(bin2hex(random_bytes(5)));
    [$normalized, $method] = nk_validate($order, $amount, $phone, $method, $gateway['callback_url']);
    $now = utcnow();
    $id = tx(function () use ($normalized, $amount, $bookingId, $order, $method, $reason, $actor, $now) {
        if (scalar("SELECT 1 FROM payment_payouts WHERE beneficiary_phone=? AND amount_xaf=? AND state IN ('submitting','unknown','pending','paid') LIMIT 1", [$normalized, $amount])) {
            throw new Conflict('A matching payout is pending, requires reconciliation, or already succeeded; verify manually');
        }
        run('INSERT INTO payment_payouts(booking_id,provider,external_reference,payment_method,beneficiary_phone,amount_xaf,currency,reason,state,provider_transaction_id,status_reason,last_status_check_at,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            [$bookingId, 'NOKASH', $order, $method, $normalized, $amount, 'XAF', $reason, 'submitting', '', '', 0, $actor, $now, $now]);
        $id = insert_id();
        audit($actor, 'payout:nokash_submitting', 'payout', $order, $now);
        return $id;
    });
    try {
        $result = nk_payout($order, $amount, $normalized, $method, $autoTransfer);
        if ($result['order_id'] !== $order || $result['amount_xaf'] !== $amount || $result['phone'] !== $normalized) {
            throw new GatewayError('Gateway response does not match request', 'check_status_before_retry', true);
        }
    } catch (Throwable $error) {
        [$state, $why] = after_failed_submit($error);
        run("UPDATE payment_payouts SET state=?,status_reason=?,updated_at=? WHERE id=? AND state='submitting'", [$state, $why, utcnow(), $id]);
        throw $error;
    }
    return tx(function () use ($result, $id) {
        run("UPDATE payment_payouts SET state=CASE WHEN state IN ('submitting','unknown') THEN 'pending' ELSE state END,provider_transaction_id=CASE WHEN provider_transaction_id='' THEN ? ELSE provider_transaction_id END,updated_at=?,last_status_check_at=? WHERE id=?",
            [$result['transaction_id'], utcnow(), microtime(true), $id]);
        return one('SELECT * FROM payment_payouts WHERE id=?', [$id]);
    });
}

function sync_payout(int $id, string $actor, bool $force = false): array
{
    require_gateway();
    $payout = one('SELECT * FROM payment_payouts WHERE id=?', [$id]);
    if (!$payout) { throw new NotFound('Payout not found'); }
    $final = in_array($payout['state'], TERMINAL_STATES, true);
    if ($final || !$payout['provider_transaction_id']) { return ['payout' => $payout, 'checked' => false, 'final' => $final]; }
    $elapsed = microtime(true) - (float)$payout['last_status_check_at'];
    if (!$force && $elapsed < NK_POLL_SECONDS) { return ['payout' => $payout, 'checked' => false, 'final' => false, 'next_poll_in_seconds' => (int)(NK_POLL_SECONDS - $elapsed) + 1]; }
    $data = nk_status($payout['provider_transaction_id']);
    $updated = tx(fn() => reconcile('payout', one('SELECT * FROM payment_payouts WHERE id=?', [$id]), $data, 'status_611', $actor));
    return ['payout' => $updated, 'checked' => true, 'final' => in_array($updated['state'], TERMINAL_STATES, true)];
}

/* Returns [response, http status]. A SUCCESS callback is re-verified with NOKASH before crediting. */
function process_callback(array $payload, string $signature): array
{
    $gateway = gateway_config();
    if ($gateway['i_space_key'] === '') { return [['error' => 'NOKASH gateway is not configured'], 503]; }
    if (!nk_verify_callback($payload, $signature, $gateway['i_space_key'])) {
        audit('nokash-callback', 'payment:nokash_callback_invalid_signature', 'payment', mb_substr(text($payload['orderId'] ?? null) ?: 'unknown', 0, 80));
        return [['error' => 'Invalid signature'], 401];
    }
    $txid = trim(text($payload['id'] ?? null));
    $order = trim(text($payload['orderId'] ?? null));
    $status = strtoupper(trim(text($payload['status'] ?? null)));
    if ($txid === '' || $order === '') { return [['error' => 'Missing transaction id or order reference'], 400]; }
    $raw = mb_substr((string)json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), 0, 4000);
    if ($status !== '' && scalar("SELECT 1 FROM payment_events WHERE provider='NOKASH' AND provider_transaction_id=? AND status=?", [$txid, $status])) {
        return [['ok' => true, 'duplicate' => true], 200];
    }
    $intent = one('SELECT * FROM payment_intents WHERE provider_transaction_id=? OR external_reference=? LIMIT 1', [$txid, $order]);
    $payout = $intent ? null : one('SELECT * FROM payment_payouts WHERE provider_transaction_id=? OR external_reference=? LIMIT 1', [$txid, $order]);
    if (!$intent && !$payout) {
        audit('nokash-callback', 'payment:nokash_callback_unmatched', 'payment', $order);
        return [['ok' => true, 'matched' => false], 200];
    }
    $kind = $intent ? 'payin' : 'payout';
    $table = $intent ? 'payment_intents' : 'payment_payouts';
    $id = ($intent ?: $payout)['id'];
    if (in_array($status, NK_FAILURES, true)) {
        tx(fn() => reconcile($kind, one("SELECT * FROM $table WHERE id=?", [$id]), $payload, 'callback', 'nokash-callback', 1, $raw));
        return [['ok' => true, 'status' => $status], 200];
    }
    if ($status !== 'SUCCESS') { return [['ok' => true, 'ignored' => true], 200]; }
    $verified = nk_status($txid);
    if (text($verified['id'] ?? null) !== $txid) { throw new GatewayError('Provider transaction id mismatch'); }
    tx(fn() => reconcile($kind, one("SELECT * FROM $table WHERE id=?", [$id]), $verified, 'callback+status_611', 'nokash-callback', 1, $raw));
    $final = strtoupper(text($verified['status'] ?? null));
    return [['ok' => true, 'verified' => $final === 'SUCCESS', 'status' => $final], 200];
}

/* 200 XAF test checkout; creates a confirmed stay, so it stays off unless switched on. */
function test_checkout(array $payload): array
{
    $gateway = gateway_config();
    require_gateway();
    if (!$gateway['integration_mode']) { throw new Forbidden('Integration 200 XAF checkout is only available in NOKASH integration mode'); }
    $checkin = clean($payload['checkin'] ?? null, 10);
    $checkout = clean($payload['checkout'] ?? null, 10);
    $nights = stay_nights($checkin, $checkout);
    $guest = clean($payload['guest'] ?? null, 100);
    $email = mb_strtolower(clean($payload['email'] ?? null, 160));
    if (length($guest) < 2 || !is_email($email)) { throw new Invalid('Valid guest name and email are required'); }
    $raw = $payload['guests'] ?? 1;
    if (is_bool($raw)) { throw new Invalid('Guests must be an integer'); }
    $guests = whole($raw, 'Guests must be an integer');
    if ($guests < 1 || $guests > 2) { throw new Invalid('Miague studios accommodate 1 or 2 guests'); }
    [$phone, $method] = nk_validate('BO-PRECHECK', CHECKOUT_TEST_XAF, clean($payload['phone'] ?? null, 32), clean($payload['payment_method'] ?? null, 32), $gateway['callback_url']);
    $request = $payload['request_id'] ?? null;
    $key = $print = null;
    if ($request !== null && $request !== '') {
        if (!is_string($request) || !matches('[A-Za-z0-9_.:-]{16,128}', $request)) { throw new Invalid('A valid request identifier is required'); }
        $canonical = ['checkin' => $checkin, 'checkout' => $checkout, 'email' => $email, 'guest' => $guest, 'guests' => $guests, 'payment_method' => $method, 'phone' => $phone];
        $print = digest((string)json_encode($canonical, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
        $key = digest($request);
    }
    [$repeated, $booking] = tx(function () use ($key, $print, $checkin, $checkout, $guests, $guest, $email, $phone, $nights) {
        if ($key && ($previous = one('SELECT * FROM booking_submissions WHERE key_hash=?', [$key]))) {
            if (!hash_equals($previous['payload_hash'], $print)) { throw new Conflict('Request identifier already used for different booking details'); }
            return [true, one('SELECT id,reference,status,guest,email,checkin,checkout,nights,guests,estimate_xaf FROM bookings WHERE id=?', [$previous['booking_id']])];
        }
        if (!booking_enabled()) { throw new Invalid('Booking is currently closed for this residence'); }
        if (!price_quote($checkin, $checkout, $guests)['available']) { throw new Invalid('Dates unavailable in demo inventory'); }
        $reference = new_reference();
        $now = utcnow();
        run('INSERT INTO bookings(reference,guest,email,phone,checkin,checkout,guests,nights,estimate_xaf,status,created_at,updated_at,identity_type,identity_number,subtotal_xaf) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            [$reference, $guest, $email, $phone, $checkin, $checkout, $guests, $nights, CHECKOUT_TEST_XAF, 'confirmed', $now, $now, '', '', CHECKOUT_TEST_XAF]);
        $id = insert_id();
        audit('guest_integration', 'booking:create_integration_200xaf', 'booking', $reference, $now);
        if ($key) { run('INSERT INTO booking_submissions VALUES(?,?,?)', [$key, $print, $id]); }
        return [false, one('SELECT id,reference,status,guest,email,checkin,checkout,nights,guests,estimate_xaf FROM bookings WHERE id=?', [$id])];
    });
    if ($repeated) {
        $view = intent_view($booking['id']);
        $payable = payable_amount($booking);
        $used = ($view['payment_method'] ?? '') ?: $method;
        unset($booking['id']);
        return ['ok' => true, 'repeated' => true, 'integration_mode' => true, 'amount_xaf' => CHECKOUT_TEST_XAF, 'booking' => $booking + ['payable_xaf' => $payable],
            'payment' => $view, 'payment_method' => $used, 'phone_masked' => ($view['payer_phone_masked'] ?? '') ?: mask_phone($phone), 'instructions' => ussd($used)];
    }
    $payin = start_payin($booking['id'], $phone, $method, 'guest_integration');
    unset($booking['id']);
    return ['ok' => true, 'integration_mode' => true, 'amount_xaf' => CHECKOUT_TEST_XAF, 'booking' => $booking + ['payable_xaf' => CHECKOUT_TEST_XAF],
        'payment' => $payin['intent'], 'payment_method' => $payin['payment_method'], 'phone_masked' => $payin['phone_masked'], 'instructions' => $payin['instructions']];
}
