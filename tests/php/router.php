<?php
/* Test router for `php -S` only. Never deployed. */
$config = json_decode((string)base64_decode($_SERVER['HTTP_X_SBO_TEST_CONFIG'] ?? ''), true);
if (!is_array($config)) { http_response_code(500); exit('missing test config'); }
$GLOBALS['sbo_config'] = $config;
if (isset($_SERVER['HTTP_X_SBO_TEST_REMOTE'])) { $_SERVER['REMOTE_ADDR'] = $_SERVER['HTTP_X_SBO_TEST_REMOTE']; }
if (!str_starts_with($_SERVER['REQUEST_URI'], '/api/')) { http_response_code(404); exit; }
require dirname(__DIR__, 2) . '/php-server/api.php';
