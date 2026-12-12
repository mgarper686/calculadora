#!/usr/bin/env python3
"""Baja velas de 15 minutos (Bitcoin, McDonald's, Monster) y cierres diarios y escribe intraday.json,
que usa registro.html.  Fuente: Yahoo Finance; para Bitcoin, si Yahoo da 429, usa Kraken."""
import json, sys, time, random, urllib.request, urllib.error, datetime as dt

SYMBOLS = {"btc": "BTC-USD", "mcd": "MCD", "mnst": "MNST"}
STOCKS = ("mcd", "mnst")
DAYS = 45
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json,text/plain,*/*", "Accept-Language": "en-US,en;q=0.9"}
WAITS = [8, 20, 40, 70, 100]          # segundos de espera entre reintentos


def http_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def get(symbol, interval, p1, p2, prepost):
    last = None
    hosts = ("query1", "query2")
    for i, wait in enumerate(WAITS):
        host = hosts[i % 2]
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}"
               f"?period1={p1}&period2={p2}&interval={interval}&includePrePost={'true' if prepost else 'false'}")
        try:
            return http_json(url)
        except urllib.error.HTTPError as e:
            last = e
            ra = e.headers.get("Retry-After") if e.headers else None
            delay = int(ra) if ra and ra.isdigit() else wait
        except Exception as e:
            last = e
            delay = wait
        print(f"  reintento {symbol} {interval} ({last}) en {delay}s", file=sys.stderr)
        time.sleep(delay + random.uniform(0, 4))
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


def btc_kraken(p1):
    """Velas de 15 min de Bitcoin desde Kraken (respaldo)."""
    out, since, guard = [], p1, 0
    while guard < 20:
        guard += 1
        data = http_json(f"https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=15&since={since}")
        if data.get("error"):
            raise RuntimeError(f"kraken: {data['error']}")
        res = data["result"]
        key = next(k for k in res if k != "last")
        rows = res[key]
        for r in rows:
            out.append([int(r[0]), round(float(r[1]), 2)])
        nxt = int(res["last"])
        if not rows or nxt <= since:
            break
        since = nxt
        time.sleep(1.5)
    # la ultima vela es la actual, sin cerrar: la quitamos
    return out[:-1] if out else out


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
    for n, (key, sym) in enumerate(SYMBOLS.items()):
        if n:
            time.sleep(random.uniform(4, 9))
        try:
            try:
                series = pairs(get(sym, "15m", p1, now, key in STOCKS), "open")
            except Exception as e:
                if key != "btc":
                    raise
                print("Yahoo fallo para BTC, uso Kraken:", e, file=sys.stderr)
                series = btc_kraken(p1)
            if len(series) < 50:
                raise RuntimeError("pocos datos")
            out["series"][key] = series
            if key in STOCKS:
                time.sleep(random.uniform(3, 6))
                out["daily"][key] = daily(get(sym, "1d", now - 120 * 86400, now, False))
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
