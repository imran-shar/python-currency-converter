#!/usr/bin/env python3
"""Tests for the Day 8 Currency Converter.

Live rates are never hit here: fetch_rates is tested with a fake
http_get, and convert / convert_amount / rate_between use fixed
rate dicts (1 USD = 276.95 PKR, 0.89 EUR, 0.75 GBP).
"""

import unittest

from currency_converter import (
    convert,
    convert_amount,
    convert_many,
    fetch_rates,
    format_conversion,
    list_currencies,
    normalise_currency,
    rate_between,
    round_result,
    validate_amount,
    validate_currency,
)

RATES_USD = {"USD": 1.0, "PKR": 276.95, "EUR": 0.89, "GBP": 0.75, "INR": 93.96}


class FakeResponse:
    def __init__(self, status_code=200, payload=None, bad_json=False):
        self.status_code = status_code
        self._payload = payload
        self._bad_json = bad_json

    def json(self):
        if self._bad_json:
            raise ValueError("not json")
        return self._payload


def fake_get_ok(url, timeout=None):
    return FakeResponse(200, {
        "result": "success",
        "time_last_update_utc": "Wed, 11 Nov 2026 00:02:32 +0000",
        "base_code": "USD",
        "rates": {"USD": 1, "PKR": 276.95, "EUR": 0.89},
    })


class TestValidateCurrency(unittest.TestCase):
    def test_valid_codes(self):
        for code in ("USD", "pkr", " eur "):
            self.assertTrue(validate_currency(code))

    def test_invalid_codes(self):
        for code in ("US", "USDD", "U5D", "", "  ", None, 123, "US-D"):
            self.assertFalse(validate_currency(code))

    def test_normalise_uppercases_and_strips(self):
        self.assertEqual(normalise_currency(" pkr "), "PKR")
        self.assertEqual(normalise_currency("usd"), "USD")

    def test_normalise_rejects_bad_code(self):
        with self.assertRaises(ValueError):
            normalise_currency("US")


class TestValidateAmount(unittest.TestCase):
    def test_valid_amounts(self):
        self.assertTrue(validate_amount(0))
        self.assertTrue(validate_amount(100))
        self.assertTrue(validate_amount(12.5))

    def test_invalid_amounts(self):
        for bad in (-1, -0.5, "100", None, True, float("nan"),
                    float("inf")):
            self.assertFalse(validate_amount(bad))


class TestConvertAmount(unittest.TestCase):
    def test_basic_conversion(self):
        self.assertAlmostEqual(convert_amount(100, 276.95), 27695.0)

    def test_zero_amount(self):
        self.assertEqual(convert_amount(0, 276.95), 0)

    def test_rejects_negative_amount(self):
        with self.assertRaises(ValueError):
            convert_amount(-5, 276.95)

    def test_rejects_bad_rate(self):
        for bad_rate in (0, -1, "276", None):
            with self.assertRaises(ValueError):
                convert_amount(100, bad_rate)


class TestRateBetween(unittest.TestCase):
    def test_same_currency_is_one(self):
        self.assertEqual(rate_between(RATES_USD, "USD", "USD"), 1.0)
        self.assertEqual(rate_between(RATES_USD, "pkr", "PKR"), 1.0)

    def test_usd_to_pkr(self):
        self.assertAlmostEqual(
            rate_between(RATES_USD, "USD", "PKR"), 276.95)

    def test_cross_rate_via_base(self):
        # 100 EUR -> USD first (100 / 0.89), then * 276.95 PKR.
        self.assertAlmostEqual(
            rate_between(RATES_USD, "EUR", "PKR"), 276.95 / 0.89)

    def test_unknown_currency(self):
        with self.assertRaises(ValueError):
            rate_between(RATES_USD, "USD", "XXX")
        with self.assertRaises(ValueError):
            rate_between(RATES_USD, "XXX", "USD")

    def test_invalid_code(self):
        with self.assertRaises(ValueError):
            rate_between(RATES_USD, "US", "PKR")


class TestConvert(unittest.TestCase):
    def test_usd_to_pkr(self):
        self.assertAlmostEqual(convert(100, "USD", "PKR", RATES_USD),
                               27695.0)

    def test_pkr_to_usd(self):
        self.assertAlmostEqual(convert(27695, "PKR", "USD", RATES_USD),
                               100.0, places=2)

    def test_same_currency_unchanged(self):
        self.assertEqual(convert(42.5, "EUR", "EUR", RATES_USD), 42.5)

    def test_convert_many(self):
        out = convert_many(100, "USD", ["PKR", "EUR"], RATES_USD)
        self.assertAlmostEqual(out["PKR"], 27695.0)
        self.assertAlmostEqual(out["EUR"], 89.0)


class TestFormatAndRound(unittest.TestCase):
    def test_format_conversion(self):
        line = format_conversion(100, "USD", 27695.17, "PKR", 276.9517,
                                  "11 Nov 2026")
        self.assertIn("100.00 USD = 27,695.17 PKR", line)
        self.assertIn("1 USD = 276.9517 PKR", line)
        self.assertIn("11 Nov 2026", line)

    def test_format_without_date(self):
        line = format_conversion(10, "USD", 8.90, "EUR", 0.89)
        self.assertIn("10.00 USD = 8.90 EUR", line)

    def test_round_result(self):
        self.assertEqual(round_result(276.9517, 2), 276.95)
        self.assertEqual(round_result(276.9517, 0), 277.0)

    def test_round_result_rejects_bad_places(self):
        for bad in (-1, 7, "2", None):
            with self.assertRaises(ValueError):
                round_result(1.5, bad)


class TestFetchRates(unittest.TestCase):
    def test_fetches_and_uppercases_rates(self):
        rates, date = fetch_rates("usd", http_get=fake_get_ok)
        self.assertEqual(rates["PKR"], 276.95)
        self.assertEqual(rates["USD"], 1.0)
        self.assertIn("11 Nov 2026", date)

    def test_rejects_bad_base(self):
        with self.assertRaises(ValueError):
            fetch_rates("US", http_get=fake_get_ok)

    def test_http_error_raises_runtime_error(self):
        def bad_status(url, timeout=None):
            return FakeResponse(500, {})
        with self.assertRaises(RuntimeError):
            fetch_rates("USD", http_get=bad_status)

    def test_failed_result_raises_runtime_error(self):
        def failed(url, timeout=None):
            return FakeResponse(200, {"result": "error"})
        with self.assertRaises(RuntimeError):
            fetch_rates("USD", http_get=failed)

    def test_bad_json_raises_runtime_error(self):
        def bad_json(url, timeout=None):
            return FakeResponse(200, None, bad_json=True)
        with self.assertRaises(RuntimeError):
            fetch_rates("USD", http_get=bad_json)

    def test_empty_rates_raises_runtime_error(self):
        def empty(url, timeout=None):
            return FakeResponse(200, {"result": "success", "rates": {}})
        with self.assertRaises(RuntimeError):
            fetch_rates("USD", http_get=empty)

    def test_network_error_raises_runtime_error(self):
        import requests

        def boom(url, timeout=None):
            raise requests.ConnectionError("offline")
        with self.assertRaises(RuntimeError):
            fetch_rates("USD", http_get=boom)


class TestListCurrencies(unittest.TestCase):
    def test_sorted_codes(self):
        self.assertEqual(list_currencies(RATES_USD),
                         ["EUR", "GBP", "INR", "PKR", "USD"])


if __name__ == "__main__":
    unittest.main()
