#!/usr/bin/env python3
"""Baja velas de 15 minutos (Bitcoin, McDonald's, Monster) y cierres diarios de Yahoo Finance
y escribe intraday.json, que usa registro.html."""
import json, sys, time, urllib.request, datetime as dt

SYMBOLS = {"btc": "BTC-USD", "mcd": "MCD", "mnst": "MNST"}
STOCKS = ("mcd", "mnst")
DAYS = 45
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
           "Accept": "application/json"}

def get(symbol, interval, p1, p2, prepost):
    last = None
    for host in ("query1", "query2"):
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}"
               f"?period1={p1}&period2={p2}&interval={interval}&includePrePost={'true' if prepost else 'false'}")
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=25) as r:
                    return json.load(r)
            except Exception as e:
                last = e
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{symbol}: {last}")

def pairs(payload, field):
    res = payload["chart"]["result"][0]
    ts = res.get("timestamp") or []
    vals = res["indicators"]["quote"][0][field]
    out = []
    for t, v in zip(ts, vals):
        if v is not None:
            out.append([int(t), round(float(v), 2)])
    return out

def daily(payload):
    out = []
    for t, v in pairs(payload, "close"):
        d = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d")
        out.append([d, v])
    return out

def main():
    now = int(time.time())
    p1 = now - DAYS * 86400
    out = {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "step": 900, "series": {}, "daily": {}}
    try:
        old = json.load(open("intraday.json", encoding="utf-8"))
    except Exception:
        old = {"series": {}, "daily": {}}
    failed = []
    for key, sym in SYMBOLS.items():
        try:
            out["series"][key] = pairs(get(sym, "15m", p1, now, key in STOCKS), "open")
            if key in STOCKS:
                out["daily"][key] = daily(get(sym, "1d", now - 120 * 86400, now, False))
            if len(out["series"][key]) < 50:
                raise RuntimeError("pocos datos")
        except Exception as e:
            print("ERROR", key, e, file=sys.stderr)
            failed.append(key)
            if key in old.get("series", {}):
                out["series"][key] = old["series"][key]
            if key in old.get("daily", {}):
                out["daily"][key] = old["daily"][key]
    if len(failed) == len(SYMBOLS):
        sys.exit("No se pudo actualizar ningun activo")
    json.dump(out, open("intraday.json", "w", encoding="utf-8"), separators=(",", ":"))
    print("OK", {k: len(v) for k, v in out["series"].items()}, "fallos:", failed)

if __name__ == "__main__":
    main()
