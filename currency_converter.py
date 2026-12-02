#!/usr/bin/env python3
"""Currency Converter — Day 8 of the Daily AI & CS Mini Projects series.

Convert an amount from one currency to another using live exchange
rates from the free, no-key ExchangeRate-API open endpoint:

    https://open.er-api.com/v6/latest/USD

Rates are fetched once per run for the source currency, so the
conversion itself is one multiplication — no API key, no signup, no
paid plan. PKR is included (handy for Imran: 1 USD was ~276.95 PKR
on 2026-11-11).

Run it:

    pip install -r requirements.txt
    python currency_converter.py 100 USD PKR
    python currency_converter.py 50 EUR USD --rate-only
    python currency_converter.py --list USD
    python currency_converter.py 1000 USD PKR --round 0

The core logic is kept in small, pure functions (convert_amount,
rate_between, format_conversion, ...) so it can be unit-tested
without touching the network — tests pass a fake fetcher instead.
"""

import argparse
import sys

import requests

API_URL = "https://open.er-api.com/v6/latest/{base}"
REQUEST_TIMEOUT = 10  # seconds


# ---------------------------------------------------------------------------
# Core logic (pure functions — easy to test without the network)
# ---------------------------------------------------------------------------

def validate_currency(code):
    """Return True if `code` looks like a 3-letter currency code."""
    return (
        isinstance(code, str)
        and len(code.strip()) == 3
        and code.strip().isalpha()
    )


def normalise_currency(code):
    """Upper-case a currency code, or raise ValueError if it is invalid."""
    if not validate_currency(code):
        raise ValueError(
            f"'{code}' is not a valid currency code — use 3 letters, e.g. USD."
        )
    return code.strip().upper()


def validate_amount(amount):
    """Return True if `amount` is a finite, non-negative number."""
    if isinstance(amount, bool):
        return False
    if not isinstance(amount, (int, float)):
        return False
    if amount != amount or amount in (float("inf"), float("-inf")):
        return False
    return amount >= 0


def convert_amount(amount, rate):
    """Convert `amount` at the given `rate` (target units per 1 source unit).

    Raises ValueError for a negative / non-numeric amount or a
    non-positive rate.
    """
    if not validate_amount(amount):
        raise ValueError("Amount must be a non-negative number.")
    if isinstance(rate, bool) or not isinstance(rate, (int, float)):
        raise ValueError("Rate must be a number.")
    if rate <= 0:
        raise ValueError("Rate must be greater than zero.")
    return amount * rate


def rate_between(rates, source, target):
    """Return the rate (target per 1 source) from a rates dict.

    `rates` maps currency codes to units per 1 unit of the base the
    rates were fetched for. Same currency converts 1:1. Raises
    ValueError for an unknown code and KeyError-style ValueError when
    a code is missing from the rates.
    """
    source = normalise_currency(source)
    target = normalise_currency(target)
    if source == target:
        return 1.0
    if source not in rates:
        raise ValueError(f"Unknown currency '{source}' — not in the rates.")
    if target not in rates:
        raise ValueError(f"Unknown currency '{target}' — not in the rates.")
    # rates are per 1 base unit: amount in base = amount / rates[source],
    # then * rates[target]. When source IS the base, rates[source] == 1.
    return rates[target] / rates[source]


def convert(amount, source, target, rates):
    """Convert `amount` from `source` to `target` using `rates`."""
    return convert_amount(amount, rate_between(rates, source, target))


def convert_many(amount, source, targets, rates):
    """Convert `amount` to each currency in `targets`; returns a dict."""
    return {
        normalise_currency(target): convert(amount, source, target, rates)
        for target in targets
    }


def format_conversion(amount, source, result, target, rate, date=None):
    """Format one conversion as a readable line, e.g.:

    100.00 USD = 27695.17 PKR (1 USD = 276.95 PKR, rates 2026-11-11)
    """
    line = (
        f"{amount:,.2f} {source} = {result:,.2f} {target} "
        f"(1 {source} = {rate:,.4f} {target}"
    )
    if date:
        line += f", rates {date}"
    return line + ")"


def round_result(value, places):
    """Round `value` to `places` decimal places (0-6, default 2)."""
    if not isinstance(places, int) or isinstance(places, bool):
        raise ValueError("Rounding places must be a whole number.")
    if not 0 <= places <= 6:
        raise ValueError("Rounding places must be between 0 and 6.")
    return round(value, places)


# ---------------------------------------------------------------------------
# Live rates (the only part that touches the network)
# ---------------------------------------------------------------------------

def fetch_rates(base, http_get=None):
    """Fetch live rates for `base` currency from the free open API.

    Returns (rates_dict, date_string). `http_get` is injectable so
    tests can pass a fake fetcher instead of hitting the network.
    Raises RuntimeError for network errors, bad responses, or an API
    result that is not "success".
    """
    base = normalise_currency(base)
    get = http_get or requests.get
    try:
        response = get(API_URL.format(base=base), timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Could not reach the exchange-rate service: {exc}"
        ) from exc
    if getattr(response, "status_code", None) != 200:
        raise RuntimeError(
            f"Exchange-rate service returned HTTP "
            f"{getattr(response, 'status_code', '?')}."
        )
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError(
            "Exchange-rate service returned invalid JSON."
        ) from exc
    if not isinstance(data, dict) or data.get("result") != "success":
        raise RuntimeError(
            "Exchange-rate service did not return a successful result."
        )
    rates = data.get("rates")
    if not isinstance(rates, dict) or not rates:
        raise RuntimeError("Exchange-rate service returned no rates.")
    return {code.upper(): float(v) for code, v in rates.items()}, data.get(
        "time_last_update_utc", ""
    )


def list_currencies(rates):
    """Return the sorted currency codes available in `rates`."""
    return sorted(rates.keys())


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Convert money between currencies using live, "
                    "free exchange rates (no API key needed)."
    )
    parser.add_argument(
        "amount", nargs="?", type=float,
        help="Amount to convert, e.g. 100.",
    )
    parser.add_argument(
        "source", nargs="?",
        help="Source currency code, e.g. USD.",
    )
    parser.add_argument(
        "target", nargs="?", default=None,
        help="Target currency code, e.g. PKR.",
    )
    parser.add_argument(
        "--to", dest="extra_targets", action="append", default=[],
        help="Convert to extra currencies too, e.g. --to EUR --to GBP.",
    )
    parser.add_argument(
        "--list", dest="list_base", default=None, metavar="BASE",
        help="List all supported currency codes for BASE (e.g. USD) "
             "and exit.",
    )
    parser.add_argument(
        "--rate-only", action="store_true",
        help="Only show the exchange rate, not the converted amount.",
    )
    parser.add_argument(
        "--round", dest="round_places", type=int, default=2,
        help="Decimal places for the result (0-6, default 2).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.list_base:
        try:
            base = normalise_currency(args.list_base)
            rates, _date = fetch_rates(base)
        except (ValueError, RuntimeError) as exc:
            print(f"Error: {exc}")
            return 1
        print(f"Supported currencies ({len(rates)}), base {base}:")
        print(", ".join(list_currencies(rates)))
        return 0

    if args.amount is None or args.source is None or args.target is None:
        print("Error: give an amount, a source and a target currency.")
        print("Example: python currency_converter.py 100 USD PKR")
        return 1
    try:
        source = normalise_currency(args.source)
        target = normalise_currency(args.target)
        targets = [target] + [
            normalise_currency(t) for t in args.extra_targets
        ]
        if not validate_amount(args.amount):
            raise ValueError("Amount must be a non-negative number.")
        rounded = round_result(0, args.round_places)  # validates --round
        rates, date = fetch_rates(source)
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}")
        return 1

    date_short = date.split(",")[0].strip() if date else ""
    # date looks like "Wed, 11 Nov 2026 00:02:32 +0000" — keep "11 Nov 2026"
    if date_short and len(date.split()) >= 4:
        date_short = " ".join(date.split()[1:4])
    try:
        results = convert_many(args.amount, source, targets, rates)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1
    for code in targets:
        rate = rate_between(rates, source, code)
        result = round_result(results[code], args.round_places)
        if args.rate_only:
            print(f"1 {source} = {rate:,.4f} {code} (rates {date_short})")
        else:
            print(
                format_conversion(
                    args.amount, source, result, code, rate, date_short
                )
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
