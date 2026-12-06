"""Shared currency engine used by BOTH the website and the desktop app.

Original converter by Dipanshu Vasant, upgraded.
No API keys are needed.
  Latest rates : open.er-api.com (backup: api.exchangerate-api.com), updated daily
  History      : api.frankfurter.dev (central bank reference rates)
"""
import math
import re
import threading
import time
from datetime import date, timedelta

import requests

LATEST_URLS = (
    "https://open.er-api.com/v6/latest/USD",
    "https://api.exchangerate-api.com/v4/latest/USD",  # the API your first version used
)
HISTORY_URL = "https://api.frankfurter.dev/v2/rates"
RANGES = {"1W": 7, "1M": 30, "3M": 91, "1Y": 365, "5Y": 1826}
CACHE_SECONDS = 60 * 60
RETRY_SECONDS = 60
MAX_AMOUNT = 1e15

NAMES = {
    "AED": "UAE dirham", "AUD": "Australian dollar", "BDT": "Bangladeshi taka",
    "BRL": "Brazilian real", "CAD": "Canadian dollar", "CHF": "Swiss franc",
    "CNY": "Chinese yuan", "DKK": "Danish krone", "EGP": "Egyptian pound",
    "EUR": "Euro", "GBP": "British pound", "HKD": "Hong Kong dollar",
    "IDR": "Indonesian rupiah", "INR": "Indian rupee", "JPY": "Japanese yen",
    "KES": "Kenyan shilling", "KRW": "South Korean won", "LKR": "Sri Lankan rupee",
    "MXN": "Mexican peso", "MYR": "Malaysian ringgit", "NGN": "Nigerian naira",
    "NOK": "Norwegian krone", "NPR": "Nepalese rupee", "NZD": "New Zealand dollar",
    "PHP": "Philippine peso", "PKR": "Pakistani rupee", "PLN": "Polish zloty",
    "SAR": "Saudi riyal", "SEK": "Swedish krona", "SGD": "Singapore dollar",
    "THB": "Thai baht", "TRY": "Turkish lira", "USD": "US dollar",
    "ZAR": "South African rand",
}


class ConverterError(Exception):
    """A problem with a message that is safe to show to the user."""


class BadInput(ConverterError):
    pass


class ServiceDown(ConverterError):
    pass


def parse_amount(text):
    """Accepts '1500', '1,500.50' or ' 20 '. Rejects blanks, negatives and words."""
    cleaned = str(text).strip().replace(",", "")
    if not re.fullmatch(r"(\d+(\.\d*)?|\.\d+)", cleaned):
        raise BadInput("Enter an amount using numbers, for example 1,250.50")
    value = float(cleaned)
    if value > MAX_AMOUNT:
        raise BadInput("That amount is too large")
    return value


def format_money(value):
    """Two decimals normally, more for very small values so they don't show as 0.00."""
    if value == 0 or abs(value) >= 1:
        return f"{value:,.2f}"
    return f"{value:.{min(12, 3 - math.floor(math.log10(abs(value))))}f}"


class CurrencyEngine:
    def __init__(self, session=None, clock=time.time):
        self.session = session or requests.Session()
        self.clock = clock
        self._lock = threading.Lock()
        self._latest = None          # (rates, updated_text, fetched_at)
        self._failed_at = None
        self._history = {}

    def _get_json(self, url, **params):
        response = self.session.get(url, params=params or None, timeout=10)
        response.raise_for_status()
        return response.json()

    # ---- latest rates -------------------------------------------------
    def latest(self):
        """Returns (rates against USD, date text, is_stale). Cached for an hour."""
        with self._lock:
            now = self.clock()
            if self._latest and now - self._latest[2] < CACHE_SECONDS:
                return self._latest[0], self._latest[1], False
            if self._failed_at is None or now - self._failed_at >= RETRY_SECONDS:
                for url in LATEST_URLS:
                    try:
                        data = self._get_json(url)
                        rates = {c: float(r) for c, r in data["rates"].items() if float(r) > 0}
                        if "USD" not in rates:
                            continue
                        updated = data.get("date") or " ".join(
                            data.get("time_last_update_utc", "").split()[1:4])
                        self._latest = (rates, updated, now)
                        self._failed_at = None
                        return rates, updated, False
                    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
                        continue
                self._failed_at = now
            if self._latest:          # better an older rate, clearly labelled, than a crash
                return self._latest[0], self._latest[1], True
            raise ServiceDown("Can't reach the exchange rate service. "
                              "Check your connection and try again in a minute.")

    def currencies(self):
        rates = self.latest()[0]
        return [{"code": c, "name": NAMES.get(c, c)} for c in sorted(rates)]

    def _check(self, code, rates):
        code = str(code).strip().upper()
        if code not in rates:
            raise BadInput(f"Unknown currency: {code[:10]}")
        return code

    def convert(self, amount, source, target):
        value = parse_amount(amount)
        rates, updated, stale = self.latest()
        source, target = self._check(source, rates), self._check(target, rates)
        rate = rates[target] / rates[source]
        return {"amount": value, "from": source, "to": target, "rate": rate,
                "result": value * rate, "updated": updated, "stale": stale}

    # ---- history ------------------------------------------------------
    def history(self, source, target, period="1M"):
        """List of {'date', 'rate'} oldest first. Empty if there is no data for the pair."""
        source, target = str(source).upper(), str(target).upper()
        if period not in RANGES:
            raise BadInput("Choose a range: " + ", ".join(RANGES))
        if not all(re.fullmatch(r"[A-Z]{3}", c) for c in (source, target)):
            raise BadInput("Currency codes are three letters")
        if source == target:
            return []
        key = (source, target, period)
        now = self.clock()
        cached = self._history.get(key)
        if cached and now - cached[1] < CACHE_SECONDS:
            return cached[0]
        params = {"base": source, "quotes": target,
                  "from": (date.today() - timedelta(days=RANGES[period])).isoformat()}
        if period == "5Y":
            params["group"] = "week"
        try:
            rows = self._get_json(HISTORY_URL, **params)
            points = sorted(({"date": r["date"], "rate": float(r["rate"])} for r in rows),
                            key=lambda p: p["date"])
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code in (404, 422):
                points = []           # the history source doesn't cover this currency
            else:
                raise ServiceDown("History is unavailable right now. Try again shortly.")
        except (requests.RequestException, ValueError, KeyError, TypeError):
            raise ServiceDown("History is unavailable right now. Try again shortly.")
        if len(self._history) >= 500:
            self._history.clear()
        self._history[key] = (points, now)
        return points
