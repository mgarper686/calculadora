#!/usr/bin/env python3
"""Guarda el historial de Bitcoin en velas de 15 minutos (apertura, maximo, minimo, cierre y volumen en BTC)
en historial-btc.json, sin borrar lo anterior. Fuente: Coinbase; respaldo: Kraken."""
import json, sys, time, urllib.request, urllib.error, datetime as dt

FILE = "historial-btc.json"
STEP = 900
BACKFILL_DAYS = 120          # solo la primera vez
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; historial-bot)", "Accept": "application/json"}


def http_json(url):
    last = None
    for wait in (0, 5, 15, 40):
        if wait:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            last = e
    raise RuntimeError(f"{url}: {last}")


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def coinbase(p1, p2):
    out, t = {}, p1
    while t < p2:
        end = min(t + 300 * STEP, p2)
        rows = http_json(f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity={STEP}&start={iso(t)}&end={iso(end)}")
        for x in rows:  # [time, low, high, open, close, volume]
            out[int(x[0])] = [int(x[0]), round(x[3], 2), round(x[2], 2), round(x[1], 2), round(x[4], 2), round(float(x[5]), 4)]
        t = end
        time.sleep(0.4)
    return out


def kraken(p1):
    out = {}
    data = http_json(f"https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=15&since={p1}")
    if data.get("error"):
        raise RuntimeError(f"kraken: {data['error']}")
    res = data["result"]
    key = next(k for k in res if k != "last")
    for x in res[key]:  # [time, open, high, low, close, ...]
        out[int(x[0])] = [int(x[0]), round(float(x[1]), 2), round(float(x[2]), 2), round(float(x[3]), 2), round(float(x[4]), 2), round(float(x[6]), 4)]
    return out


def main():
    now = int(time.time())
    try:
        old = json.load(open(FILE, encoding="utf-8"))["candles"]
    except Exception:
        old = []
    have = {c[0]: c for c in old}
    p1 = (max(have) - 2 * 3600) if have else now - BACKFILL_DAYS * 86400
    # velas guardadas antes sin volumen: se vuelven a bajar para completarlas
    sinvol = [t for t, c in have.items() if len(c) < 6]
    if sinvol:
        p1 = max(min(sinvol), now - BACKFILL_DAYS * 86400)
    p1 = (p1 // STEP) * STEP
    try:
        new = coinbase(p1, now)
        src = "Coinbase"
    except Exception as e:
        print("Coinbase fallo:", e, file=sys.stderr)
        try:
            new = kraken(p1)
            src = "Kraken"
        except Exception as e2:
            sys.exit(f"No se pudo actualizar: {e2}")
    for t, c in new.items():
        if t + STEP <= now:          # solo velas ya cerradas
            have[t] = c
    out = [have[t] for t in sorted(have)]
    json.dump({"updated": iso(now), "step": STEP, "source": src, "candles": out},
              open(FILE, "w", encoding="utf-8"), separators=(",", ":"))
    print("OK", len(out), "velas, desde", iso(out[0][0]), "hasta", iso(out[-1][0]), "fuente", src)


if __name__ == "__main__":
    main()
