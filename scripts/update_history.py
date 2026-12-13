#!/usr/bin/env python3
"""Guarda el historial de Bitcoin en velas de 15 minutos (apertura, maximo, minimo, cierre y volumen en BTC)
en historial-btc.json, sin borrar lo anterior. Fuente: Coinbase; respaldo: Kraken."""
import json, sys, time, urllib.request, urllib.error, datetime as dt
from zoneinfo import ZoneInfo

FILE = "historial-btc.json"
STEP = 900
BACKFILL_DAYS = 120          # solo la primera vez (velas de 15 minutos guardadas)
KEEP_RAW_DAYS = 150          # velas de 15 minutos que se conservan en el archivo
DAYS_BACK = 740              # dias (unos 2 anos) de resumenes diarios
MAD = ZoneInfo("Europe/Madrid")
EXITS = ["17:30", "18:30", "22:00", "01:00"]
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


def mad_epoch(d, hhmm, shift=0):
    y, m, dd = map(int, d.split("-"))
    h, mi = map(int, hhmm.split(":"))
    base = dt.datetime(y, m, dd, h, mi, tzinfo=MAD) + dt.timedelta(days=shift)
    return int(base.timestamp())


def agg(pool, t0, n):
    """Junta n velas de 15 minutos desde t0 en una: [apertura, maximo, minimo, cierre, volumen]."""
    cs = [pool.get(t0 + STEP * i) for i in range(n)]
    if any(c is None for c in cs):
        return None
    v = sum(c[5] if len(c) > 5 else 0 for c in cs)
    return [cs[0][1], max(c[2] for c in cs), min(c[3] for c in cs), cs[-1][4], round(v, 3)]


def build_day(pool, d):
    """Resumen de un dia (hora de Madrid) a partir de velas de 15 min, o None si faltan datos."""
    e = lambda hh, sh=0: mad_epoch(d, hh, sh)
    o = lambda hh, sh=0: (pool.get(e(hh, sh)) or [None, None])[1]
    a0, a1, l0, l1 = o("01:00"), o("08:00"), o("09:00"), o("15:30")
    pre = agg(pool, e("14:30"), 4)
    k = [agg(pool, e("15:30") + STEP * i, 1) for i in range(4)]
    q = [agg(pool, e("16:30") + 1800 * i, 2) for i in range(2)]
    if None in (a0, a1, l0, l1, pre) or any(c is None for c in k):
        return None
    rec = {"a": [a0, a1], "l": [l0, l1], "p": pre, "k": k, "x": {}}
    rec["q"] = [c for c in q if c is not None]
    x = {}
    for hh in EXITS:
        v = o(hh, 1 if hh == "01:00" else 0)
        if v is not None:
            x[hh] = v
    rec["x"] = x
    hs, ls, path = [], [], []
    t = e("16:30")
    while t < e("22:00"):
        c = pool.get(t)
        if c:
            hs.append(c[2]); ls.append(c[3])
            path.append([c[2], c[3]])
        else:
            path.append(None)
        t += STEP
    if hs:
        rec["m"] = [max(hs), min(ls)]
    rec["r"] = path          # maximo y minimo de cada vela de 15 min de 16:30 a 22:00
    rec["e"] = (pool.get(e("16:30")) or [None, None])[1]   # precio a las 16:30
    return rec


def build_days(pool, days, from_day):
    """Recalcula los dias desde from_day (YYYY-MM-DD) hasta hoy y los junta con days."""
    d = dt.date.fromisoformat(from_day)
    today = dt.datetime.now(MAD).date()
    while d <= today:
        if d.weekday() < 5:
            r = build_day(pool, d.isoformat())
            if r:
                days[d.isoformat()] = r
        d += dt.timedelta(days=1)
    return days


def main():
    now = int(time.time())
    try:
        old = json.load(open(FILE, encoding="utf-8"))
    except Exception:
        old = {}
    have = {c[0]: c for c in old.get("candles", [])}
    days = old.get("days", {})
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

    # resumenes diarios de los ultimos ~2 anos (hora de Madrid)
    pool = dict(have)
    if days:
        from_day = (dt.date.fromisoformat(max(days)) - dt.timedelta(days=3)).isoformat()
        sin_ruta = [d for d in days if "r" not in days[d]]
        if sin_ruta:                       # dias guardados antes de existir la ruta: se rehacen
            from_day = min(from_day, min(sin_ruta))
        need_from = mad_epoch(from_day, "00:00", -1)
    else:
        from_day = (dt.datetime.now(MAD).date() - dt.timedelta(days=DAYS_BACK)).isoformat()
        need_from = mad_epoch(from_day, "00:00", -1)
    if min(pool) > need_from:
        try:
            extra = coinbase(need_from // STEP * STEP, min(pool))
            for t, c in extra.items():
                pool.setdefault(t, c)
        except Exception as e:
            print("No se pudo bajar el historial largo:", e, file=sys.stderr)
    days = build_days(pool, days, from_day)

    limit = now - KEEP_RAW_DAYS * 86400
    out = [have[t] for t in sorted(have) if t >= limit]
    json.dump({"updated": iso(now), "step": STEP, "source": src, "candles": out, "days": days},
              open(FILE, "w", encoding="utf-8"), separators=(",", ":"))
    print("OK", len(out), "velas de 15 min,", len(days), "dias resumidos, fuente", src)


if __name__ == "__main__":
    main()
