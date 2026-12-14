#!/usr/bin/env python3
"""Guarda las velas del S&P 500 (indice ^GSPC) de 1 hora (unos 2 anos) y de 15 minutos (se acumulan hasta 150 dias)
en historial-sp500.json, para compararlas con las velas de Bitcoin de 15:30 a 16:30 (hora de Espana).
Fuente: Yahoo Finance. Nunca borra datos viejos: junta lo nuevo con lo que ya habia."""
import json, os, sys, time, urllib.request, urllib.error, datetime as dt

FILE = "historial-sp500.json"
SYMBOL = "%5EGSPC"
KEEP_1H_DAYS = 800
KEEP_15M_DAYS = 150
WAITS = [0, 6, 15, 40]
HOSTS = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json,text/plain,*/*", "Accept-Language": "en-US,en;q=0.9"}


def http_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def parse(j):
    """Yahoo v8 chart -> lista de [t, o, h, l, c] (solo velas completas de datos)."""
    res = j["chart"]["result"][0]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(ts):
        try:
            o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        except (IndexError, KeyError):
            continue
        if None in (o, h, l, c):
            continue
        out.append([int(t), round(float(o), 2), round(float(h), 2), round(float(l), 2), round(float(c), 2)])
    return out


def fetch(interval, rng):
    last = None
    for wait in WAITS:
        if wait:
            time.sleep(wait)
        for host in HOSTS:
            url = f"https://{host}/v8/finance/chart/{SYMBOL}?range={rng}&interval={interval}&includePrePost=false"
            try:
                bars = parse(http_json(url))
                if bars:
                    return bars
                last = "sin datos"
            except Exception as e:  # 429, red, formato
                last = e
    raise RuntimeError(f"{interval}/{rng}: {last}")


def merge(old, new, keep_days):
    m = {b[0]: b for b in old}
    for b in new:
        m[b[0]] = b
    out = [m[k] for k in sorted(m)]
    if out:
        lim = out[-1][0] - keep_days * 86400
        out = [b for b in out if b[0] >= lim]
    return out


def main():
    data = {"h1": [], "m15": []}
    if os.path.exists(FILE):
        try:
            data.update(json.load(open(FILE, encoding="utf-8")))
        except Exception as e:
            print("No se pudo leer el archivo anterior:", e, file=sys.stderr)
    first_h = not data["h1"]
    first_m = not data["m15"]
    ok = False
    try:
        data["h1"] = merge(data["h1"], fetch("1h", "2y" if first_h else "1mo"), KEEP_1H_DAYS)
        ok = True
    except Exception as e:
        print("Fallo en velas de 1 hora:", e, file=sys.stderr)
    try:
        data["m15"] = merge(data["m15"], fetch("15m", "60d" if first_m else "5d"), KEEP_15M_DAYS)
        ok = True
    except Exception as e:
        print("Fallo en velas de 15 minutos:", e, file=sys.stderr)
    if not ok:
        print("No se pudo guardar nada nuevo.", file=sys.stderr)
        sys.exit(0 if os.path.exists(FILE) else 1)
    data["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data["src"] = "Yahoo Finance ^GSPC"
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, FILE)
    print(f"Guardado: {len(data['h1'])} velas de 1 h y {len(data['m15'])} de 15 min.")


if __name__ == "__main__":
    main()
