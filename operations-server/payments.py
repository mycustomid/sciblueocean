"""NOKASH v6 (11-2026) payment orchestration, callback verification, and reconciliation."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
_ADAPTER_PATH = ROOT / "integrations" / "payments" / "nokash_xaf.py"
_SPEC = importlib.util.spec_from_file_location("nokash_xaf", _ADAPTER_PATH)
nokash = importlib.util.module_from_spec(_SPEC)
sys.modules.setdefault("nokash_xaf", nokash)
_SPEC.loader.exec_module(nokash)

NokashCharge = nokash.NokashCharge
NokashGatewayError = nokash.NokashGatewayError
NokashXAF = nokash.NokashXAF

TERMINAL_STATES = frozenset({"paid", "partial", "failed", "canceled", "timeout"})
INTEGRATION_CHECKOUT_AMOUNT_XAF = 200


def _utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clean_secret(env_name: str) -> str:
    val = os.getenv(env_name, "").strip()
    if not val or val.startswith("REPLACE_WITH_"):
        return ""
    return val


def migrate(cx) -> None:
    """Idempotently migrate payment_intents, payment_events, and payment_payouts tables."""
    cols = {row["name"] for row in cx.execute("PRAGMA table_info(payment_intents)")}
    if "payment_method" not in cols:
        cx.execute("ALTER TABLE payment_intents ADD COLUMN payment_method TEXT NOT NULL DEFAULT ''")
    if "payer_phone" not in cols:
        cx.execute("ALTER TABLE payment_intents ADD COLUMN payer_phone TEXT NOT NULL DEFAULT ''")
    if "status_reason" not in cols:
        cx.execute("ALTER TABLE payment_intents ADD COLUMN status_reason TEXT NOT NULL DEFAULT ''")
    if "last_status_check_at" not in cols:
        cx.execute("ALTER TABLE payment_intents ADD COLUMN last_status_check_at REAL NOT NULL DEFAULT 0")
    if "paid_at" not in cols:
        cx.execute("ALTER TABLE payment_intents ADD COLUMN paid_at TEXT NOT NULL DEFAULT ''")
    if "attempt_count" not in cols:
        cx.execute("ALTER TABLE payment_intents ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 1")

    cx.executescript(
        """
        CREATE TABLE IF NOT EXISTS payment_events (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          provider TEXT NOT NULL,
          direction TEXT NOT NULL DEFAULT 'payin',
          provider_transaction_id TEXT NOT NULL,
          external_reference TEXT NOT NULL,
          status TEXT NOT NULL,
          amount_xaf INTEGER NOT NULL DEFAULT 0,
          phone TEXT NOT NULL DEFAULT '',
          status_reason TEXT NOT NULL DEFAULT '',
          signature_valid INTEGER NOT NULL DEFAULT 0,
          source TEXT NOT NULL DEFAULT 'callback',
          raw_payload TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL,
          UNIQUE(provider, provider_transaction_id, status)
        );
        CREATE TABLE IF NOT EXISTS payment_payouts (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          booking_id INTEGER REFERENCES bookings(id),
          provider TEXT NOT NULL DEFAULT 'NOKASH',
          external_reference TEXT NOT NULL UNIQUE,
          payment_method TEXT NOT NULL,
          beneficiary_phone TEXT NOT NULL,
          amount_xaf INTEGER NOT NULL CHECK(amount_xaf > 0),
          currency TEXT NOT NULL DEFAULT 'XAF',
          reason TEXT NOT NULL,
          state TEXT NOT NULL DEFAULT 'pending',
          provider_transaction_id TEXT NOT NULL DEFAULT '',
          status_reason TEXT NOT NULL DEFAULT '',
          last_status_check_at REAL NOT NULL DEFAULT 0,
          created_by TEXT NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        """
    )


def gateway_config() -> dict[str, Any]:
    """Read current NOKASH gateway configuration from environment without caching stale keys."""
    flag = os.getenv("NOKASH_ENABLED", "NO").strip().upper() in ("1", "YES", "TRUE", "ON")
    i_key = _clean_secret("NOKASH_I_SPACE_KEY")
    app_key = _clean_secret("NOKASH_APP_SPACE_KEY")
    integration_header = _clean_secret("NOKASH_INTEGRATION_HEADER")
    callback_url = os.getenv("NOKASH_CALLBACK_URL", "").strip()
    if callback_url and not callback_url.startswith("https://"):
        callback_url = ""
    card_flag = os.getenv("NOKASH_CARD_ENABLED", "YES").strip().upper() in ("1", "YES", "TRUE", "ON")

    enabled = bool(flag and i_key and app_key)
    integration_mode = bool(integration_header)
    if not enabled:
        mode = "disabled"
        payment_flag = "DISABLED"
    elif integration_mode:
        mode = "integration"
        payment_flag = "NOKASH_INTEGRATION"
    else:
        mode = "production"
        payment_flag = "NOKASH_LIVE"

    return {
        "enabled": enabled,
        "mode": mode,
        "payment_flag": payment_flag,
        "integration_mode": integration_mode,
        "i_space_key": i_key,
        "app_space_key": app_key,
        "integration_header": integration_header,
        "callback_url": callback_url,
        "card_enabled": bool(enabled and card_flag),
    }


def public_gateway_info() -> dict[str, Any]:
    """Return non-secret gateway capabilities safe for guest and staff UI responses."""
    cfg = gateway_config()
    return {
        "provider": "nokash",
        "enabled": cfg["enabled"],
        "mode": cfg["mode"],
        "integration_mode": cfg["integration_mode"],
        "currency": "XAF",
        "country": "CM",
        "methods": ["MTN_MOMO", "ORANGE_MONEY", "I_CARD"] if cfg["card_enabled"] else ["MTN_MOMO", "ORANGE_MONEY"],
        "card_enabled": cfg["card_enabled"],
        "min_amount_xaf": 200,
        "max_amount_xaf": nokash.INTEGRATION_MAX_AMOUNT_XAF if cfg["integration_mode"] else 10_000_000,
        "poll_min_interval_seconds": nokash.STATUS_POLL_MIN_INTERVAL_SECONDS,
    }


def build_client(transport: Callable[..., dict[str, Any]] | None = None) -> NokashXAF:
    """Build configured NokashXAF client or raise RuntimeError if gateway is disabled."""
    cfg = gateway_config()
    if not cfg["enabled"]:
        raise RuntimeError("NOKASH payment gateway is not configured")
    return NokashXAF(
        i_space_key=cfg["i_space_key"],
        app_space_key=cfg["app_space_key"],
        integration_header=cfg["integration_header"],
        transport=transport,
    )


def mask_phone(phone: str) -> str:
    """Mask Cameroon phone digits for safe receipt/status display (e.g., `23767****000`)."""
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if len(digits) < 8:
        return digits
    return digits[:5] + "****" + digits[-3:]


def booking_payable_amount(cx, booking: dict[str, Any]) -> int:
    """Calculate total XAF payable = booking estimate + folio charges."""
    extra = cx.execute(
        "SELECT COALESCE(SUM(amount_xaf), 0) AS total FROM charges WHERE booking_id=?",
        (booking["id"],),
    ).fetchone()["total"]
    return int(booking["estimate_xaf"]) + int(extra or 0)


def public_intent_view(cx, booking_id: int) -> dict[str, Any]:
    """Return sanitized payment status dictionary for public guest lookup."""
    row = cx.execute(
        """SELECT provider, external_reference, amount_xaf, currency, state,
                  provider_transaction_id, payment_method, payer_phone, status_reason,
                  updated_at, paid_at, attempt_count, checkout_url
           FROM payment_intents WHERE booking_id=?""",
        (booking_id,),
    ).fetchone()
    if not row:
        return {"state": "not_initiated", "currency": "XAF"}
    item = dict(row)
    item["payer_phone_masked"] = mask_phone(item.pop("payer_phone", ""))
    # Only a card payment that is still open exposes its dedicated NOKASH page.
    if item.get("payment_method") != "I_CARD" or item.get("state") != "pending":
        item.pop("checkout_url", None)
    return item


def list_payments_for_staff(cx) -> list[dict[str, Any]]:
    """List payin records for manager/finance register."""
    rows = cx.execute(
        """SELECT p.id, p.booking_id, p.provider, p.external_reference, p.amount_xaf,
                  p.currency, p.state, p.provider_transaction_id, p.payment_method,
                  p.payer_phone, p.status_reason, p.updated_at, p.paid_at, p.attempt_count,
                  b.reference AS booking_reference, b.guest AS guest
           FROM payment_intents p
           JOIN bookings b ON b.id = p.booking_id
           ORDER BY p.id DESC"""
    ).fetchall()
    return [dict(r) for r in rows]


def list_payouts_for_staff(cx) -> list[dict[str, Any]]:
    """List payout records for manager/finance register."""
    rows = cx.execute(
        """SELECT po.*, b.reference AS booking_reference
           FROM payment_payouts po
           LEFT JOIN bookings b ON b.id = po.booking_id
           ORDER BY po.id DESC"""
    ).fetchall()
    return [dict(r) for r in rows]


def _ussd_instruction(method: str) -> dict[str, str]:
    if method == "ORANGE_MONEY":
        return {
            "code": "#150#",
            "fr": "Validez la demande Orange Money sur votre téléphone (#150#) avec votre code secret.",
            "en": "Approve the Orange Money prompt on your phone (#150#) with your PIN.",
        }
    return {
        "code": "*126#",
        "fr": "Validez la demande MTN Mobile Money sur votre téléphone (*126#) avec votre code PIN.",
        "en": "Approve the MTN Mobile Money prompt on your phone (*126#) with your PIN.",
    }


def _reconcile_payin_in_tx(
    cx,
    intent: dict[str, Any],
    status_data: dict[str, Any],
    *,
    source: str,
    actor: str,
    signature_valid: int = 0,
    raw_payload: str = "",
    checked_at: float | None = None,
) -> dict[str, Any]:
    now_iso = _utcnow()
    now_ts = time.time() if checked_at is None else checked_at
    txid = str(status_data.get("id") or "")
    actual_order = str(status_data.get("orderId") or "")
    tx_status = str(status_data.get("status") or "").strip().upper()
    reason = str(status_data.get("statusReason") or "").strip()
    phone = str(status_data.get("phone") or "")
    try:
        actual_amount = nokash._parse_whole_xaf(status_data.get("amount"))
    except ValueError:
        actual_amount = -1

    cx.execute("UPDATE payment_intents SET last_status_check_at=? WHERE id=?", (now_ts, intent["id"]))

    if tx_status == "PENDING" and intent["state"] in ("unknown", "submitting"):
        if (not txid or actual_order != intent["external_reference"]
                or actual_amount != int(intent["amount_xaf"])
                or (intent["payment_method"] != "I_CARD" and phone != intent["payer_phone"])
                or (intent["provider_transaction_id"] and intent["provider_transaction_id"] != txid)):
            raise NokashGatewayError("Pending transaction verification mismatch", retry_action="check_status_before_retry")
        cx.execute("UPDATE payment_intents SET provider_transaction_id=?,state='pending',status_reason='',updated_at=? WHERE id=?", (txid,now_iso,intent["id"]))

    if tx_status == "SUCCESS":
        if (not txid or actual_order != intent["external_reference"] or actual_amount != int(intent["amount_xaf"])
                or (intent["payment_method"] != "I_CARD" and phone != intent["payer_phone"]) or (intent["provider_transaction_id"] and intent["provider_transaction_id"] != txid)):
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                (actor, "payment:nokash_mismatch", "payment", intent["external_reference"], now_iso),
            )
            raise NokashGatewayError(
                "NOKASH verification mismatch on orderId or amount",
                retry_action="fix_request",
            )
        cx.execute(
            """INSERT OR IGNORE INTO payment_events
               (provider, direction, provider_transaction_id, external_reference, status,
                amount_xaf, phone, status_reason, signature_valid, source, raw_payload, created_at)
               VALUES('NOKASH', 'payin', ?, ?, 'SUCCESS', ?, ?, '', ?, ?, ?, ?)""",
            (txid, intent["external_reference"], actual_amount, phone, signature_valid, source, raw_payload, now_iso),
        )
        if intent["state"] != "paid":
            booking_row = cx.execute("SELECT * FROM bookings WHERE id=?", (intent["booking_id"],)).fetchone()
            payable = booking_payable_amount(cx, dict(booking_row)) if booking_row else None
            full = payable is not None and actual_amount >= payable
            cx.execute(
                """UPDATE payment_intents
                   SET state=?, status_reason=?, paid_at=?, updated_at=?, provider_transaction_id=?
                   WHERE id=?""",
                ("paid" if full else "partial", "" if full else "Payment does not cover booking total; reconcile manually",
                 now_iso if full else "", now_iso, txid, intent["id"]),
            )
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                (actor, "payment:nokash_paid" if full else "payment:nokash_partial", "payment", intent["external_reference"], now_iso),
            )
    elif tx_status in nokash.FINAL_FAILURE_STATUSES:
        if (not txid or actual_order != intent["external_reference"] or actual_amount != int(intent["amount_xaf"])
                or (intent["payment_method"] != "I_CARD" and phone != intent["payer_phone"]) or (intent["provider_transaction_id"] and intent["provider_transaction_id"] != txid)):
            raise NokashGatewayError("Failed transaction verification mismatch", retry_action="check_status_before_retry")
        cx.execute(
            """INSERT OR IGNORE INTO payment_events
               (provider, direction, provider_transaction_id, external_reference, status,
                amount_xaf, phone, status_reason, signature_valid, source, raw_payload, created_at)
               VALUES('NOKASH', 'payin', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                txid,
                intent["external_reference"],
                tx_status,
                max(0, actual_amount),
                phone,
                reason,
                signature_valid,
                source,
                raw_payload,
                now_iso,
            ),
        )
        if intent["state"] not in ("paid", "partial"):
            new_state = tx_status.lower()
            cx.execute(
                "UPDATE payment_intents SET state=?, status_reason=?, updated_at=? WHERE id=?",
                (new_state, reason, now_iso, intent["id"]),
            )
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                (actor, f"payment:nokash_{new_state}", "payment", intent["external_reference"], now_iso),
            )

    return dict(cx.execute("SELECT * FROM payment_intents WHERE id=?", (intent["id"],)).fetchone())


def _reconcile_payout_in_tx(
    cx,
    payout: dict[str, Any],
    status_data: dict[str, Any],
    *,
    source: str,
    actor: str,
    signature_valid: int = 0,
    raw_payload: str = "",
    checked_at: float | None = None,
) -> dict[str, Any]:
    now_iso = _utcnow()
    now_ts = time.time() if checked_at is None else checked_at
    txid = str(status_data.get("id") or "")
    actual_order = str(status_data.get("orderId") or "")
    tx_status = str(status_data.get("status") or "").strip().upper()
    reason = str(status_data.get("statusReason") or "").strip()
    phone = str(status_data.get("phone") or "")
    try:
        actual_amount = nokash._parse_whole_xaf(status_data.get("amount"))
    except ValueError:
        actual_amount = -1

    cx.execute("UPDATE payment_payouts SET last_status_check_at=? WHERE id=?", (now_ts, payout["id"]))

    if tx_status == "PENDING" and payout["state"] in ("unknown", "submitting"):
        if (not txid or actual_order != payout["external_reference"]
                or actual_amount != int(payout["amount_xaf"])
                or phone != payout["beneficiary_phone"]
                or (payout["provider_transaction_id"] and payout["provider_transaction_id"] != txid)):
            raise NokashGatewayError("Pending transaction verification mismatch", retry_action="check_status_before_retry")
        cx.execute("UPDATE payment_payouts SET provider_transaction_id=?,state='pending',status_reason='',updated_at=? WHERE id=?", (txid,now_iso,payout["id"]))

    if tx_status == "SUCCESS":
        if (not txid or actual_order != payout["external_reference"] or actual_amount != int(payout["amount_xaf"])
                or phone != payout["beneficiary_phone"] or (payout["provider_transaction_id"] and payout["provider_transaction_id"] != txid)):
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                (actor, "payout:nokash_mismatch", "payout", payout["external_reference"], now_iso),
            )
            raise NokashGatewayError("NOKASH payout verification mismatch", retry_action="fix_request")
        cx.execute(
            """INSERT OR IGNORE INTO payment_events
               (provider, direction, provider_transaction_id, external_reference, status,
                amount_xaf, phone, status_reason, signature_valid, source, raw_payload, created_at)
               VALUES('NOKASH', 'payout', ?, ?, 'SUCCESS', ?, ?, '', ?, ?, ?, ?)""",
            (txid, payout["external_reference"], actual_amount, phone, signature_valid, source, raw_payload, now_iso),
        )
        if payout["state"] != "paid":
            cx.execute(
                "UPDATE payment_payouts SET state='paid', status_reason='', updated_at=?, provider_transaction_id=? WHERE id=?",
                (now_iso, txid, payout["id"]),
            )
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                (actor, "payout:nokash_paid", "payout", payout["external_reference"], now_iso),
            )
    elif tx_status in nokash.FINAL_FAILURE_STATUSES:
        if (not txid or actual_order != payout["external_reference"] or actual_amount != int(payout["amount_xaf"])
                or phone != payout["beneficiary_phone"] or (payout["provider_transaction_id"] and payout["provider_transaction_id"] != txid)):
            raise NokashGatewayError("Failed transaction verification mismatch", retry_action="check_status_before_retry")
        cx.execute(
            """INSERT OR IGNORE INTO payment_events
               (provider, direction, provider_transaction_id, external_reference, status,
                amount_xaf, phone, status_reason, signature_valid, source, raw_payload, created_at)
               VALUES('NOKASH', 'payout', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                txid,
                payout["external_reference"],
                tx_status,
                max(0, actual_amount),
                phone,
                reason,
                signature_valid,
                source,
                raw_payload,
                now_iso,
            ),
        )
        if payout["state"] != "paid":
            new_state = tx_status.lower()
            cx.execute(
                "UPDATE payment_payouts SET state=?, status_reason=?, updated_at=? WHERE id=?",
                (new_state, reason, now_iso, payout["id"]),
            )
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                (actor, f"payout:nokash_{new_state}", "payout", payout["external_reference"], now_iso),
            )

    return dict(cx.execute("SELECT * FROM payment_payouts WHERE id=?", (payout["id"],)).fetchone())


def _after_failed_submit(exc: Exception) -> tuple[str, str]:
    """A refusal that moved no money may be retried; anything uncertain must be reconciled."""
    if isinstance(exc, NokashGatewayError) and not exc.money_may_have_moved:
        return "failed", "Rejected by NOKASH; no money moved"
    return "unknown", "Reconcile with NOKASH before retry"


def initiate_booking_payin_flow(
    db_ctx, db_path: Path, booking_id: int, phone: str, payment_method: str = "", *,
    actor: str = "guest", test_amount_xaf: int | None = None,
    transport: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Reserve the unique order durably before contacting the gateway."""
    cfg = gateway_config()
    card = str(payment_method or "").strip().upper() == nokash.METHOD_CARD
    if card and not cfg["card_enabled"]:
        raise RuntimeError("Card payment is not available")
    client = build_client(transport=transport)
    now_iso = _utcnow()
    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        row = cx.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not row:
            raise LookupError("Reservation not found")
        booking = dict(row)
        if booking["status"] not in ("confirmed", "checked_in"):
            raise RuntimeError("Reservation must be confirmed before payment can start")
        existing = cx.execute("SELECT * FROM payment_intents WHERE booking_id=?", (booking_id,)).fetchone()
        if existing and existing["state"] == "paid":
            raise RuntimeError("Booking is already paid")
        if existing and existing["state"] in ("pending", "submitting", "unknown", "partial"):
            raise RuntimeError("A payment is already pending or requires reconciliation")
        attempt = int(existing["attempt_count"] or 1) + 1 if existing else 1
        amount_xaf = booking_payable_amount(cx, booking)
        if test_amount_xaf is not None:
            if actor == "guest" or not cfg["integration_mode"]:
                raise ValueError("Custom integration test amounts require staff access in integration mode")
            if isinstance(test_amount_xaf, bool) or not isinstance(test_amount_xaf, int):
                raise ValueError("test_amount_xaf must be an integer")
            if not 200 <= test_amount_xaf <= nokash.INTEGRATION_MAX_AMOUNT_XAF:
                raise ValueError("Integration test amount must be between 200 and 1,000 XAF")
            if test_amount_xaf != amount_xaf:
                raise ValueError("Test amount must equal the full booking balance; partial settlement is not supported")
        order_id = f"BO-NK-{booking['reference']}-{attempt}-{secrets.token_hex(3).upper()}"
        charge = NokashCharge(order_id=order_id, amount_xaf=amount_xaf, phone="" if card else phone,
            payment_method=payment_method, callback_url=cfg["callback_url"],
            payer_name=booking["guest"], payer_email=booking["email"])
        if card:
            nokash.validate_card_charge(charge)
            normalized, method = "", nokash.METHOD_CARD
        else:
            normalized, method = nokash.validate_charge(charge)
        cx.execute("""INSERT INTO payment_intents
          (booking_id,provider,external_reference,amount_xaf,currency,state,provider_transaction_id,
           checkout_url,updated_at,payment_method,payer_phone,status_reason,last_status_check_at,paid_at,attempt_count)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(booking_id) DO UPDATE SET
          provider=excluded.provider,external_reference=excluded.external_reference,amount_xaf=excluded.amount_xaf,
          currency=excluded.currency,state=excluded.state,provider_transaction_id='',checkout_url='',
          updated_at=excluded.updated_at,payment_method=excluded.payment_method,payer_phone=excluded.payer_phone,
          status_reason='',last_status_check_at=0,paid_at='',attempt_count=excluded.attempt_count""",
          (booking_id,"NOKASH",order_id,amount_xaf,"XAF","submitting","","",now_iso,method,normalized,"",0,"",attempt))
        cx.execute("INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                   (actor,"payment:nokash_submitting","payment",order_id,now_iso))

    try:
        res = client.initiate_card_payin(charge) if card else client.initiate_payin(charge)
        if res["order_id"] != order_id or res["amount_xaf"] != amount_xaf or (not card and res["phone"] != normalized):
            raise NokashGatewayError("Gateway response does not match request", retry_action="check_status_before_retry", money_may_have_moved=True)
    except Exception as exc:
        state, reason = _after_failed_submit(exc)
        with db_ctx(db_path) as cx:
            cx.execute("UPDATE payment_intents SET state=?,status_reason=?,updated_at=? WHERE external_reference=? AND state='submitting'", (state,reason,_utcnow(),order_id))
        raise
    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        cx.execute("""UPDATE payment_intents SET state=CASE WHEN state IN ('submitting','unknown') THEN 'pending' ELSE state END,
            provider_transaction_id=CASE WHEN provider_transaction_id='' THEN ? ELSE provider_transaction_id END,
            checkout_url=?,updated_at=?,last_status_check_at=? WHERE external_reference=?""", (res["transaction_id"],res.get("payment_url",""),_utcnow(),time.time(),order_id))
        intent_view = public_intent_view(cx, booking_id)
    if card:
        return {"provider":"nokash","booking_reference":booking["reference"],"intent":intent_view,
            "payment_method":method,"payment_url":res["payment_url"]}
    return {"provider":"nokash","booking_reference":booking["reference"],"intent":intent_view,
        "payment_method":method,"phone_masked":mask_phone(normalized),"instructions":_ussd_instruction(method)}


def sync_intent_status_flow(
    db_ctx,
    db_path: Path,
    booking_id: int,
    *,
    actor: str = "system",
    force: bool = False,
    transport: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Poll NOKASH Check Status 611 politely (30s cooldown) and reconcile DB state."""
    client = build_client(transport=transport)
    with db_ctx(db_path) as cx:
        row = cx.execute("SELECT * FROM payment_intents WHERE booking_id=?", (booking_id,)).fetchone()
        if not row:
            return {"intent": {"state": "not_initiated", "currency": "XAF"}, "checked": False, "final": False}
        intent = dict(row)

    if intent["state"] in TERMINAL_STATES or not intent["provider_transaction_id"]:
        with db_ctx(db_path) as cx:
            return {"intent": public_intent_view(cx, booking_id), "checked": False, "final": intent["state"] in TERMINAL_STATES}

    elapsed = time.time() - float(intent.get("last_status_check_at") or 0)
    if not force and elapsed < nokash.STATUS_POLL_MIN_INTERVAL_SECONDS:
        with db_ctx(db_path) as cx:
            return {
                "intent": public_intent_view(cx, booking_id),
                "checked": False,
                "final": False,
                "next_poll_in_seconds": int(nokash.STATUS_POLL_MIN_INTERVAL_SECONDS - elapsed) + 1,
            }

    status_data = client.check_status(intent["provider_transaction_id"])

    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        fresh = dict(cx.execute("SELECT * FROM payment_intents WHERE id=?", (intent["id"],)).fetchone())
        updated = _reconcile_payin_in_tx(
            cx,
            fresh,
            status_data,
            source="status_611",
            actor=actor,
        )
        view = public_intent_view(cx, booking_id)

    return {"intent": view, "checked": True, "final": updated["state"] in TERMINAL_STATES}


def initiate_staff_payout_flow(
    db_ctx,
    db_path: Path,
    amount_xaf: int,
    phone: str,
    payment_method: str,
    reason: str,
    actor: str,
    *,
    booking_id: int | None = None,
    auto_transfer_allow: bool = False,
    transport: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate and execute a staff-authorized NOKASH Payout v4.07."""
    cfg = gateway_config()
    client = build_client(transport=transport)
    clean_reason = str(reason or "").strip()[:160]
    if len(clean_reason) < 4:
        raise ValueError("Payout reason must contain at least 4 characters")
    if isinstance(amount_xaf, bool) or not isinstance(amount_xaf, int):
        raise ValueError("amount_xaf must be a whole integer")

    if booking_id is not None:
        with db_ctx(db_path) as cx:
            if not cx.execute("SELECT 1 FROM bookings WHERE id=?", (booking_id,)).fetchone():
                raise LookupError("Referenced booking not found")

    order_id = f"BO-PO-{secrets.token_hex(5).upper()}"
    charge = NokashCharge(
        order_id=order_id,
        amount_xaf=amount_xaf,
        phone=phone,
        payment_method=payment_method,
        callback_url=cfg["callback_url"],
    )
    nokash.validate_charge(charge)

    normalized, method = nokash.validate_charge(charge)
    now_iso = _utcnow()
    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        existing = cx.execute("""SELECT 1 FROM payment_payouts WHERE beneficiary_phone=? AND amount_xaf=?
            AND state IN ('submitting','unknown','pending','paid') LIMIT 1""", (normalized,amount_xaf)).fetchone()
        if existing:
            raise RuntimeError("A matching payout is pending, requires reconciliation, or already succeeded; verify manually")
        cur = cx.execute("""INSERT INTO payment_payouts
          (booking_id,provider,external_reference,payment_method,beneficiary_phone,amount_xaf,currency,reason,
           state,provider_transaction_id,status_reason,last_status_check_at,created_by,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (booking_id,"NOKASH",order_id,method,normalized,amount_xaf,"XAF",
          clean_reason,"submitting","","",0,actor,now_iso,now_iso))
        payout_id = cur.lastrowid
        cx.execute("INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                   (actor,"payout:nokash_submitting","payout",order_id,now_iso))
    try:
        res = client.initiate_payout(charge, auto_transfer_allow=bool(auto_transfer_allow))
        if res["order_id"] != order_id or res["amount_xaf"] != amount_xaf or res["phone"] != normalized:
            raise NokashGatewayError("Gateway response does not match request", retry_action="check_status_before_retry", money_may_have_moved=True)
    except Exception as exc:
        state, reason = _after_failed_submit(exc)
        with db_ctx(db_path) as cx:
            cx.execute("UPDATE payment_payouts SET state=?,status_reason=?,updated_at=? WHERE id=? AND state='submitting'", (state,reason,_utcnow(),payout_id))
        raise
    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        cx.execute("""UPDATE payment_payouts SET state=CASE WHEN state IN ('submitting','unknown') THEN 'pending' ELSE state END,
          provider_transaction_id=CASE WHEN provider_transaction_id='' THEN ? ELSE provider_transaction_id END,
          updated_at=?,last_status_check_at=? WHERE id=?""", (res["transaction_id"],_utcnow(),time.time(),payout_id))
        return dict(cx.execute("SELECT * FROM payment_payouts WHERE id=?", (payout_id,)).fetchone())


def sync_payout_status_flow(
    db_ctx,
    db_path: Path,
    payout_id: int,
    *,
    actor: str = "system",
    force: bool = False,
    transport: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Poll NOKASH Check Status 611 for a payout and reconcile DB state."""
    client = build_client(transport=transport)
    with db_ctx(db_path) as cx:
        row = cx.execute("SELECT * FROM payment_payouts WHERE id=?", (payout_id,)).fetchone()
        if not row:
            raise LookupError("Payout not found")
        payout = dict(row)

    if payout["state"] in TERMINAL_STATES or not payout["provider_transaction_id"]:
        return {"payout": payout, "checked": False, "final": payout["state"] in TERMINAL_STATES}

    elapsed = time.time() - float(payout.get("last_status_check_at") or 0)
    if not force and elapsed < nokash.STATUS_POLL_MIN_INTERVAL_SECONDS:
        return {
            "payout": payout,
            "checked": False,
            "final": False,
            "next_poll_in_seconds": int(nokash.STATUS_POLL_MIN_INTERVAL_SECONDS - elapsed) + 1,
        }

    status_data = client.check_status(payout["provider_transaction_id"])
    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        fresh = dict(cx.execute("SELECT * FROM payment_payouts WHERE id=?", (payout["id"],)).fetchone())
        updated = _reconcile_payout_in_tx(cx, fresh, status_data, source="status_611", actor=actor)
    return {"payout": updated, "checked": True, "final": updated["state"] in TERMINAL_STATES}


def process_callback_flow(
    db_ctx,
    db_path: Path,
    payload: dict[str, Any],
    sig_header: str,
    transport: Callable[..., dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], int]:
    """Verify signed NOKASH callback, enforce idempotency, and cross-check SUCCESS via Check Status 611."""
    cfg = gateway_config()
    if not cfg["i_space_key"]:
        return {"error": "NOKASH gateway is not configured"}, 503

    if not nokash.verify_callback_signature(payload, sig_header, cfg["i_space_key"]):
        with db_ctx(db_path) as cx:
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                ("nokash-callback", "payment:nokash_callback_invalid_signature", "payment", str(payload.get("orderId") or "unknown")[:80], _utcnow()),
            )
        return {"error": "Invalid signature"}, 401

    txid = str(payload.get("id") or "").strip()
    order_id = str(payload.get("orderId") or "").strip()
    cb_status = str(payload.get("status") or "").strip().upper()
    if not txid or not order_id:
        return {"error": "Missing transaction id or order reference"}, 400
    raw_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)[:4000]

    with db_ctx(db_path) as cx:
        if txid and cb_status:
            dup = cx.execute(
                "SELECT 1 FROM payment_events WHERE provider='NOKASH' AND provider_transaction_id=? AND status=?",
                (txid, cb_status),
            ).fetchone()
            if dup:
                return {"ok": True, "duplicate": True}, 200

        intent_row = cx.execute(
            "SELECT * FROM payment_intents WHERE provider_transaction_id=? OR external_reference=? LIMIT 1",
            (txid, order_id),
        ).fetchone()
        payout_row = None
        if not intent_row:
            payout_row = cx.execute(
                "SELECT * FROM payment_payouts WHERE provider_transaction_id=? OR external_reference=? LIMIT 1",
                (txid, order_id),
            ).fetchone()

        if not intent_row and not payout_row:
            cx.execute(
                "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
                ("nokash-callback", "payment:nokash_callback_unmatched", "payment", order_id or txid or "unknown", _utcnow()),
            )
            return {"ok": True, "matched": False}, 200

        if cb_status in nokash.FINAL_FAILURE_STATUSES:
            cx.execute("BEGIN IMMEDIATE")
            if intent_row:
                fresh = dict(cx.execute("SELECT * FROM payment_intents WHERE id=?", (intent_row["id"],)).fetchone())
                _reconcile_payin_in_tx(
                    cx,
                    fresh,
                    payload,
                    source="callback",
                    actor="nokash-callback",
                    signature_valid=1,
                    raw_payload=raw_json,
                )
            elif payout_row:
                fresh_po = dict(cx.execute("SELECT * FROM payment_payouts WHERE id=?", (payout_row["id"],)).fetchone())
                _reconcile_payout_in_tx(
                    cx,
                    fresh_po,
                    payload,
                    source="callback",
                    actor="nokash-callback",
                    signature_valid=1,
                    raw_payload=raw_json,
                )
            return {"ok": True, "status": cb_status}, 200

    if cb_status != "SUCCESS":
        return {"ok": True, "ignored": True}, 200

    # For SUCCESS callbacks, re-verify independently via Check Status 611 before crediting.
    client = build_client(transport=transport)
    verified_data = client.check_status(txid or (intent_row["provider_transaction_id"] if intent_row else payout_row["provider_transaction_id"]))
    if str(verified_data.get("id") or "") != txid:
        raise NokashGatewayError("Provider transaction id mismatch", retry_action="check_status_before_retry")

    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        if intent_row:
            fresh = dict(cx.execute("SELECT * FROM payment_intents WHERE id=?", (intent_row["id"],)).fetchone())
            _reconcile_payin_in_tx(
                cx,
                fresh,
                verified_data,
                source="callback+status_611",
                actor="nokash-callback",
                signature_valid=1,
                raw_payload=raw_json,
            )
        elif payout_row:
            fresh_po = dict(cx.execute("SELECT * FROM payment_payouts WHERE id=?", (payout_row["id"],)).fetchone())
            _reconcile_payout_in_tx(
                cx,
                fresh_po,
                verified_data,
                source="callback+status_611",
                actor="nokash-callback",
                signature_valid=1,
                raw_payload=raw_json,
            )

    return {"ok": True, "verified": str(verified_data.get("status") or "").upper() == "SUCCESS", "status": str(verified_data.get("status") or "").upper()}, 200


def create_integration_checkout_flow(
    db_ctx,
    db_path: Path,
    core,
    payload: dict[str, Any],
    *,
    transport: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Create a confirmed 200 XAF integration booking and immediately initiate NOKASH payin."""
    cfg = gateway_config()
    if not cfg["enabled"]:
        raise RuntimeError("Online payments are not connected")
    if not cfg["integration_mode"]:
        raise PermissionError("Integration 200 XAF checkout is only available in NOKASH integration mode")

    checkin = core.clean(payload.get("checkin"), 10)
    checkout = core.clean(payload.get("checkout"), 10)
    nights_count = core.nights(checkin, checkout)

    guest = core.clean(payload.get("guest"), 100)
    email = core.clean(payload.get("email"), 160).lower()
    if not 2 <= len(guest) <= 100 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Valid guest name and email are required")

    raw_guests = payload.get("guests", 1)
    if isinstance(raw_guests, bool):
        raise ValueError("Guests must be an integer")
    try:
        guests = int(raw_guests)
    except (TypeError, ValueError) as exc:
        raise ValueError("Guests must be an integer") from exc
    if not 1 <= guests <= 2:
        raise ValueError("Miague studios accommodate 1 or 2 guests")

    phone_raw = core.clean(payload.get("phone"), 32)
    method_raw = core.clean(payload.get("payment_method"), 32)
    normalized, method = nokash.validate_charge(
        NokashCharge(
            order_id="BO-PRECHECK",
            amount_xaf=INTEGRATION_CHECKOUT_AMOUNT_XAF,
            phone=phone_raw,
            payment_method=method_raw,
            callback_url=cfg["callback_url"],
            payer_name=guest,
            payer_email=email,
        )
    )

    req_id = payload.get("request_id")
    key_hash = None
    fingerprint = None
    if req_id is not None and req_id != "":
        if not isinstance(req_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{16,128}", req_id):
            raise ValueError("A valid request identifier is required")
        canonical = {
            "checkin": checkin,
            "checkout": checkout,
            "guests": guests,
            "guest": guest,
            "email": email,
            "phone": normalized,
            "payment_method": method,
        }
        fingerprint = hashlib.sha256(
            json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        key_hash = hashlib.sha256(req_id.encode("utf-8")).hexdigest()

    with db_ctx(db_path) as cx:
        cx.execute("BEGIN IMMEDIATE")
        if key_hash and fingerprint:
            previous = cx.execute("SELECT * FROM booking_submissions WHERE key_hash=?", (key_hash,)).fetchone()
            if previous:
                if not hmac.compare_digest(previous["payload_hash"], fingerprint):
                    raise RuntimeError("Request identifier already used for different booking details")
                existing = dict(
                    cx.execute(
                        """SELECT id,reference,status,guest,email,checkin,checkout,nights,guests,estimate_xaf
                           FROM bookings WHERE id=?""",
                        (previous["booking_id"],),
                    ).fetchone()
                )
                intent_view = public_intent_view(cx, existing["id"])
                payable = booking_payable_amount(cx, existing)
                pm = intent_view.get("payment_method") or method
                return {
                    "ok": True,
                    "repeated": True,
                    "integration_mode": True,
                    "amount_xaf": INTEGRATION_CHECKOUT_AMOUNT_XAF,
                    "booking": {
                        "reference": existing["reference"],
                        "status": existing["status"],
                        "guest": existing["guest"],
                        "email": existing["email"],
                        "checkin": existing["checkin"],
                        "checkout": existing["checkout"],
                        "nights": existing["nights"],
                        "guests": existing["guests"],
                        "estimate_xaf": existing["estimate_xaf"],
                        "payable_xaf": payable,
                    },
                    "payment": intent_view,
                    "payment_method": pm,
                    "phone_masked": intent_view.get("payer_phone_masked") or mask_phone(normalized),
                    "instructions": _ussd_instruction(pm),
                }

        if not core.booking_enabled(cx):
            raise ValueError("Booking is currently closed for this residence")
        quote = core.price_quote(cx, checkin, checkout, guests)
        if not quote["available"]:
            raise ValueError("Dates unavailable in demo inventory")

        ref = "BO-" + secrets.token_hex(4).upper()
        now = _utcnow()
        cur = cx.execute(
            """INSERT INTO bookings(
                   reference,guest,email,phone,checkin,checkout,guests,nights,
                   estimate_xaf,status,created_at,updated_at,identity_type,identity_number,subtotal_xaf
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                ref,
                guest,
                email,
                normalized,
                checkin,
                checkout,
                guests,
                nights_count,
                INTEGRATION_CHECKOUT_AMOUNT_XAF,
                "confirmed",
                now,
                now,
                "",
                "",
                INTEGRATION_CHECKOUT_AMOUNT_XAF,
            ),
        )
        booking_id = cur.lastrowid
        cx.execute(
            "INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)",
            ("guest_integration", "booking:create_integration_200xaf", "booking", ref, now),
        )
        if key_hash and fingerprint:
            cx.execute("INSERT INTO booking_submissions VALUES(?,?,?)", (key_hash, fingerprint, booking_id))

    payin_result = initiate_booking_payin_flow(
        db_ctx,
        db_path,
        booking_id,
        normalized,
        method,
        actor="guest_integration",
        transport=transport,
    )
    return {
        "ok": True,
        "integration_mode": True,
        "amount_xaf": INTEGRATION_CHECKOUT_AMOUNT_XAF,
        "booking": {
            "reference": ref,
            "status": "confirmed",
            "guest": guest,
            "email": email,
            "checkin": checkin,
            "checkout": checkout,
            "nights": nights_count,
            "guests": guests,
            "estimate_xaf": INTEGRATION_CHECKOUT_AMOUNT_XAF,
            "payable_xaf": INTEGRATION_CHECKOUT_AMOUNT_XAF,
        },
        "payment": payin_result["intent"],
        "payment_method": payin_result["payment_method"],
        "phone_masked": payin_result["phone_masked"],
        "instructions": payin_result["instructions"],
    }
