#!/usr/bin/env python3
"""Descarga los ultimos cierres diarios y escribe prices.json.
Fuente principal: Yahoo Finance. Si Yahoo da 429 (demasiadas peticiones):
  - Bitcoin: Coinbase.   - Tesla y Nvidia: Stooq.
Si un activo falla del todo, se conserva su dato anterior."""
import csv, io, json, sys, time, random, urllib.request, urllib.error, datetime as dt

SYMBOLS = {"tsla": "TSLA", "nvda": "NVDA", "btc": "BTC-USD"}
STOOQ = {"tsla": "tsla.us", "nvda": "nvda.us"}
KEEP = 15
WAITS = [6, 15, 30, 60]
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json,text/plain,*/*", "Accept-Language": "en-US,en;q=0.9"}


def http_text(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def http_json(url):
    return json.loads(http_text(url))


def fetch(symbol):
    last = None
    for i, wait in enumerate(WAITS):
        host = ("query1", "query2")[i % 2]
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?range=1mo&interval=1d"
        try:
            return http_json(url)
        except urllib.error.HTTPError as e:
            last = e
            ra = e.headers.get("Retry-After") if e.headers else None
            delay = int(ra) if ra and ra.isdigit() else wait
        except Exception as e:
            last = e
            delay = wait
        print(f"  reintento {symbol} ({last}) en {delay}s", file=sys.stderr)
        time.sleep(delay + random.uniform(0, 3))
    raise RuntimeError(f"{symbol}: {last}")


def parse(payload):
    res = payload["chart"]["result"][0]
    meta = res["meta"]
    ts = res.get("timestamp") or []
    closes = res["indicators"]["quote"][0]["close"]
    rows = []
    for t, c in zip(ts, closes):
        if c is None:
            continue
        d = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d")
        rows.append([d, round(float(c), 2)])
    live = meta.get("regularMarketPrice")
    mt = meta.get("regularMarketTime")
    if live is not None and mt is not None:
        d = dt.datetime.fromtimestamp(mt, dt.timezone.utc).strftime("%Y-%m-%d")
        live = round(float(live), 2)
        if rows and rows[-1][0] == d:
            rows[-1][1] = live
        elif not rows or rows[-1][0] < d:
            rows.append([d, live])
    if len(rows) < 5:
        raise RuntimeError("pocos datos")
    return rows[-KEEP:]


def coinbase_btc():
    now = int(time.time())
    s = dt.datetime.fromtimestamp(now - 30 * 86400, dt.timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
    e = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = http_json(f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400&start={s}&end={e}")
    rows = sorted([dt.datetime.fromtimestamp(x[0], dt.timezone.utc).strftime("%Y-%m-%d"), round(float(x[4]), 2)] for x in data)
    if len(rows) < 5:
        raise RuntimeError("coinbase: pocos datos")
    return rows[-KEEP:]


def stooq(code):
    txt = http_text(f"https://stooq.com/q/d/l/?s={code}&i=d")
    rows = []
    for r in csv.DictReader(io.StringIO(txt)):
        try:
            rows.append([r["Date"], round(float(r["Close"]), 2)])
        except Exception:
            pass
    if len(rows) < 5:
        raise RuntimeError("stooq: pocos datos")
    return rows[-KEEP:]


def get_asset(key, sym):
    try:
        return parse(fetch(sym))
    except Exception as e:
        print("Yahoo fallo para", key, "->", e, file=sys.stderr)
    if key == "btc":
        return coinbase_btc()
    return stooq(STOOQ[key])


def main():
    out = {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "Yahoo Finance", "assets": {}}
    failed = []
    try:
        old = json.load(open("prices.json", encoding="utf-8"))
    except Exception:
        old = {"assets": {}}
    for n, (key, sym) in enumerate(SYMBOLS.items()):
        if n:
            time.sleep(random.uniform(3, 6))
        try:
            out["assets"][key] = {"closes": get_asset(key, sym)}
        except Exception as e:
            print("ERROR", key, e, file=sys.stderr)
            failed.append(key)
            if key in old.get("assets", {}):
                out["assets"][key] = old["assets"][key]
    if len(failed) == len(SYMBOLS):
        sys.exit("No se pudo actualizar ningun activo")
    json.dump(out, open("prices.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("OK", {k: v["closes"][-1] for k, v in out["assets"].items()}, "fallos:", failed)


if __name__ == "__main__":
    main()
