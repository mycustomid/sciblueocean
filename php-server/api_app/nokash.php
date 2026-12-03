<?php
/* NOKASH v6 client: payin/payout v4.07, status 611, balance v3.01. */
declare(strict_types=1);

const NK_BASE = 'https://api.nokash.app';
const NK_PAYIN = '/lapas-on-trans/trans/api-payin-request/407';
const NK_PAYOUT = '/lapas-on-trans/trans/api-payout-request/407';
const NK_STATUS = '/lapas-on-trans/trans/611/status-request';
const NK_OPTIONS_PAYIN = '/lapas-on-trans/transaction-options/payin';
const NK_OPTIONS_PAYOUT = '/lapas-on-trans/trans/api-payout-request/options/payout';
const NK_AUTH = '/lapas-on-trans/trans/auth';
const NK_BALANCE = '/lapas-on-trans/trans/301/get-balance';
const NK_FAILURES = ['FAILED', 'CANCELED', 'TIMEOUT'];
const NK_INTEGRATION_MAX = 1000;
const NK_POLL_SECONDS = 30;

class GatewayError extends RuntimeException
{
    public function __construct(string $message, public string $retry = 'check_status_before_retry', public bool $moneyMayHaveMoved = false)
    {
        parent::__construct($message);
    }
}

function nk_parse_amount(mixed $raw): ?int
{
    if (is_int($raw)) { return $raw; }
    if (is_float($raw) && is_finite($raw) && floor($raw) === $raw) { return (int)$raw; }
    if (is_string($raw) && preg_match('/\A\s*(\d{1,15})(\.0+)?\s*\z/', $raw, $m)) { return (int)$m[1]; }
    return null;
}

function nk_phone(string $phone): string
{
    $digits = (string)preg_replace('/\D+/', '', $phone);
    if (str_starts_with($digits, '00237')) { $digits = substr($digits, 2); }
    elseif (strlen($digits) === 9 && str_starts_with($digits, '6')) { $digits = '237' . $digits; }
    if (!str_starts_with($digits, '2376') || strlen($digits) !== 12) { throw new Invalid('Phone must be a valid Cameroon mobile number (2376XXXXXXXX)'); }
    return $digits;
}

function nk_method(string $phone): string
{
    if (preg_match('/\A(?:237)?6(5[0-4]\d{6}|7\d{7}|8[0-4]\d{6})\z/', $phone)) { return 'MTN_MOMO'; }
    if (preg_match('/\A(?:237)?6(40\d{6}|5[5-9]\d{6}|8[5-9]\d{6}|9\d{7})\z/', $phone)) { return 'ORANGE_MONEY'; }
    throw new Invalid('Unable to detect Cameroon Mobile Money operator; specify MTN_MOMO or ORANGE_MONEY');
}

/* Checks shared by every payin: amount, order id and callback URL. */
function nk_validate_order(string $order, mixed $amount, string $callback): void
{
    if (!is_int($amount)) { throw new Invalid('amount_xaf must be a positive integer'); }
    if ($amount < 200 || $amount > 10000000) { throw new Invalid('amount_xaf must be between 200 and 10,000,000 XAF'); }
    if (!preg_match('/\A[A-Za-z0-9_.:-]{4,80}\z/', $order)) { throw new Invalid('order_id must be 4-80 URL-safe characters'); }
    if ($callback !== '' && !str_starts_with($callback, 'https://')) { throw new Invalid('callback_url must use HTTPS'); }
}

/* Returns [normalized phone, payment method]. */
function nk_validate(string $order, mixed $amount, string $phone, string $method, string $callback): array
{
    nk_validate_order($order, $amount, $callback);
    $normalized = nk_phone($phone);
    $method = strtoupper(trim($method));
    if ($method === '') { $method = nk_method($normalized); }
    elseif (!in_array($method, ['MTN_MOMO', 'ORANGE_MONEY'], true)) { throw new Invalid('Only MTN_MOMO and ORANGE_MONEY are supported for Cameroon'); }
    return [$normalized, $method];
}

/* Signed text of a callback value, matching how the previous service printed it. */
function nk_signed_value(mixed $value): string
{
    if ($value === null) { return 'null'; }
    if (is_bool($value)) { return $value ? 'True' : 'False'; }
    if (is_float($value) && floor($value) === $value) { return number_format($value, 1, '.', ''); }
    return is_scalar($value) ? (string)$value : (string)json_encode($value);
}

/* The signature is either "t=<unix>,s=<hex>" (Mobile Money) or the bare hex digest. */
function nk_header_signature(string $header): string
{
    $header = trim($header);
    if (preg_match('/\A[0-9a-fA-F]{64}\z/', $header)) { return strtolower($header); }
    $parts = [];
    foreach (explode(',', $header) as $item) {
        if (str_contains($item, '=')) { [$k, $v] = explode('=', $item, 2); $parts[trim($k)] = trim($v); }
    }
    $signature = strtolower($parts['s'] ?? '');
    return preg_match('/\A[0-9a-f]{64}\z/', $signature) ? $signature : '';
}

/* Mobile Money signs id:amount:orderId:status:phone; card payments sign id:amount:orderId:status:user_name. */
function nk_verify_callback(array $body, string $header, string $key): bool
{
    if ($header === '' || $key === '') { return false; }
    $signature = nk_header_signature($header);
    if ($signature === '') { return false; }
    /* The amount may be printed as 5000 or 5000.0 depending on the sender; both spellings are tried. */
    $amount = $body['amount'] ?? null;
    $spellings = [nk_signed_value($amount)];
    if (is_numeric($amount) && floor((float)$amount) == (float)$amount) { $spellings[] = (string)(int)$amount; }
    foreach (['phone', 'user_name'] as $last) {
        foreach (array_unique($spellings) as $spelling) {
            $parts = array_map(fn($field) => nk_signed_value($body[$field] ?? null), ['id', 'amount', 'orderId', 'status', $last]);
            $parts[1] = $spelling;
            if (hash_equals(hash_hmac('sha256', implode(':', $parts), $key), $signature)) { return true; }
        }
    }
    return false;
}

/* [retry action, money may have moved] per NOKASH guide v6 section 10. */
function nk_classify(string $status, string $message, ?int $http = null): array
{
    $status = strtoupper(trim($status));
    $message = strtolower(trim($message));
    if (str_ends_with($status, '_BAD_INFOS')) { return ['fix_request', false]; }
    if (str_ends_with($status, '_ERROR') && (str_contains($message, 'not available') || str_contains($message, 'unavailable'))) { return ['retry_later_new_order', false]; }
    if (str_ends_with($status, '_ERROR') || str_ends_with($status, '_UNKNOW')) { return ['check_status_before_retry', true]; }
    if (in_array($http, [400, 401, 403, 404], true)) { return ['fix_request', false]; }
    return ['check_status_before_retry', true];
}

function nk_request(string $method, string $path, ?array $payload = null, array $headers = [], array $query = []): array
{
    $gateway = gateway_config();
    $url = rtrim(config('NOKASH_BASE_URL', NK_BASE), '/') . $path . ($query ? '?' . http_build_query($query) : '');
    $lines = ['Content-Type: application/json', 'Accept: application/json', 'User-Agent: SCI-Blue-Ocean-PMS/2.0'];
    if ($gateway['integration_header'] !== '') { $lines[] = 'X-NK-Integration: ' . $gateway['integration_header']; }
    foreach ($headers as $name => $value) { $lines[] = "$name: $value"; }
    $curl = curl_init($url);
    curl_setopt_array($curl, [CURLOPT_CUSTOMREQUEST => $method, CURLOPT_RETURNTRANSFER => true, CURLOPT_HTTPHEADER => $lines,
        CURLOPT_TIMEOUT => 20, CURLOPT_CONNECTTIMEOUT => 10, CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_PROTOCOLS => config('NOKASH_BASE_URL') === '' ? CURLPROTO_HTTPS : CURLPROTO_HTTP | CURLPROTO_HTTPS]);
    if ($payload !== null) { curl_setopt($curl, CURLOPT_POSTFIELDS, json_encode($payload)); }
    elseif ($method === 'POST') { curl_setopt($curl, CURLOPT_POSTFIELDS, ''); }
    $body = curl_exec($curl);
    $http = (int)curl_getinfo($curl, CURLINFO_HTTP_CODE);
    curl_close($curl);
    $data = is_string($body) ? json_decode($body, true) : null;
    if ($body === false || $http === 0) { throw new GatewayError('NOKASH gateway unavailable or timed out', 'check_status_before_retry', true); }
    if ($http !== 200 && $http !== 201) {
        $status = is_array($data) ? text($data['status'] ?? null) : '';
        $message = (is_array($data) ? text($data['message'] ?? null) : '') ?: "Gateway HTTP $http";
        [$retry, $moved] = nk_classify($status, $message, $http);
        throw new GatewayError($message, $retry, $moved);
    }
    if (!is_array($data)) { throw new GatewayError('NOKASH gateway unavailable or timed out', 'check_status_before_retry', true); }
    return $data;
}

function nk_expect(array $response, string $status, string $fallback): array
{
    if (($response['status'] ?? null) !== $status) {
        $nk = text($response['status'] ?? null);
        $message = text($response['message'] ?? null) ?: $fallback;
        [$retry, $moved] = nk_classify($nk, $message);
        throw new GatewayError($message, $retry, $moved);
    }
    return $response;
}

function nk_integration_headers(array $extra = []): array
{
    $header = gateway_config()['integration_header'];
    return ($header !== '' ? ['X-NK-Integration' => $header] : []) + $extra;
}

function nk_auth_code(bool $withApp = false): string
{
    $gateway = gateway_config();
    $query = ['i_space_key' => $gateway['i_space_key']] + ($withApp ? ['app_space_key' => $gateway['app_space_key']] : []);
    $response = nk_expect(nk_request('POST', NK_AUTH, null, [], $query), 'LOGIN_SUCCESS', 'Authorization failed');
    $code = trim(text($response['data'] ?? null));
    if ($code === '') { throw new GatewayError('Authorization returned empty auth-code', 'fix_request'); }
    return $code;
}

function nk_transfer_payload(string $order, int $amount, string $phone, string $method, string $name, string $email): array
{
    $gateway = gateway_config();
    $payload = ['i_space_key' => $gateway['i_space_key'], 'app_space_key' => $gateway['app_space_key'], 'payment_type' => 'CM_MOBILEMONEY',
        'country' => 'CM', 'payment_method' => $method, 'order_id' => $order, 'amount' => (string)$amount, 'user_data' => ['user_phone' => $phone]];
    if ($name !== '') { $payload['user_data']['user_name'] = $name; }
    if ($email !== '') { $payload['user_data']['user_email'] = $email; }
    if ($gateway['callback_url'] !== '') { $payload['callback_url'] = $gateway['callback_url']; }
    return $payload;
}

function nk_transfer_result(array $response, string $order, int $amount, string $phone, string $missing): array
{
    $data = $response['data'] ?? null;
    if (!is_array($data) || empty($data['id'])) { throw new GatewayError($missing, 'check_status_before_retry', true); }
    return ['transaction_id' => (string)$data['id'], 'order_id' => text($data['orderId'] ?? null) ?: $order,
        'amount_xaf' => nk_parse_amount($data['amount'] ?? $amount), 'phone' => text($data['phone'] ?? null) ?: $phone];
}

function nk_payin(string $order, int $amount, string $phone, string $method, string $name, string $email): array
{
    $gateway = gateway_config();
    $signature = hash_hmac('sha256', "$order:$amount:$phone:{$gateway['app_space_key']}", $gateway['i_space_key']);
    $response = nk_request('POST', NK_PAYIN, nk_transfer_payload($order, $amount, $phone, $method, $name, $email),
        ['hmac-signature' => 't=' . time() . ',s=' . $signature]);
    nk_expect($response, 'REQUEST_OK', 'Gateway rejected payin request');
    return nk_transfer_result($response, $order, $amount, $phone, 'Gateway response missing transaction id');
}

/* The payer name accepts letters, digits and spaces only: accents are folded to plain letters (Hélène -> Helene). */
function nk_card_name(string $name): string
{
    $name = strtr($name, ['À'=>'A','Á'=>'A','Â'=>'A','Ã'=>'A','Ä'=>'A','Å'=>'A','Æ'=>'AE','Ç'=>'C','È'=>'E','É'=>'E','Ê'=>'E','Ë'=>'E','Ì'=>'I','Í'=>'I','Î'=>'I','Ï'=>'I','Ñ'=>'N','Ò'=>'O','Ó'=>'O','Ô'=>'O','Õ'=>'O','Ö'=>'O','Œ'=>'OE','Ù'=>'U','Ú'=>'U','Û'=>'U','Ü'=>'U','Ý'=>'Y',
        'à'=>'a','á'=>'a','â'=>'a','ã'=>'a','ä'=>'a','å'=>'a','æ'=>'ae','ç'=>'c','è'=>'e','é'=>'e','ê'=>'e','ë'=>'e','ì'=>'i','í'=>'i','î'=>'i','ï'=>'i','ñ'=>'n','ò'=>'o','ó'=>'o','ô'=>'o','õ'=>'o','ö'=>'o','œ'=>'oe','ù'=>'u','ú'=>'u','û'=>'u','ü'=>'u','ý'=>'y','ÿ'=>'y','ß'=>'ss']);
    $clean = trim((string)preg_replace('/\s+/', ' ', (string)preg_replace('/[^A-Za-z0-9 ]+/', ' ', $name)));
    return $clean === '' ? 'Guest' : mb_substr($clean, 0, 60);
}

/* Card payin (I_CARD, settled in XAF in Cameroon): the guest pays on the NOKASH page returned as payment_url. */
function nk_card_payin(string $order, int $amount, string $name, string $email): array
{
    $gateway = gateway_config();
    if (!is_email($email)) { throw new Invalid('A valid e-mail address is required for card payments'); }
    $payload = ['i_space_key' => $gateway['i_space_key'], 'app_space_key' => $gateway['app_space_key'], 'country' => 'CM',
        'payment_method' => 'I_CARD', 'payment_type' => 'CM_I_CARD', 'order_id' => $order, 'amount' => (string)$amount,
        'user_data' => ['user_name' => nk_card_name($name), 'user_email' => $email]];
    if ($gateway['callback_url'] !== '') { $payload['callback_url'] = $gateway['callback_url']; }
    $response = nk_request('POST', NK_PAYIN, $payload);
    nk_expect($response, 'REQUEST_OK', 'Gateway rejected card payment request');
    $data = $response['data'] ?? null;
    if (!is_array($data) || empty($data['id'])) { throw new GatewayError('Gateway response missing transaction id', 'check_status_before_retry', true); }
    $url = trim(text($data['payment_url'] ?? null));
    $parts = parse_url($url);
    if (!is_array($parts) || ($parts['scheme'] ?? '') !== 'https' || empty($parts['host']) || isset($parts['user']) || strlen($url) > 2000) {
        throw new GatewayError('Gateway returned no secure payment page', 'check_status_before_retry', true);
    }
    return ['transaction_id' => (string)$data['id'], 'order_id' => text($data['order_id'] ?? $data['orderId'] ?? null) ?: $order,
        'amount_xaf' => nk_parse_amount($data['amount'] ?? $amount), 'payment_url' => $url];
}

function nk_payout(string $order, int $amount, string $phone, string $method, bool $autoTransfer): array
{
    $code = nk_auth_code(true);
    $payload = nk_transfer_payload($order, $amount, $phone, $method, '', '');
    if ($autoTransfer) { $payload['other_info'] = ['auto_transfer_allow' => true]; }
    $response = nk_request('POST', NK_PAYOUT, $payload, ['auth-code' => $code]);
    nk_expect($response, 'REQUEST_OK', 'Gateway rejected payout request');
    return nk_transfer_result($response, $order, $amount, $phone, 'Gateway payout response missing transaction id');
}

function nk_status(string $transaction): array
{
    if ($transaction === '' || strlen($transaction) > 80) { throw new Invalid('Invalid transaction_id'); }
    $response = nk_request('POST', NK_STATUS, null, [], ['i_space_key' => gateway_config()['i_space_key'], 'transaction_id' => $transaction]);
    nk_expect($response, 'REQUEST_OK', 'Unable to retrieve transaction status');
    if (!is_array($response['data'] ?? null)) { throw new GatewayError('Transaction status data missing'); }
    return $response['data'];
}

function nk_balance(): array
{
    $code = nk_auth_code(false);
    $response = nk_request('POST', NK_BALANCE, null, ['auth-code' => $code], ['i_space_key' => gateway_config()['i_space_key']]);
    nk_expect($response, 'GET_SUCCESS', 'Failed to read balance');
    return is_array($response['data'] ?? null) ? $response['data'] : [];
}

function nk_options(string $direction): array
{
    $response = nk_request('GET', $direction === 'payout' ? NK_OPTIONS_PAYOUT : NK_OPTIONS_PAYIN, null, [], ['country' => 'CM']);
    nk_expect($response, 'REQUEST_OK', 'Unable to fetch payment options');
    return is_array($response['data'] ?? null) ? $response['data'] : [];
}
