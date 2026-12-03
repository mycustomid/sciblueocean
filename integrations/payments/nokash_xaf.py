"""NOKASH Cameroon Mobile Money (XAF) payment adapter — v6 (11-2026).

Verified against official NOKASH API Integration Guide v6 (11-2026) and companion
Postman collection (`NOKASH_API_Integration_v6.postman_collection.json`):
- Integration mode uses Production keys directly with `X-NK-Integration` header
  (max 1,000 XAF/tx, 5,000 XAF/day WAT cap, real wallets, real signed callbacks).
- Payin v4.07 (`POST /lapas-on-trans/trans/api-payin-request/407`) with `hmac-signature: t=...,s=...`
  and integer `amount` serialized as string.
- Payout v4.07 (`POST /lapas-on-trans/trans/auth` -> `POST /lapas-on-trans/trans/api-payout-request/407`).
- Check Status 611 (`POST /lapas-on-trans/trans/611/status-request?i_space_key=...&transaction_id=...`;
  `/310/` is closed in integration mode; poll at most once every 30s per transaction).
- Balance v3.01 (`POST /lapas-on-trans/trans/auth` -> `POST /lapas-on-trans/trans/301/get-balance`).
- Signed Callback verification (`id:amount:orderId:status:phone` with `"null"` for missing fields).

Security invariants:
- Never expose `NOKASH_I_SPACE_KEY`, `NOKASH_APP_SPACE_KEY`, or `NOKASH_INTEGRATION_HEADER`
  to Astro/browser bundles.
- Never trust `callback_url` payload status alone without verifying signature AND confirming
  server-to-server via Check Status 611 (`REQUEST_OK` + `SUCCESS` + `orderId` + `amount`).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import http.client
import json
import os
import re
import ssl
import time
import unicodedata
from typing import Any, Callable
from urllib.parse import urlencode, urlparse

BASE_URL = "https://api.nokash.app"
PAYIN_PATH = "/lapas-on-trans/trans/api-payin-request/407"
PAYOUT_PATH = "/lapas-on-trans/trans/api-payout-request/407"
STATUS_PATH = "/lapas-on-trans/trans/611/status-request"
OPTIONS_PAYIN_PATH = "/lapas-on-trans/transaction-options/payin"
OPTIONS_PATH = OPTIONS_PAYIN_PATH
OPTIONS_PAYOUT_PATH = "/lapas-on-trans/trans/api-payout-request/options/payout"
AUTH_PATH = "/lapas-on-trans/trans/auth"
BALANCE_PATH = "/lapas-on-trans/trans/301/get-balance"

PAYMENT_TYPE_CM = "CM_MOBILEMONEY"
PAYMENT_TYPE_CARD = "CM_I_CARD"
METHOD_CARD = "I_CARD"
COUNTRY_CM = "CM"
METHODS_CM = frozenset({"MTN_MOMO", "ORANGE_MONEY"})
SUCCESS_STATUSES = frozenset({"SUCCESS"})
FINAL_FAILURE_STATUSES = frozenset({"FAILED", "CANCELED", "TIMEOUT"})
FINAL_STATUSES = SUCCESS_STATUSES | FINAL_FAILURE_STATUSES
INTEGRATION_MAX_AMOUNT_XAF = 1000
STATUS_POLL_MIN_INTERVAL_SECONDS = 30

# Cameroon operator regexes verified directly from Nokash live widget script (wg.min.js)
_MTN_CM_RE = re.compile(r"^(?:237)?(6)(5[0-4][0-9]{6}|7[0-9]{7}|8[0-4][0-9]{6})$")
_ORANGE_CM_RE = re.compile(r"^(?:237)?(6)(40[0-9]{6}|5[5-9][0-9]{6}|8[5-9][0-9]{6}|9[0-9]{7})$")
_ORDER_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{4,80}$")


def classify_nokash_error(nokash_status: str, message: str, http_status: int | None = None) -> tuple[str, bool]:
    """Classify Nokash status suffix into `(retry_action, money_may_have_moved)` per Guide v6 Section 10."""
    status_u = str(nokash_status or "").strip().upper()
    msg_l = str(message or "").strip().lower()
    if status_u.endswith("_BAD_INFOS"):
        return ("fix_request", False)
    if status_u.endswith("_ERROR") and ("not available" in msg_l or "unavailable" in msg_l):
        return ("retry_later_new_order", False)
    if status_u.endswith("_ERROR") or status_u.endswith("_UNKNOW"):
        return ("check_status_before_retry", True)
    if http_status in (400, 401, 403, 404):
        return ("fix_request", False)
    return ("check_status_before_retry", True)


class NokashGatewayError(RuntimeError):
    """Raised when Nokash API rejects a request, fails verification, or returns an unexpected response."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        nokash_status: str = "",
        retry_action: str = "check_status_before_retry",
        money_may_have_moved: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.nokash_status = str(nokash_status or "")
        self.retry_action = retry_action
        self.money_may_have_moved = money_may_have_moved


@dataclass(frozen=True)
class NokashCharge:
    """Server-validated Cameroon Mobile Money payin or payout request."""

    order_id: str
    amount_xaf: int
    phone: str
    payment_method: str = ""
    callback_url: str = ""
    payer_name: str = ""
    payer_email: str = ""


def _parse_whole_xaf(raw: Any) -> int:
    """Parse integer or whole-number string amount into int XAF; reject fractional or boolean values."""
    if isinstance(raw, bool):
        raise ValueError("Invalid XAF amount")
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str):
        text = raw.strip()
        if re.fullmatch(r"\d+", text):
            return int(text)
    try:
        dec = Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError("Invalid XAF amount") from exc
    if dec != int(dec):
        raise ValueError("Fractional XAF amounts are not permitted")
    return int(dec)


def normalize_cm_phone(phone: str) -> str:
    """Normalize Cameroon MSISDN to 12 digits without '+' (`2376XXXXXXXX`)."""
    digits = re.sub(r"\D+", "", str(phone or ""))
    if digits.startswith("00237"):
        digits = digits[2:]
    elif len(digits) == 9 and digits.startswith("6"):
        digits = "237" + digits
    if not (digits.startswith("2376") and len(digits) == 12):
        raise ValueError("Phone must be a valid Cameroon mobile number (2376XXXXXXXX)")
    return digits


def detect_cm_method(phone: str) -> str:
    """Infer MTN_MOMO or ORANGE_MONEY from Cameroon phone prefix using Nokash rules."""
    normalized = normalize_cm_phone(phone)
    if _MTN_CM_RE.match(normalized):
        return "MTN_MOMO"
    if _ORANGE_CM_RE.match(normalized):
        return "ORANGE_MONEY"
    raise ValueError("Unable to detect Cameroon Mobile Money operator; specify MTN_MOMO or ORANGE_MONEY")


def compute_hmac_signature(
    i_space_key: str,
    order_id: str,
    amount_xaf: int,
    user_phone: str,
    app_space_key: str,
) -> str:
    """Compute lowercase hex HMAC-SHA256 signature for Nokash Payin v4.07."""
    payload = f"{order_id}:{str(int(amount_xaf))}:{user_phone}:{app_space_key}"
    return hmac.new(i_space_key.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def build_hmac_header(
    i_space_key: str,
    order_id: str,
    amount_xaf: int,
    user_phone: str,
    app_space_key: str,
    timestamp: int | None = None,
) -> str:
    """Build v6 `hmac-signature` request header (`t=<unix_seconds>,s=<hex_signature>`)."""
    ts = int(time.time() if timestamp is None else timestamp)
    sig = compute_hmac_signature(i_space_key, order_id, amount_xaf, user_phone, app_space_key)
    return f"t={ts},s={sig}"


def parse_hmac_header(header: str) -> dict[str, str]:
    """Parse `t=...,s=...` header safely into key/value dictionary."""
    parts: dict[str, str] = {}
    for item in str(header or "").split(","):
        if "=" in item:
            key, value = item.split("=", 1)
            k = key.strip()
            if k:
                parts[k] = value.strip()
    return parts


def header_signature(header: str) -> str:
    """Return the hex digest of a `t=...,s=...` header or of a bare 64-character hex digest, else an empty string."""
    text = str(header or "").strip()
    if re.fullmatch(r"[0-9a-fA-F]{64}", text):
        return text.lower()
    sig = parse_hmac_header(text).get("s", "").strip().lower()
    return sig if re.fullmatch(r"[0-9a-f]{64}", sig) else ""


def verify_callback_signature(body: dict[str, Any], header: str, i_space_key: str) -> bool:
    """Verify an incoming callback `hmac-signature` using constant-time HMAC-SHA256.

    Mobile Money signs `id:amount:orderId:status:phone`; card payments sign `id:amount:orderId:status:user_name`.
    """
    if not header or not i_space_key or not isinstance(body, dict):
        return False
    sig = header_signature(header)
    if not sig:
        return False
    amount = body.get("amount")
    spellings = [None if amount is None else str(amount)]
    try:
        if amount is not None and not isinstance(amount, bool) and float(amount) == int(float(amount)):
            spellings.append(str(int(float(amount))))
    except (TypeError, ValueError, OverflowError):
        pass
    for last in ("phone", "user_name"):
        for spelling in dict.fromkeys(spellings):
            parts = ["null" if body.get(field) is None else str(body.get(field)) for field in ("id", "amount", "orderId", "status", last)]
            parts[1] = "null" if spelling is None else spelling
            expected = hmac.new(i_space_key.encode("utf-8"), ":".join(parts).encode("utf-8"), hashlib.sha256).hexdigest()
            if hmac.compare_digest(expected, sig):
                return True
    return False


def card_payer_name(name: str) -> str:
    """The card payer name accepts letters, digits and spaces only."""
    folded = unicodedata.normalize("NFKD", str(name or "")).replace("ß", "ss").replace("æ", "ae").replace("Æ", "AE").replace("œ", "oe").replace("Œ", "OE")
    ascii_only = "".join(ch for ch in folded if not unicodedata.combining(ch))
    cleaned = " ".join(re.sub(r"[^A-Za-z0-9 ]+", " ", ascii_only).split())
    return cleaned[:60] or "Guest"


def validate_card_charge(charge: "NokashCharge") -> None:
    """Amount, order id and callback checks for a card payin (no phone number is involved)."""
    if not isinstance(charge.amount_xaf, int) or isinstance(charge.amount_xaf, bool):
        raise ValueError("amount_xaf must be a positive integer")
    if not 200 <= charge.amount_xaf <= 10_000_000:
        raise ValueError("amount_xaf must be between 200 and 10,000,000 XAF")
    if not _ORDER_ID_RE.match(str(charge.order_id or "")):
        raise ValueError("order_id must be 4-80 URL-safe characters")
    if charge.callback_url and not charge.callback_url.startswith("https://"):
        raise ValueError("callback_url must use HTTPS")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", str(charge.payer_email or "")):
        raise ValueError("A valid e-mail address is required for card payments")


def validate_charge(charge: NokashCharge) -> tuple[str, str]:
    """Validate payin/payout parameters and return `(normalized_phone, resolved_payment_method)`."""
    if not isinstance(charge.amount_xaf, int) or isinstance(charge.amount_xaf, bool):
        raise ValueError("amount_xaf must be a positive integer")
    if not 200 <= charge.amount_xaf <= 10_000_000:
        raise ValueError("amount_xaf must be between 200 and 10,000,000 XAF")
    if not _ORDER_ID_RE.match(str(charge.order_id or "")):
        raise ValueError("order_id must be 4-80 URL-safe characters")

    phone = normalize_cm_phone(charge.phone)
    method = str(charge.payment_method or "").strip().upper()
    if not method:
        method = detect_cm_method(phone)
    elif method not in METHODS_CM:
        raise ValueError("Only MTN_MOMO and ORANGE_MONEY are supported for Cameroon")

    if charge.callback_url and not charge.callback_url.startswith("https://"):
        raise ValueError("callback_url must use HTTPS")
    return phone, method


class NokashXAF:
    """NOKASH v6 (11-2026) Payin v4.07, Payout v4.07, Check Status 611, and Balance v3.01 client."""

    def __init__(
        self,
        i_space_key: str | None = None,
        app_space_key: str | None = None,
        integration_header: str | None = None,
        transport: Callable[..., dict[str, Any]] | None = None,
        base_url: str = BASE_URL,
    ) -> None:
        self.i_space_key = (i_space_key if i_space_key is not None else os.getenv("NOKASH_I_SPACE_KEY", "")).strip()
        self.app_space_key = (
            app_space_key if app_space_key is not None else os.getenv("NOKASH_APP_SPACE_KEY", "")
        ).strip()
        self.integration_header = (
            integration_header if integration_header is not None else os.getenv("NOKASH_INTEGRATION_HEADER", "")
        ).strip()
        self.base_url = base_url.rstrip("/")
        parsed_base = urlparse(self.base_url)
        if parsed_base.scheme != "https" or not parsed_base.netloc:
            raise NokashGatewayError("NOKASH base_url must use https://", retry_action="fix_request")
        self._transport = transport or self._http_transport
        if not self.i_space_key or not self.app_space_key:
            raise NokashGatewayError("NOKASH_I_SPACE_KEY and NOKASH_APP_SPACE_KEY must be configured", retry_action="fix_request")

    @property
    def is_integration_mode(self) -> bool:
        """Return True when operating in NOKASH integration mode via `X-NK-Integration`."""
        return bool(self.integration_header)

    def _base_headers(self, extra: dict[str, str] | None = None) -> dict[str, str] | None:
        headers: dict[str, str] = {}
        if self.integration_header:
            headers["X-NK-Integration"] = self.integration_header
        if extra:
            headers.update(extra)
        return headers or None

    def _raise_for_gateway_response(self, resp: Any, default_message: str) -> None:
        if not isinstance(resp, dict):
            raise NokashGatewayError("Invalid gateway response", retry_action="check_status_before_retry", money_may_have_moved=True)
        nokash_status = str(resp.get("status") or "")
        msg = str(resp.get("message") or default_message)
        retry_action, money_moved = classify_nokash_error(nokash_status, msg)
        raise NokashGatewayError(
            msg,
            nokash_status=nokash_status,
            retry_action=retry_action,
            money_may_have_moved=money_moved,
        )

    def _http_transport(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        parsed = urlparse(self.base_url)
        base_prefix = parsed.path.rstrip("/")
        req_path = f"{base_prefix}{path}"
        if query:
            req_path = f"{req_path}?{urlencode(query)}"
        req_headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "SCI-Blue-Ocean-PMS/2.0",
        }
        if self.integration_header:
            req_headers["X-NK-Integration"] = self.integration_header
        if headers:
            req_headers.update(headers)
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        conn: http.client.HTTPSConnection | None = None
        try:
            conn = http.client.HTTPSConnection(
                parsed.hostname,
                port=parsed.port or 443,
                timeout=20,
                context=ssl.create_default_context(),
            )
            conn.request(method, req_path, body=body, headers=req_headers)
            resp = conn.getresponse()
            raw_bytes = resp.read(128_000)
            raw_text = raw_bytes.decode("utf-8", errors="replace").strip()
            if resp.status not in (200, 201):
                parsed_err: dict[str, Any] | None = None
                if raw_text.startswith("{"):
                    try:
                        maybe = json.loads(raw_text)
                        if isinstance(maybe, dict):
                            parsed_err = maybe
                    except ValueError:
                        parsed_err = None
                nokash_status = str(parsed_err.get("status") or "") if parsed_err else ""
                msg = (
                    str(parsed_err.get("message") or raw_text or f"Gateway HTTP {resp.status}")
                    if parsed_err
                    else (raw_text or f"Gateway HTTP {resp.status}")
                )
                retry_action, money_moved = classify_nokash_error(nokash_status, msg, http_status=resp.status)
                raise NokashGatewayError(
                    msg,
                    status_code=resp.status,
                    nokash_status=nokash_status,
                    retry_action=retry_action,
                    money_may_have_moved=money_moved,
                )
            return json.loads(raw_text)
        except NokashGatewayError:
            raise
        except (TimeoutError, OSError, http.client.HTTPException, ValueError) as exc:
            raise NokashGatewayError(
                "NOKASH gateway unavailable or timed out",
                retry_action="check_status_before_retry",
                money_may_have_moved=True,
            ) from exc
        finally:
            if conn is not None:
                conn.close()

    def get_payin_options(self, country: str = COUNTRY_CM) -> dict[str, Any]:
        """Query supported payin options for a country (`GET /lapas-on-trans/transaction-options/payin`)."""
        resp = self._transport("GET", OPTIONS_PAYIN_PATH, headers=self._base_headers(), query={"country": country.upper()})
        if not isinstance(resp, dict) or resp.get("status") != "REQUEST_OK":
            self._raise_for_gateway_response(resp, "Unable to fetch payin payment options")
        data = resp.get("data")
        return data if isinstance(data, dict) else {}

    def get_payout_options(self, country: str = COUNTRY_CM) -> dict[str, Any]:
        """Query supported payout options for a country (`GET /lapas-on-trans/trans/api-payout-request/options/payout`)."""
        resp = self._transport("GET", OPTIONS_PAYOUT_PATH, headers=self._base_headers(), query={"country": country.upper()})
        if not isinstance(resp, dict) or resp.get("status") != "REQUEST_OK":
            self._raise_for_gateway_response(resp, "Unable to fetch payout payment options")
        data = resp.get("data")
        return data if isinstance(data, dict) else {}

    def get_auth_code(self, include_app_key: bool = False) -> str:
        """Request a single-use 2-minute `auth-code` from `POST /lapas-on-trans/trans/auth`."""
        query: dict[str, str] = {"i_space_key": self.i_space_key}
        if include_app_key:
            query["app_space_key"] = self.app_space_key
        auth_resp = self._transport("POST", AUTH_PATH, headers=self._base_headers(), query=query)
        if not isinstance(auth_resp, dict) or auth_resp.get("status") != "LOGIN_SUCCESS":
            self._raise_for_gateway_response(auth_resp, "Authorization failed")
        auth_code = str(auth_resp.get("data") or "").strip()
        if not auth_code:
            raise NokashGatewayError("Authorization returned empty auth-code", retry_action="fix_request")
        return auth_code

    def _build_transfer_payload(self, charge: NokashCharge, phone: str, method: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "i_space_key": self.i_space_key,
            "app_space_key": self.app_space_key,
            "payment_type": PAYMENT_TYPE_CM,
            "country": COUNTRY_CM,
            "payment_method": method,
            "order_id": charge.order_id,
            "amount": str(charge.amount_xaf),
            "user_data": {
                "user_phone": phone,
            },
        }
        if charge.payer_name:
            payload["user_data"]["user_name"] = charge.payer_name
        if charge.payer_email:
            payload["user_data"]["user_email"] = charge.payer_email
        if charge.callback_url:
            payload["callback_url"] = charge.callback_url
        return payload

    def initiate_payin(self, charge: NokashCharge, timestamp: int | None = None) -> dict[str, Any]:
        """Initiate a Cameroon Mobile Money payin (`POST /lapas-on-trans/trans/api-payin-request/407`)."""
        phone, method = validate_charge(charge)
        payload = self._build_transfer_payload(charge, phone, method)
        sig_header = build_hmac_header(
            self.i_space_key,
            charge.order_id,
            charge.amount_xaf,
            phone,
            self.app_space_key,
            timestamp=timestamp,
        )
        resp = self._transport(
            "POST",
            PAYIN_PATH,
            payload=payload,
            headers=self._base_headers({"hmac-signature": sig_header}),
        )
        if not isinstance(resp, dict) or resp.get("status") != "REQUEST_OK":
            self._raise_for_gateway_response(resp, "Gateway rejected payin request")

        data = resp.get("data") or {}
        if not isinstance(data, dict) or not data.get("id"):
            raise NokashGatewayError("Gateway response missing transaction id", retry_action="check_status_before_retry", money_may_have_moved=True)

        return {
            "provider": "nokash",
            "direction": "payin",
            "currency": "XAF",
            "country": COUNTRY_CM,
            "payment_method": method,
            "transaction_id": str(data["id"]),
            "order_id": str(data.get("orderId") or charge.order_id),
            "amount_xaf": _parse_whole_xaf(data.get("amount") if data.get("amount") is not None else charge.amount_xaf),
            "phone": str(data.get("phone") or phone),
            "state": str(data.get("status") or "PENDING").upper(),
            "gateway_response": data,
        }

    def initiate_card_payin(self, charge: NokashCharge) -> dict[str, Any]:
        """Initiate a card payin (I_CARD / CM_I_CARD); the payer completes it on the returned `payment_url`."""
        validate_card_charge(charge)
        payload: dict[str, Any] = {
            "i_space_key": self.i_space_key,
            "app_space_key": self.app_space_key,
            "country": COUNTRY_CM,
            "payment_method": METHOD_CARD,
            "payment_type": PAYMENT_TYPE_CARD,
            "order_id": charge.order_id,
            "amount": str(charge.amount_xaf),
            "user_data": {"user_name": card_payer_name(charge.payer_name), "user_email": charge.payer_email},
        }
        if charge.callback_url:
            payload["callback_url"] = charge.callback_url
        resp = self._transport("POST", PAYIN_PATH, payload=payload, headers=self._base_headers())
        if not isinstance(resp, dict) or resp.get("status") != "REQUEST_OK":
            self._raise_for_gateway_response(resp, "Gateway rejected card payment request")
        data = resp.get("data") or {}
        if not isinstance(data, dict) or not data.get("id"):
            raise NokashGatewayError("Gateway response missing transaction id", retry_action="check_status_before_retry", money_may_have_moved=True)
        url = str(data.get("payment_url") or "").strip()
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or len(url) > 2000:
            raise NokashGatewayError("Gateway returned no secure payment page", retry_action="check_status_before_retry", money_may_have_moved=True)
        return {
            "provider": "nokash",
            "direction": "payin",
            "currency": "XAF",
            "country": COUNTRY_CM,
            "payment_method": METHOD_CARD,
            "transaction_id": str(data["id"]),
            "order_id": str(data.get("order_id") or data.get("orderId") or charge.order_id),
            "amount_xaf": _parse_whole_xaf(data.get("amount") if data.get("amount") is not None else charge.amount_xaf),
            "payment_url": url,
            "state": str(data.get("status") or "PENDING").upper(),
        }

    def initiate_payout(self, charge: NokashCharge, auto_transfer_allow: bool = False) -> dict[str, Any]:
        """Initiate a Cameroon Mobile Money payout via two-step auth (`POST /trans/api-payout-request/407`)."""
        phone, method = validate_charge(charge)
        auth_code = self.get_auth_code(include_app_key=True)
        payload = self._build_transfer_payload(charge, phone, method)
        if auto_transfer_allow:
            payload["other_info"] = {"auto_transfer_allow": True}

        resp = self._transport(
            "POST",
            PAYOUT_PATH,
            payload=payload,
            headers=self._base_headers({"auth-code": auth_code}),
        )
        if not isinstance(resp, dict) or resp.get("status") != "REQUEST_OK":
            self._raise_for_gateway_response(resp, "Gateway rejected payout request")

        data = resp.get("data") or {}
        if not isinstance(data, dict) or not data.get("id"):
            raise NokashGatewayError("Gateway payout response missing transaction id", retry_action="check_status_before_retry", money_may_have_moved=True)

        return {
            "provider": "nokash",
            "direction": "payout",
            "currency": "XAF",
            "country": COUNTRY_CM,
            "payment_method": method,
            "transaction_id": str(data["id"]),
            "order_id": str(data.get("orderId") or charge.order_id),
            "amount_xaf": _parse_whole_xaf(data.get("amount") if data.get("amount") is not None else charge.amount_xaf),
            "phone": str(data.get("phone") or phone),
            "state": str(data.get("status") or "PENDING").upper(),
            "gateway_response": data,
        }

    def check_status(self, transaction_id: str) -> dict[str, Any]:
        """Poll transaction state via Check Status 611 (`POST /lapas-on-trans/trans/611/status-request`)."""
        txid = str(transaction_id or "").strip()
        if not txid or len(txid) > 80:
            raise ValueError("Invalid transaction_id")
        resp = self._transport(
            "POST",
            STATUS_PATH,
            headers=self._base_headers(),
            query={"i_space_key": self.i_space_key, "transaction_id": txid},
        )
        if not isinstance(resp, dict) or resp.get("status") != "REQUEST_OK":
            self._raise_for_gateway_response(resp, "Unable to retrieve transaction status")
        data = resp.get("data")
        if not isinstance(data, dict):
            raise NokashGatewayError("Transaction status data missing", retry_action="check_status_before_retry")
        return data

    def verify_paid(self, transaction_id: str, expected_order_id: str, expected_amount_xaf: int) -> dict[str, Any]:
        """Server-to-server verification: fail closed unless status is SUCCESS and orderId/amount match."""
        data = self.check_status(transaction_id)
        tx_status = str(data.get("status", "")).upper()
        if tx_status not in SUCCESS_STATUSES:
            reason = data.get("statusReason") or tx_status or "NOT_SUCCESS"
            raise NokashGatewayError(f"Transaction not paid (status={tx_status}, reason={reason})", retry_action="fix_request")

        actual_order_id = str(data.get("orderId") or "")
        if actual_order_id != expected_order_id:
            raise NokashGatewayError(f"orderId mismatch: expected {expected_order_id}, got {actual_order_id}", retry_action="fix_request")

        try:
            actual_amount = _parse_whole_xaf(data.get("amount"))
        except ValueError as exc:
            raise NokashGatewayError("Invalid amount in verification response", retry_action="fix_request") from exc
        if actual_amount != expected_amount_xaf:
            raise NokashGatewayError(
                f"Amount mismatch: expected {expected_amount_xaf} XAF, got {actual_amount} XAF",
                retry_action="fix_request",
            )

        return {
            "provider": "nokash",
            "provider_transaction_id": str(data.get("id") or transaction_id),
            "order_id": expected_order_id,
            "amount_xaf": actual_amount,
            "phone": str(data.get("phone") or ""),
            "state": "PAID_VERIFIED",
        }

    def get_balance(self) -> dict[str, Any]:
        """Retrieve account & per-app balances using Nokash Balance API v3.01 two-step auth."""
        auth_code = self.get_auth_code(include_app_key=False)
        bal_resp = self._transport(
            "POST",
            BALANCE_PATH,
            headers=self._base_headers({"auth-code": auth_code}),
            query={"i_space_key": self.i_space_key},
        )
        if not isinstance(bal_resp, dict) or bal_resp.get("status") != "GET_SUCCESS":
            self._raise_for_gateway_response(bal_resp, "Failed to read balance")
        return bal_resp.get("data") or {}
