#!/usr/bin/env python3
"""Descarga los ultimos cierres diarios de Yahoo Finance y escribe prices.json."""
import json, sys, time, urllib.request, datetime as dt

SYMBOLS = {"tsla": "TSLA", "nvda": "NVDA", "btc": "BTC-USD"}
KEEP = 15
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
           "Accept": "application/json"}

def fetch(symbol):
    last = None
    for host in ("query1", "query2"):
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?range=1mo&interval=1d"
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=20) as r:
                    return json.load(r)
            except Exception as e:
                last = e
                time.sleep(2 * (attempt + 1))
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

def main():
    out = {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "Yahoo Finance", "assets": {}}
    failed = []
    try:
        old = json.load(open("prices.json", encoding="utf-8"))
    except Exception:
        old = {"assets": {}}
    for key, sym in SYMBOLS.items():
        try:
            out["assets"][key] = {"closes": parse(fetch(sym))}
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
