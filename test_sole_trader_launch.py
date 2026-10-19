import unittest
from sole_trader_launch import launch_worksheet


class LaunchTests(unittest.TestCase):
    def test_missing_identity_and_price_are_not_invented(self):
        result = launch_worksheet({})
        self.assertEqual(len(result["missing_details"]), 5)
        self.assertFalse(result["charging_enabled"])
        self.assertEqual(result["seller_and_offer"]["legal_name"], "")

    def test_configured_details_never_enable_charging(self):
        result = launch_worksheet({
            "JS_SELLER_LEGAL_NAME": "Synthetic Test Person",
            "JS_SELLER_BUSINESS_ADDRESS": "Synthetic test address",
            "JS_SELLER_CONTACT_EMAIL": "test@example.invalid",
            "JS_REPORT_TOTAL_PRICE_GBP": "25.00",
            "JS_REPORT_DELIVERY_PROMISE": "Synthetic test promise",
        })
        self.assertEqual(result["missing_details"], [])
        self.assertFalse(result["charging_enabled"])

    def test_invalid_prices_cannot_be_used(self):
        for amount in ("NaN", "Infinity", "-1", "0", "1.001", "invalid"):
            with self.subTest(amount=amount):
                result = launch_worksheet({"JS_REPORT_TOTAL_PRICE_GBP": amount})
                self.assertIn("valid_total_price_gbp", result["missing_details"])


if __name__ == "__main__":
    unittest.main()
