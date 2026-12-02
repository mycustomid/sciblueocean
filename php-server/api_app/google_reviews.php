<?php
/* Public Google reviews: one cached Places API (New) call per residence, never one call per visitor.
   Keys live only in sbo-private/config.php (GOOGLE_PLACES_API_KEY, GOOGLE_PLACE_ID_MIAGUE / _EBENE / _AMARA). */
declare(strict_types=1);

const GOOGLE_PLACES_BASE = 'https://places.googleapis.com/v1';
const GOOGLE_REVIEW_FIELDS = 'rating,userRatingCount,reviews,googleMapsUri';
const GOOGLE_REVIEWS_ATTRIBUTION = 'Reviews from Google';
const GOOGLE_PROPERTIES = ['miague' => 'MIAGUE', 'ebene' => 'EBENE', 'amara' => 'AMARA'];

/* GET /api/booking/public/google-reviews?property=miague */
function google_reviews_route(): never
{
    allow_methods('GET');
    throttle('google-reviews', 30, 300);
    $wanted = isset($_GET['property']) && is_string($_GET['property']) ? strtolower($_GET['property']) : 'miague';
    if (!isset(GOOGLE_PROPERTIES[$wanted])) { fail('Unknown property', 400); }
    $payload = google_reviews(GOOGLE_PROPERTIES[$wanted]);
    // Same answer for everyone for a while; the cache file is the source of truth, this only spares PHP.
    header('Cache-Control: public, max-age=300');
    reply($payload);
}

function google_reviews(string $code): array
{
    $key = config('GOOGLE_PLACES_API_KEY');
    $placeId = config('GOOGLE_PLACE_ID_' . $code);
    if ($key === '' || $placeId === '' || !preg_match('/\A[A-Za-z0-9_-]{10,255}\z/', $placeId)) { return ['configured' => false]; }

    $ttl = max(0, (int)config('GOOGLE_REVIEWS_TTL', '86400'));
    $retry = max(0, (int)config('GOOGLE_REVIEWS_RETRY', '300'));
    $dir = rtrim(config('GOOGLE_REVIEWS_CACHE_DIR', dirname(__DIR__, 2) . '/sbo-private/cache'), '/\\');
    if (!is_dir($dir) && !@mkdir($dir, 0700, true) && !is_dir($dir)) {
        error_log('sbo-reviews: cache directory is not writable');
        fail('Reviews unavailable', 503); // without a cache every visitor would reach Google
    }
    $file = $dir . '/google-reviews-' . strtolower($code) . '.json';
    $place = digest($placeId);

    $fresh = static fn(?array $c): bool => $c !== null && is_array($c['payload'] ?? null) && time() - (int)($c['fetched_at'] ?? 0) < $ttl;
    $cache = google_cache_read($file, $place);
    if ($fresh($cache)) { return $cache['payload']; }

    // One refresh at a time; the others wait and then find the new file.
    $lock = fopen($file . '.lock', 'c');
    if ($lock === false) { error_log('sbo-reviews: cannot lock cache'); fail('Reviews unavailable', 503); }
    flock($lock, LOCK_EX);
    try {
        $cache = google_cache_read($file, $place);
        if ($fresh($cache)) { return $cache['payload']; }
        $previous = is_array($cache['payload'] ?? null) ? $cache['payload'] : null;
        if ($cache !== null && time() - (int)($cache['error_at'] ?? 0) < $retry) {
            // Google failed a moment ago: do not ask again yet.
            if ($previous !== null) { return $previous; }
            fail('Reviews unavailable', 503);
        }
        try {
            $payload = google_reviews_payload(google_place_details($key, $placeId));
            google_cache_write($file, ['place' => $place, 'fetched_at' => time(), 'payload' => $payload]);
            return $payload;
        } catch (RuntimeException $error) {
            error_log('sbo-reviews: ' . $error->getMessage());
            google_cache_write($file, ['place' => $place, 'fetched_at' => (int)($cache['fetched_at'] ?? 0), 'error_at' => time(), 'payload' => $previous]);
            if ($previous !== null) { return $previous; } // stale beats nothing
            fail('Reviews unavailable', 503);
        }
    } finally {
        flock($lock, LOCK_UN);
        fclose($lock);
    }
}

function google_cache_read(string $file, string $place): ?array
{
    $raw = is_file($file) ? @file_get_contents($file) : false;
    $data = is_string($raw) ? json_decode($raw, true) : null;
    return is_array($data) && ($data['place'] ?? null) === $place ? $data : null;
}

function google_cache_write(string $file, array $data): void
{
    $tmp = $file . '.' . bin2hex(random_bytes(4)) . '.tmp';
    if (@file_put_contents($tmp, json_encode($data, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE)) === false || !@rename($tmp, $file)) {
        @unlink($tmp);
        error_log('sbo-reviews: cache write failed');
    }
}

/* GET https://places.googleapis.com/v1/places/{PLACE_ID}; the key travels in a header, never in a URL or a log. */
function google_place_details(string $key, string $placeId): array
{
    $override = config('GOOGLE_PLACES_BASE_URL');
    $curl = curl_init(rtrim($override !== '' ? $override : GOOGLE_PLACES_BASE, '/') . '/places/' . rawurlencode($placeId));
    curl_setopt_array($curl, [CURLOPT_RETURNTRANSFER => true, CURLOPT_FOLLOWLOCATION => false, CURLOPT_TIMEOUT => 8, CURLOPT_CONNECTTIMEOUT => 5,
        CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_PROTOCOLS => $override === '' ? CURLPROTO_HTTPS : CURLPROTO_HTTP | CURLPROTO_HTTPS,
        CURLOPT_HTTPHEADER => ['Accept: application/json', 'X-Goog-Api-Key: ' . $key, 'X-Goog-FieldMask: ' . GOOGLE_REVIEW_FIELDS, 'User-Agent: SCI-Blue-Ocean-Site/2.0']]);
    $body = curl_exec($curl);
    $http = (int)curl_getinfo($curl, CURLINFO_HTTP_CODE);
    curl_close($curl);
    if (!is_string($body) || $http !== 200) { throw new RuntimeException('Google Places answered HTTP ' . $http); }
    $data = json_decode($body, true, 32);
    if (!is_array($data)) { throw new RuntimeException('Google Places returned an unreadable body'); }
    return $data;
}

function google_https_url(mixed $value): string
{
    $url = is_string($value) ? trim($value) : '';
    return $url !== '' && strlen($url) <= 600 && filter_var($url, FILTER_VALIDATE_URL) !== false && str_starts_with(strtolower($url), 'https://') ? $url : '';
}

/* Only what the page shows. Google sends at most 5 reviews, sorted by relevance. */
function google_reviews_payload(array $place): array
{
    $rating = is_numeric($place['rating'] ?? null) ? round((float)$place['rating'], 1) : null;
    if ($rating !== null && ($rating < 1.0 || $rating > 5.0)) { $rating = null; }
    $reviews = [];
    foreach (array_slice(is_array($place['reviews'] ?? null) ? $place['reviews'] : [], 0, 5) as $item) {
        if (!is_array($item)) { continue; }
        $original = is_array($item['originalText'] ?? null) ? $item['originalText'] : [];
        $translated = is_array($item['text'] ?? null) ? $item['text'] : [];
        $words = isset($original['text']) && trimmed(text($original['text'])) !== '' ? $original : $translated; // keep the guest's own language
        $body = mb_substr(trimmed(text($words['text'] ?? null)), 0, 2000);
        $stars = is_numeric($item['rating'] ?? null) ? (int)round((float)$item['rating']) : 0;
        if ($body === '' || $stars < 1 || $stars > 5) { continue; }
        $author = is_array($item['authorAttribution'] ?? null) ? $item['authorAttribution'] : [];
        $reviews[] = ['author' => clean($author['displayName'] ?? null, 80), 'author_url' => google_https_url($author['uri'] ?? null), 'rating' => $stars,
            'text' => $body, 'relative_time' => clean($item['relativePublishTimeDescription'] ?? null, 60), 'language' => clean($words['languageCode'] ?? null, 12)];
    }
    return ['configured' => true, 'rating' => $rating, 'count' => max(0, (int)($place['userRatingCount'] ?? 0)),
        'maps_url' => google_https_url($place['googleMapsUri'] ?? null), 'reviews' => $reviews, 'attribution' => GOOGLE_REVIEWS_ATTRIBUTION];
}
