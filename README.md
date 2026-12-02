# Currency Converter — Day 8

Convert an amount from one currency to another using live exchange
rates from a free, no-key API — no signup, no API key, no paid plan.
PKR is included, so USD → PKR works out of the box.

## Features

- Convert any amount between 160+ currencies (USD, PKR, EUR, GBP, INR, …)
- Live rates from the ExchangeRate-API open endpoint
  (`https://open.er-api.com/v6/latest/USD`)
- Convert to several currencies at once with `--to`
- `--rate-only` shows just the exchange rate
- `--list USD` lists every supported currency code
- Safe input handling: bad currency codes, negative amounts and
  network failures are rejected with a clear error, never a crash

## How to run

Requires Python 3.8+ and the `requests` library:

```bash
pip install -r requirements.txt
python currency_converter.py 100 USD PKR
```

```
100.00 USD = 27,695.17 PKR (1 USD = 276.9517 PKR, rates 11 Nov 2026)
```

**Useful options:**

```bash
python currency_converter.py 50 EUR USD
python currency_converter.py 100 USD PKR --to EUR --to GBP
python currency_converter.py 100 USD PKR --rate-only
python currency_converter.py 1000 USD PKR --round 0
python currency_converter.py --list USD
```

## Run the tests

Tests never touch the network — live rates are replaced with a fake
fetcher:

```bash
pip install -r requirements.txt
python -m unittest test_currency_converter -v
```

## What you learn

- **APIs** — calling a real JSON API with `requests`
- **JSON** — reading rates out of a nested API response
- **Error handling** — network failures, bad responses and unknown
  currencies, all handled gracefully
- **Cross rates** — converting EUR → PKR through the USD base rates
- **Unit testing** — faking the network so tests stay fast and reliable

## Project structure

```
currency_converter.py       # the app (rates fetch + conversion + CLI)
test_currency_converter.py  # 31 unit tests
requirements.txt            # requests — the only dependency
README.md                   # this file
.gitignore                  # keeps Python cache and venv out of the repo
```

Part of the [Daily AI & CS Mini Projects](https://github.com/imran-shar) series — Day 8 of 30, beginner level.
