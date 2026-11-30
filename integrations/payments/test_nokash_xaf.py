import importlib.util
import sys
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("nokash_xaf", Path(__file__).with_name("nokash_xaf.py"))
nokash = importlib.util.module_from_spec(SPEC)
sys.modules["nokash_xaf"] = nokash
SPEC.loader.exec_module(nokash)


class TestNokashXAFAdapterV6(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.auth_counter = 0

        def transport(method, path, payload=None, headers=None, query=None):
            self.calls.append((method, path, payload, headers, query))
            if path == nokash.OPTIONS_PAYIN_PATH:
                return {
                    "status": "REQUEST_OK",
                    "message": "success",
                    "data": {
                        "country": query["country"],
                        "currencies": ["XAF"],
                        "paymentMethods": ["MTN_MOMO", "ORANGE_MONEY"],
                        "paymentTypeEnums": ["CM_MOBILEMONEY"],
                    },
                }
            if path == nokash.OPTIONS_PAYOUT_PATH:
                return {
                    "status": "REQUEST_OK",
                    "message": "success",
                    "data": {
                        "country": query["country"],
                        "currencies": ["XAF"],
                        "paymentMethods": ["MTN_MOMO", "ORANGE_MONEY", "EUM"],
                        "paymentTypeEnums": ["CM_MOBILEMONEY"],
                    },
                }
            if path == nokash.PAYIN_PATH:
                return {
                    "status": "REQUEST_OK",
                    "message": "Payin request initiated",
                    "data": {
                        "id": "nk_tx_123456",
                        "status": "PENDING",
                        "amount": str(payload["amount"]),
                        "orderId": payload["order_id"],
                        "phone": payload["user_data"]["user_phone"],
                    },
                }
            if path == nokash.PAYOUT_PATH:
                assert headers["auth-code"].startswith("TEMP_AUTH_CODE_")
                return {
                    "status": "REQUEST_OK",
                    "message": "Payout request initiated",
                    "data": {
                        "id": "nk_po_999",
                        "status": "PENDING",
                        "amount": str(payload["amount"]),
                        "orderId": payload["order_id"],
                        "phone": payload["user_data"]["user_phone"],
                    },
                }
            if path == nokash.STATUS_PATH:
                assert query["i_space_key"] == "test_i_key"
                return {
                    "status": "REQUEST_OK",
                    "message": "Transaction status loaded",
                    "data": {
                        "id": query["transaction_id"],
                        "orderId": "BO-PAY-NOKASH01",
                        "amount": "80000",
                        "status": "SUCCESS",
                        "statusReason": None,
                        "phone": "237670000000",
                    },
                }
            if path == nokash.AUTH_PATH:
                self.auth_counter += 1
                return {"status": "LOGIN_SUCCESS", "message": "ok", "data": f"TEMP_AUTH_CODE_{self.auth_counter}"}
            if path == nokash.BALANCE_PATH:
                assert headers["auth-code"].startswith("TEMP_AUTH_CODE_")
                return {
                    "status": "GET_SUCCESS",
                    "message": "ok",
                    "data": {"totalBalance": 450000, "balancePerApps": []},
                }
            return {"status": "REQUEST_OK", "data": {}}

        self.adapter = nokash.NokashXAF(
            "test_i_key",
            "test_app_key",
            integration_header="nk_int_header_test",
            transport=transport,
        )

    def test_phone_normalization_and_operator_detection(self):
        self.assertEqual(nokash.normalize_cm_phone("+237 670 00 00 00"), "237670000000")
        self.assertEqual(nokash.normalize_cm_phone("690123456"), "237690123456")
        self.assertEqual(nokash.detect_cm_method("670000000"), "MTN_MOMO")
        self.assertEqual(nokash.detect_cm_method("237690123456"), "ORANGE_MONEY")
        with self.assertRaises(ValueError):
            nokash.normalize_cm_phone("12345")

    def test_initiate_payin_sends_v6_string_amount_ts_hmac_and_integration_header(self):
        charge = nokash.NokashCharge(
            order_id="BO-PAY-NOKASH01",
            amount_xaf=500,
            phone="670000000",
            callback_url="https://sciblueocean-api.163.61.44.41.sslip.io/api/booking/nokash/callback",
        )
        res = self.adapter.initiate_payin(charge, timestamp=1763634000)
        self.assertEqual(res["state"], "PENDING")
        self.assertEqual(res["payment_method"], "MTN_MOMO")
        self.assertEqual(res["transaction_id"], "nk_tx_123456")
        self.assertEqual(res["amount_xaf"], 500)

        _, path, payload, headers, _ = self.calls[0]
        self.assertEqual(path, nokash.PAYIN_PATH)
        self.assertEqual(payload["amount"], "500")
        self.assertIsInstance(payload["amount"], str)
        self.assertEqual(headers["X-NK-Integration"], "nk_int_header_test")
        expected_sig = nokash.compute_hmac_signature(
            "test_i_key", "BO-PAY-NOKASH01", 500, "237670000000", "test_app_key"
        )
        self.assertEqual(headers["hmac-signature"], f"t=1763634000,s={expected_sig}")

    def test_check_status_uses_611_endpoint_with_i_space_key_and_integration_header(self):
        self.assertEqual(nokash.STATUS_PATH, "/lapas-on-trans/trans/611/status-request")
        verified = self.adapter.verify_paid("nk_tx_123456", "BO-PAY-NOKASH01", 80000)
        self.assertEqual(verified["state"], "PAID_VERIFIED")
        self.assertEqual(verified["amount_xaf"], 80000)

        _, path, _, headers, query = self.calls[0]
        self.assertEqual(path, nokash.STATUS_PATH)
        self.assertEqual(query, {"i_space_key": "test_i_key", "transaction_id": "nk_tx_123456"})
        self.assertEqual(headers["X-NK-Integration"], "nk_int_header_test")

        with self.assertRaises(nokash.NokashGatewayError):
            self.adapter.verify_paid("nk_tx_123456", "BO-PAY-WRONG", 80000)
        with self.assertRaises(nokash.NokashGatewayError):
            self.adapter.verify_paid("nk_tx_123456", "BO-PAY-NOKASH01", 40000)

    def test_callback_signature_verification_v6(self):
        import hashlib, hmac
        body = {
            "id": "9fd1bfefb5e34c7eab5d0fa61edf7b1f2030",
            "orderId": "CMD-2026-000123",
            "amount": "500",
            "status": "SUCCESS",
            "statusReason": None,
            "initiatedAt": "2026-11-20T10:15:02",
            "phone": "237670000000",
        }
        signed = "9fd1bfefb5e34c7eab5d0fa61edf7b1f2030:500:CMD-2026-000123:SUCCESS:237670000000"
        sig = hmac.new(b"test_i_key", signed.encode(), hashlib.sha256).hexdigest()
        header = f"t=1763634062,s={sig}"
        self.assertTrue(nokash.verify_callback_signature(body, header, "test_i_key"))
        self.assertFalse(nokash.verify_callback_signature(body, header, "wrong_key"))
        self.assertFalse(nokash.verify_callback_signature({**body, "amount": "900"}, header, "test_i_key"))
        self.assertFalse(nokash.verify_callback_signature(body, "", "test_i_key"))

        # Missing phone serialized as literal "null" per Guide v6 Section 8
        body_null = {**body, "phone": None}
        signed_null = "9fd1bfefb5e34c7eab5d0fa61edf7b1f2030:500:CMD-2026-000123:SUCCESS:null"
        sig_null = hmac.new(b"test_i_key", signed_null.encode(), hashlib.sha256).hexdigest()
        self.assertTrue(nokash.verify_callback_signature(body_null, f"t=1,s={sig_null}", "test_i_key"))

    def test_payout_and_options_and_balance(self):
        payin_opts = self.adapter.get_payin_options("CM")
        payout_opts = self.adapter.get_payout_options("CM")
        self.assertIn("MTN_MOMO", payin_opts["paymentMethods"])
        self.assertIn("ORANGE_MONEY", payout_opts["paymentMethods"])

        po = self.adapter.initiate_payout(
            nokash.NokashCharge(
                order_id="PAY-2026-000045",
                amount_xaf=750,
                phone="237690000000",
                callback_url="https://sciblueocean-api.163.61.44.41.sslip.io/api/booking/nokash/callback",
            ),
            auto_transfer_allow=True,
        )
        self.assertEqual(po["direction"], "payout")
        self.assertEqual(po["transaction_id"], "nk_po_999")
        auth_call = self.calls[2]
        payout_call = self.calls[3]
        self.assertEqual(auth_call[4], {"i_space_key": "test_i_key", "app_space_key": "test_app_key"})
        self.assertEqual(payout_call[2]["other_info"], {"auto_transfer_allow": True})
        self.assertEqual(payout_call[3]["X-NK-Integration"], "nk_int_header_test")

        bal = self.adapter.get_balance()
        self.assertEqual(bal["totalBalance"], 450000)

    def test_error_classification_rules(self):
        self.assertEqual(nokash.classify_nokash_error("REQUEST_BAD_INFOS", "amount limited to 1000"), ("fix_request", False))
        self.assertEqual(
            nokash.classify_nokash_error("REQUEST_ERROR", "provider is not available for the moment"),
            ("retry_later_new_order", False),
        )
        self.assertEqual(nokash.classify_nokash_error("REQUEST_UNKNOW", "unexpected error"), ("check_status_before_retry", True))

    def test_reject_invalid_amount_or_insecure_callback(self):
        with self.assertRaises(ValueError):
            self.adapter.initiate_payin(nokash.NokashCharge("BO-PAY-LOW", 100, "237670000000"))
        with self.assertRaises(ValueError):
            self.adapter.initiate_payin(
                nokash.NokashCharge("BO-PAY-HTTP", 1000, "237670000000", callback_url="http://insecure.local/cb")
            )


if __name__ == "__main__":
    unittest.main()
