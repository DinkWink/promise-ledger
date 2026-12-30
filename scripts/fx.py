"""Average exchange rate to US dollars over a company's fiscal year.
Source: European Central Bank daily reference rates. Usage: fx.py --update | fx.py JPY 2026-03-31"""
import csv, sys, io, datetime as dt, requests, statistics
CUR = "USD GBP JPY CHF SEK DKK NOK CNY HKD KRW BRL MXN CAD AUD NZD INR SGD THB PLN ZAR TRY".split()
PATH = "work/ecb_daily.csv"
# Currencies the ECB does not cover: official average for calendar 2025, foreign units per US dollar.
FIXED = {"TWD": 31.1663,    # Federal Reserve G.5A annual average, read 2026-12-23
         "RUB": 83.2108}    # Bank of Russia, mean of its 247 daily rates for 2025, read 2026-12-23
def update():
    u = f"https://data-api.ecb.europa.eu/service/data/EXR/D.{'+'.join(CUR)}.EUR.SP00.A?startPeriod=2024-06-01&endPeriod=2026-06-30&format=csvdata"
    r = requests.get(u, headers={"User-Agent": "PromiseLedgerResearch/0.1"}, timeout=40); r.raise_for_status()
    rows = [(x["TIME_PERIOD"], x["CURRENCY"], x["OBS_VALUE"]) for x in csv.DictReader(io.StringIO(r.text)) if x["OBS_VALUE"]]
    csv.writer(open(PATH, "w")).writerows(rows); return len(rows)
def average(cur, fy_end):
    if cur in FIXED:
        assert fy_end[:4] == "2025", "fixed rates cover calendar 2025 only"; return 1 / FIXED[cur], 1, "2025-01-01"
    end = dt.date.fromisoformat(fy_end); start = (end.replace(day=1) - dt.timedelta(days=1))
    y, m = end.year - (1 if end.month <= 12 else 0), end.month
    start = (dt.date(y, m, 1) + dt.timedelta(days=32)).replace(day=1) if end.day >= 25 else dt.date(end.year - 1, end.month, end.day) + dt.timedelta(days=1)
    day = {}
    for d, c, v in csv.reader(open(PATH)): 
        if start.isoformat() <= d <= fy_end: day.setdefault(d, {})[c] = float(v)
    if cur == "USD": return 1.0, 0, start.isoformat()
    vals = [x["USD"] / (1 if cur == "EUR" else x[cur]) for x in day.values() if "USD" in x and (cur == "EUR" or cur in x)]
    return statistics.mean(vals), len(vals), start.isoformat()
if __name__ == "__main__":
    if sys.argv[1] == "--update": print(update(), "daily rates saved")
    else: print(average(sys.argv[1], sys.argv[2]))
