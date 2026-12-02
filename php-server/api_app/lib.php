<?php
/* SCI Blue Ocean operations: configuration, database, input, sessions. */
declare(strict_types=1);

const COOKIE = 'bo_staff_session';
const IDLE = 20 * 60;
const ABSOLUTE = 8 * 60 * 60;
const ARGON = ['memory_cost' => 65536, 'time_cost' => 3, 'threads' => 1];
const ROLES = ['reception', 'manager', 'housekeeping', 'finance', 'maintenance', 'owner'];
const ALL_VIEWS = ['arrivals', 'bookings', 'calendar', 'dashboard', 'folios', 'guests', 'housekeeping', 'maintenance', 'payments', 'people', 'portfolio', 'reports', 'settings'];
const ACTION_ROLES = [
    'booking:create' => ['reception', 'manager'], 'booking:confirm' => ['reception', 'manager'],
    'booking:cancel' => ['reception', 'manager'], 'booking:checkin' => ['reception', 'manager'],
    'booking:checkout' => ['reception', 'manager'], 'task:create' => ['housekeeping', 'manager'],
    'task:update' => ['housekeeping', 'manager'], 'maintenance:create' => ['maintenance', 'manager', 'reception'],
    'maintenance:update' => ['maintenance', 'manager'], 'folio:charge' => ['finance', 'manager'],
    'pricing:write' => ['manager'], 'inventory:block' => ['manager'],
];

class ApiError extends RuntimeException { public int $status = 500; }
class Invalid extends ApiError { public int $status = 400; }
class Forbidden extends ApiError { public int $status = 403; }
class NotFound extends ApiError { public int $status = 404; }
class Conflict extends ApiError { public int $status = 409; }

function views_for(string $role): array
{
    return match ($role) {
        'reception' => ['arrivals', 'bookings', 'calendar', 'dashboard', 'guests', 'housekeeping', 'maintenance'],
        'manager', 'owner' => ALL_VIEWS,
        'housekeeping' => ['dashboard', 'housekeeping'],
        'finance' => ['bookings', 'dashboard', 'folios', 'payments', 'reports'],
        'maintenance' => ['dashboard', 'maintenance'],
        default => [],
    };
}

/* Settings live outside the web root. Tests inject them through $GLOBALS. */
function config(string $name, string $default = ''): string
{
    static $file = null;
    if (isset($GLOBALS['sbo_config'])) {
        return (string)($GLOBALS['sbo_config'][$name] ?? $default);
    }
    if ($file === null) {
        $path = dirname(__DIR__, 2) . '/sbo-private/config.php';
        if (!is_file($path)) {
            throw new RuntimeException('Service configuration is missing');
        }
        $file = require $path;
    }
    return (string)($file[$name] ?? $default);
}

function db(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $path = config('OPERATIONS_DB_PATH', dirname(__DIR__, 2) . '/sbo-private/operations.sqlite3');
        if (!is_file($path)) {
            throw new RuntimeException('Operations database is missing');
        }
        $pdo = new PDO('sqlite:' . $path, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_TIMEOUT => 10,
        ]);
        $pdo->exec('PRAGMA foreign_keys=ON');
    }
    return $pdo;
}

/* One writer at a time; anything thrown rolls the whole step back. */
function tx(callable $work): mixed
{
    db()->exec('BEGIN IMMEDIATE');
    try {
        $result = $work();
        db()->exec('COMMIT');
        return $result;
    } catch (Throwable $error) {
        db()->exec('ROLLBACK');
        throw $error;
    }
}

function run(string $sql, array $args = []): PDOStatement
{
    $statement = db()->prepare($sql);
    foreach (array_values($args) as $index => $value) {
        $type = is_int($value) ? PDO::PARAM_INT : ($value === null ? PDO::PARAM_NULL : PDO::PARAM_STR);
        $statement->bindValue($index + 1, is_bool($value) ? (int)$value : $value, is_bool($value) ? PDO::PARAM_INT : $type);
    }
    $statement->execute();
    return $statement;
}
function rows(string $sql, array $args = []): array { return run($sql, $args)->fetchAll(); }
function one(string $sql, array $args = []): ?array { $row = run($sql, $args)->fetch(); return $row === false ? null : $row; }
function scalar(string $sql, array $args = []): mixed { $row = run($sql, $args)->fetch(PDO::FETCH_NUM); return $row === false ? null : $row[0]; }
function insert_id(): int { return (int)db()->lastInsertId(); }

function utcnow(): string { return gmdate('Y-m-d\TH:i:s') . '+00:00'; }
function today(): string { return (new DateTimeImmutable('now', new DateTimeZone('Africa/Douala')))->format('Y-m-d'); }
function utc_today(): string { return gmdate('Y-m-d'); }

function text(mixed $value): string
{
    if (is_string($value)) { return $value; }
    if (is_int($value) || is_float($value)) { return $value ? (string)$value : ''; }
    return $value === true ? 'True' : '';
}
function trimmed(string $value): string { return (string)preg_replace('/^[\s\p{Z}]+|[\s\p{Z}]+$/u', '', $value); }
function clean(mixed $value, int $max = 120): string { return mb_substr(trimmed(text($value)), 0, $max); }
function length(string $value): int { return mb_strlen($value); }
function matches(string $pattern, string $value): bool { return preg_match('/\A(?:' . $pattern . ')\z/u', $value) === 1; }
function is_email(string $value): bool { return matches('[^\s@]+@[^\s@]+\.[^\s@]+', $value); }

/* Accepts 2, "2" and 2.0 the way the previous service did; rejects everything else. */
function whole(mixed $value, string $message = 'A whole number is required'): int
{
    if (is_int($value)) { return $value; }
    if (is_float($value) && is_finite($value)) { return (int)$value; }
    if (is_string($value) && preg_match('/\A\s*[+-]?\d{1,15}\s*\z/', $value)) { return (int)trim($value); }
    throw new Invalid($message);
}

function iso_date(mixed $value, string $message = 'Dates must be YYYY-MM-DD'): string
{
    if (is_string($value) && preg_match('/\A(\d{4})-(\d\d)-(\d\d)\z/', $value, $m) && checkdate((int)$m[2], (int)$m[3], (int)$m[1])) {
        return $value;
    }
    throw new Invalid($message);
}
function days_between(string $a, string $b): int
{
    return (int)round((strtotime($b . ' UTC') - strtotime($a . ' UTC')) / 86400);
}
function add_days(string $day, int $count): string { return gmdate('Y-m-d', strtotime($day . ' UTC') + $count * 86400); }

function audit(string $actor, string $action, string $entity, string $reference, ?string $now = null): void
{
    run('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)', [$actor, $action, $entity, $reference, $now ?? utcnow()]);
}
function security_audit(string $username, string $action): void
{
    run('INSERT INTO staff_security_audit(username,action,created_at) VALUES(?,?,?)', [$username, $action, utcnow()]);
}

/* One consistent copy per day beside the database; the last 14 are kept. */
function daily_backup(): void
{
    try {
        $folder = dirname(config('OPERATIONS_DB_PATH', dirname(__DIR__, 2) . '/sbo-private/operations.sqlite3')) . '/backups';
        $target = $folder . '/operations-' . gmdate('Ymd') . '.sqlite3';
        if (is_file($target)) { return; }
        if (!is_dir($folder) && !mkdir($folder, 0700) && !is_dir($folder)) { return; }
        db()->exec('VACUUM INTO ' . db()->quote($target));
        @chmod($target, 0600);
        $copies = glob($folder . '/operations-*.sqlite3') ?: [];
        rsort($copies);
        foreach (array_slice($copies, 14) as $old) { @unlink($old); }
    } catch (Throwable $error) {
        error_log('sbo-api: backup failed: ' . $error->getMessage());
    }
}

/* ---------- request and response ---------- */
function method(): string { return $_SERVER['REQUEST_METHOD'] ?? 'GET'; }
function header_value(string $name): string { return (string)($_SERVER['HTTP_' . strtoupper(str_replace('-', '_', $name))] ?? ''); }
function client_ip(): string { return (string)($_SERVER['REMOTE_ADDR'] ?? 'unknown'); }

function body(): array
{
    static $parsed = null;
    if ($parsed === null) {
        $raw = (string)file_get_contents('php://input', false, null, 0, 12001);
        if (strlen($raw) > 12000) { $error = new Invalid('Request too large'); $error->status = 413; throw $error; }
        $value = str_starts_with(ltrim($raw), '{') ? json_decode($raw, true, 32) : null;
        if (!is_array($value)) { throw new Invalid('Expected a JSON object'); }
        $parsed = $value;
    }
    return $parsed;
}

function reply(mixed $data, int $status = 200): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($data, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}
function fail(string $message, int $status): never { reply(['error' => $message], $status); }

function digest(string $value): string { return hash('sha256', $value); }

/* ---------- rate limits ---------- */
function allow(array $buckets): bool
{
    return tx(function () use ($buckets) {
        $now = microtime(true);
        run('DELETE FROM access_limits WHERE reset<?', [$now]);
        foreach ($buckets as [$name, $maximum]) {
            $count = scalar('SELECT count FROM access_limits WHERE bucket=?', [digest($name)]);
            if ($count !== null && $count >= $maximum) { return false; }
        }
        foreach ($buckets as [$name, , $seconds]) {
            run('INSERT INTO access_limits(bucket,count,reset) VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=count+1', [digest($name), $now + $seconds]);
        }
        return true;
    });
}
function throttle(string $name, int $maximum, int $seconds): void
{
    if (!allow([[$name . ':' . client_ip(), $maximum, $seconds]])) { fail('Too many requests', 429); }
}

/* ---------- staff sessions ---------- */
function session(bool $full = true): ?array
{
    $raw = (string)($_COOKIE[COOKIE] ?? '');
    if (!preg_match('/\A[a-f0-9]{64}\z/', $raw)) { return null; }
    $now = microtime(true);
    $row = one('SELECT s.*,u.username,u.role,u.active,u.epoch AS user_epoch FROM staff_sessions s JOIN staff_users u ON u.id=s.user_id WHERE token_hash=?', [digest($raw)]);
    if (!$row) { return null; }
    if (!$row['active'] || $row['epoch'] !== $row['user_epoch'] || $row['expires'] <= $now || $row['touched'] + IDLE <= $now) {
        run('DELETE FROM staff_sessions WHERE token_hash=?', [digest($raw)]);
        return null;
    }
    if ($full && !$row['authenticated']) { return null; }
    run('UPDATE staff_sessions SET touched=? WHERE token_hash=?', [$now, digest($raw)]);
    return $row;
}
function csrf_ok(array $session): bool { return hash_equals((string)$session['csrf'], header_value('X-CSRF-Token')); }

function guard(?string $action = null): array
{
    $session = session();
    if (!$session) { fail('Authentication required', 401); }
    if ($action !== null && !in_array($session['role'], ACTION_ROLES[$action] ?? [], true)) { fail('Access denied', 403); }
    if (method() !== 'GET' && !csrf_ok($session)) { fail('CSRF token required', 403); }
    return $session;
}
function staff_only(array $roles): array
{
    $session = guard();
    if (!in_array($session['role'], $roles, true)) { fail('Access denied', 403); }
    return $session;
}

function send_cookie(string $value, int $expires): void
{
    $secure = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off');
    $age = max(0, $expires - time());
    header('Set-Cookie: ' . COOKIE . '=' . $value . '; Expires=' . gmdate('D, d M Y H:i:s', $expires) . ' GMT; Max-Age=' . $age . ($secure ? '; Secure' : '') . '; HttpOnly; Path=/; SameSite=Strict', false);
}
/* Call inside tx(); returns [raw token, csrf]. */
function new_session(array $user): array
{
    $raw = bin2hex(random_bytes(32));
    $csrf = bin2hex(random_bytes(24));
    $now = microtime(true);
    run('INSERT INTO staff_sessions VALUES(?,?,?,?,?,?,?,?)', [digest($raw), $user['id'], $user['epoch'], $csrf, 1, $now, $now, $now + ABSOLUTE]);
    return [$raw, $csrf];
}
