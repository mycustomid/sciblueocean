<?php
/* SCI Blue Ocean API: every /api/staff/ and /api/booking/ request enters here. */
declare(strict_types=1);

require __DIR__ . '/api_app/lib.php';
require __DIR__ . '/api_app/bookings.php';
require __DIR__ . '/api_app/google_reviews.php';
require __DIR__ . '/api_app/nokash.php';
require __DIR__ . '/api_app/payments.php';
require __DIR__ . '/api_app/staff.php';
require __DIR__ . '/api_app/routes.php';

ini_set('display_errors', '0');
ignore_user_abort(true); // a payment already submitted must still be recorded
header('Cache-Control: no-store, private');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header('Referrer-Policy: no-referrer');
header("Content-Security-Policy: default-src 'none'; frame-ancestors 'none'");
header_remove('X-Powered-By');

try {
    $path = (string)parse_url((string)($_SERVER['REQUEST_URI'] ?? ''), PHP_URL_PATH);
    daily_backup();
    route(rawurldecode($path));
} catch (ApiError $error) {
    fail($error->getMessage(), $error->status);
} catch (GatewayError $error) {
    reply(['error' => 'Payment provider error', 'retry_action' => $error->retry], $error->retry === 'retry_later_new_order' ? 503 : 502);
} catch (Throwable $error) {
    error_log('sbo-api: ' . get_class($error) . ': ' . $error->getMessage() . ' at ' . basename($error->getFile()) . ':' . $error->getLine());
    fail('Internal Server Error', 500);
}
