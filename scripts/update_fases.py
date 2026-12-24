#!/usr/bin/env python3
"""Guarda el historial largo de unos 35 activos (indices, acciones, oro, divisas, Bitcoin) en historial-fases.json
para la pagina "Fases del mercado". Velas semanales (todo el historial disponible) y diarias (ultimos ~6 anos).
Fuente: Yahoo Finance. Si un activo falla, se conserva lo que ya habia guardado."""
import json, os, sys, time, urllib.request, datetime as dt

FILE = "historial-fases.json"
HOSTS = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json,text/plain,*/*", "Accept-Language": "en-US,en;q=0.9"}
WAITS = [0, 5, 15]

# clave: (simbolo Yahoo, nombre, grupo)
ASSETS = {
    "IBEX": ("^IBEX", "IBEX 35", "Indices"), "DAX": ("^GDAXI", "DAX 40", "Indices"), "CAC": ("^FCHI", "CAC 40", "Indices"),
    "SX5E": ("^STOXX50E", "Euro Stoxx 50", "Indices"), "FTSE": ("^FTSE", "FTSE 100", "Indices"),
    "SPX": ("^GSPC", "S&P 500", "Indices"), "NDX": ("^NDX", "Nasdaq 100", "Indices"), "DJI": ("^DJI", "Dow Jones", "Indices"),
    "N225": ("^N225", "Nikkei 225", "Indices"), "HSI": ("^HSI", "Hang Seng", "Indices"),
    "GOLD": ("GC=F", "Oro", "Materias primas"), "SILVER": ("SI=F", "Plata", "Materias primas"), "OIL": ("CL=F", "Petroleo WTI", "Materias primas"),
    "EURUSD": ("EURUSD=X", "EUR/USD", "Divisas"), "USDJPY": ("JPY=X", "USD/JPY", "Divisas"), "GBPUSD": ("GBPUSD=X", "GBP/USD", "Divisas"),
    "BTC": ("BTC-USD", "Bitcoin", "Cripto"),
    "SAN": ("SAN.MC", "Santander", "Acciones Espana"), "BBVA": ("BBVA.MC", "BBVA", "Acciones Espana"), "TEF": ("TEF.MC", "Telefonica", "Acciones Espana"),
    "ITX": ("ITX.MC", "Inditex", "Acciones Espana"), "IBE": ("IBE.MC", "Iberdrola", "Acciones Espana"), "REP": ("REP.MC", "Repsol", "Acciones Espana"),
    "AAPL": ("AAPL", "Apple", "Acciones EE. UU."), "MSFT": ("MSFT", "Microsoft", "Acciones EE. UU."), "NVDA": ("NVDA", "Nvidia", "Acciones EE. UU."),
    "TSLA": ("TSLA", "Tesla", "Acciones EE. UU."), "AMZN": ("AMZN", "Amazon", "Acciones EE. UU."), "KO": ("KO", "Coca-Cola", "Acciones EE. UU."),
    "MCD": ("MCD", "McDonald's", "Acciones EE. UU."), "JPM": ("JPM", "JPMorgan", "Acciones EE. UU."), "XOM": ("XOM", "Exxon Mobil", "Acciones EE. UU."),
    "PFE": ("PFE", "Pfizer", "Acciones EE. UU."), "WMT": ("WMT", "Walmart", "Acciones EE. UU."), "INTC": ("INTC", "Intel", "Acciones EE. UU."),
}


def http_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def parse(j):
    res = j["chart"]["result"][0]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(ts):
        try:
            o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
            v = (q.get("volume") or [0] * len(ts))[i] or 0
        except (IndexError, KeyError):
            continue
        if None in (o, h, l, c):
            continue
        d = dt.datetime.fromtimestamp(int(t), dt.timezone.utc).strftime("%Y-%m-%d")
        dec = 2 if c > 20 else 5 if c < 5 else 3
        out.append([d, round(float(o), dec), round(float(h), dec), round(float(l), dec), round(float(c), dec), int(v)])
    # quita duplicados de fecha (Yahoo a veces repite la ultima vela)
    seen, res2 = set(), []
    for b in out:
        if b[0] in seen:
            res2[-1] = b
        else:
            seen.add(b[0]); res2.append(b)
    return res2


def fetch(sym, interval, rng):
    last = None
    s = sym.replace("^", "%5E")
    for wait in WAITS:
        if wait:
            time.sleep(wait)
        for host in HOSTS:
            url = f"https://{host}/v8/finance/chart/{s}?range={rng}&interval={interval}&includePrePost=false"
            try:
                bars = parse(http_json(url))
                if bars:
                    return bars
                last = "sin datos"
            except Exception as e:
                last = e
    raise RuntimeError(f"{sym} {interval}/{rng}: {last}")


def main():
    data = {"tickers": {}}
    if os.path.exists(FILE):
        try:
            data = json.load(open(FILE, encoding="utf-8"))
        except Exception as e:
            print("No se pudo leer el archivo anterior:", e, file=sys.stderr)
    data.setdefault("tickers", {})
    ok = 0
    for key, (sym, name, grp) in ASSETS.items():
        t = data["tickers"].setdefault(key, {})
        t["name"], t["grp"] = name, grp
        try:
            t["w"] = fetch(sym, "1wk", "max")
            t["d"] = fetch(sym, "1d", "6y")
            ok += 1
            print(f"{key}: {len(t['w'])} semanales, {len(t['d'])} diarias")
        except Exception as e:
            print("Fallo:", e, file=sys.stderr)
        time.sleep(0.6)
    data["tickers"] = {k: v for k, v in data["tickers"].items() if v.get("w") or v.get("d")}
    if not ok:
        print("No se pudo guardar nada nuevo.", file=sys.stderr)
        sys.exit(0 if os.path.exists(FILE) else 1)
    data["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data["src"] = "Yahoo Finance"
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, FILE)
    print(f"Guardado: {len(data['tickers'])} activos ({os.path.getsize(FILE)//1024} KB).")


if __name__ == "__main__":
    main()
