#!/usr/bin/env python3
"""Guarda velas DIARIAS (fecha, apertura, maximo, minimo, cierre, volumen) de unas cuantas acciones
en acciones.json. Fuente: Yahoo Finance; si da 429, Stooq (acciones) o Coinbase (Bitcoin).
Nunca borra datos viejos: junta lo nuevo con lo que ya habia. Si un valor falla, se queda como estaba."""
import csv, io, json, os, sys, time, urllib.request, urllib.error, datetime as dt

FILE = "acciones.json"
TICKERS = {  # clave: (nombre, simbolo Yahoo, simbolo Stooq)
    "MCD":  ("McDonald's", "MCD", "mcd.us"),
    "KO":   ("Coca-Cola", "KO", "ko.us"),
    "PG":   ("Procter & Gamble", "PG", "pg.us"),
    "JNJ":  ("Johnson & Johnson (salud)", "JNJ", "jnj.us"),
    "PFE":  ("Pfizer (farma)", "PFE", "pfe.us"),
    "WMT":  ("Walmart", "WMT", "wmt.us"),
    "BTI":  ("British American Tobacco (tabaco)", "BTI", "bti.us"),
    "HIMS": ("Hims & Hers Health", "HIMS", "hims.us"),
    "VNQ":  ("Vanguard Real Estate ETF", "VNQ", "vnq.us"),
    "NVDA": ("Nvidia", "NVDA", "nvda.us"),
    "TSLA": ("Tesla", "TSLA", "tsla.us"),
    "AAPL": ("Apple", "AAPL", "aapl.us"),
    "MSFT": ("Microsoft", "MSFT", "msft.us"),
    "AMZN": ("Amazon", "AMZN", "amzn.us"),
    "ORCL": ("Oracle", "ORCL", "orcl.us"),
    "SMCI": ("Super Micro Computer", "SMCI", "smci.us"),
    "GLD":  ("Oro (ETF GLD)", "GLD", "gld.us"),
    "XOM":  ("Exxon Mobil (energía)", "XOM", "xom.us"),
    "JPM":  ("JPMorgan (banca)", "JPM", "jpm.us"),
    "SLV":  ("Plata (ETF SLV)", "SLV", "slv.us"),
    "SPY":  ("S&P 500 (ETF SPY)", "SPY", "spy.us"),
    "XBI":  ("Biotecnología (ETF XBI)", "XBI", "xbi.us"),
    "BTC":  ("Bitcoin (referencia)", "BTC-USD", None),
}
EXTRA = {  # rastreador: otras acciones para ver donde funciona el metodo (se guardan 2 anos)
    "META":  ("Meta", "META", "meta.us"), "GOOGL": ("Alphabet (Google)", "GOOGL", "googl.us"),
    "AVGO":  ("Broadcom", "AVGO", "avgo.us"), "AMD": ("AMD", "AMD", "amd.us"),
    "NFLX":  ("Netflix", "NFLX", "nflx.us"), "CRWD": ("CrowdStrike (ciberseguridad)", "CRWD", "crwd.us"),
    "PANW":  ("Palo Alto (ciberseguridad)", "PANW", "panw.us"), "PLTR": ("Palantir", "PLTR", "pltr.us"),
    "MU":    ("Micron", "MU", "mu.us"), "INTC": ("Intel", "INTC", "intc.us"),
    "DIS":   ("Disney", "DIS", "dis.us"), "COST": ("Costco", "COST", "cost.us"),
    "PEP":   ("PepsiCo", "PEP", "pep.us"), "MRK": ("Merck", "MRK", "mrk.us"),
    "LLY":   ("Eli Lilly", "LLY", "lly.us"), "UNH": ("UnitedHealth", "UNH", "unh.us"),
    "ABBV":  ("AbbVie", "ABBV", "abbv.us"), "HD": ("Home Depot", "HD", "hd.us"),
    "V":     ("Visa", "V", "v.us"), "BRK-B": ("Berkshire Hathaway", "BRK-B", "brk-b.us"),
    "GS":    ("Goldman Sachs", "GS", "gs.us"), "BAC": ("Bank of America", "BAC", "bac.us"),
    "CVX":   ("Chevron", "CVX", "cvx.us"), "CAT": ("Caterpillar", "CAT", "cat.us"),
    "BA":    ("Boeing", "BA", "ba.us"), "NEM": ("Newmont (oro)", "NEM", "nem.us"),
    "FCX":   ("Freeport (cobre)", "FCX", "fcx.us"), "QQQ": ("Nasdaq 100 (ETF QQQ)", "QQQ", "qqq.us"),
    "TLT":   ("Bonos EEUU largo plazo (ETF TLT)", "TLT", "tlt.us"), "IWM": ("Small caps (ETF IWM)", "IWM", "iwm.us"),
}
NUEVOS = {  # estrategias de Cava (pagina estrategias-cava.html): indices, acciones de España, divisas y criptos
    "DAX":    ("DAX 40 (Alemania)", "^GDAXI", "^dax"), "IBEX": ("IBEX 35 (España)", "^IBEX", None),
    "TEF":    ("Telefónica", "TEF.MC", None), "BBVA": ("BBVA", "BBVA.MC", None), "SAN": ("Santander", "SAN.MC", None),
    "DXY":    ("Índice dólar (DXY)", "DX-Y.NYB", None),
    "EURUSD": ("Euro / Dólar", "EURUSD=X", "eurusd"), "GBPUSD": ("Libra / Dólar", "GBPUSD=X", "gbpusd"), "USDJPY": ("Dólar / Yen", "JPY=X", "usdjpy"),
    "ETH":    ("Ethereum", "ETH-USD", None), "SOL": ("Solana", "SOL-USD", None),
}
COINBASE = {"BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD"}  # respaldo para criptos
KEEP_BARS = 1000
NUEVOS_GRP = {"DAX": "Índices", "IBEX": "Índices", "TEF": "Acciones España", "BBVA": "Acciones España", "SAN": "Acciones España",
              "DXY": "Divisas", "EURUSD": "Divisas", "GBPUSD": "Divisas", "USDJPY": "Divisas", "ETH": "Criptos", "SOL": "Criptos"}
KEEP_EXTRA = 640
WAITS = [6, 15, 30, 60]
LIVE = os.environ.get("LIVE") == "1"   # modo en vivo: solo las 20 principales, rango corto (incluye la vela de hoy en formacion)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json,text/plain,*/*", "Accept-Language": "en-US,en;q=0.9"}


def http_text(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def http_json(url):
    return json.loads(http_text(url))


def yahoo(sym, rng="3y"):
    last = None
    for i, wait in enumerate(WAITS):
        host = ("query1", "query2")[i % 2]
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d"
        try:
            j = http_json(url)
            res = j["chart"]["result"][0]
            off = res["meta"].get("gmtoffset", 0)
            q = res["indicators"]["quote"][0]
            out = {}
            for k, t in enumerate(res["timestamp"]):
                o, h, l, c, v = q["open"][k], q["high"][k], q["low"][k], q["close"][k], q["volume"][k]
                if None in (o, h, l, c):
                    continue
                d = dt.datetime.fromtimestamp(t + off, dt.timezone.utc).strftime("%Y-%m-%d")
                out[d] = [d, round(o, 4), round(h, 4), round(l, 4), round(c, 4), int(v or 0)]
            if len(out) > (2 if rng != "3y" else 50):
                return out
            raise ValueError("pocas velas")
        except urllib.error.HTTPError as e:
            last = e
            ra = e.headers.get("Retry-After") if e.headers else None
            delay = int(ra) if ra and ra.isdigit() else wait
        except Exception as e:
            last = e
            delay = wait
        print(f"  reintento {sym} ({last}) en {delay}s", file=sys.stderr)
        time.sleep(delay)
    raise RuntimeError(f"Yahoo fallo para {sym}: {last}")


def stooq(sym):
    txt = http_text(f"https://stooq.com/q/d/l/?s={sym}&i=d")
    out = {}
    for r in csv.DictReader(io.StringIO(txt)):
        try:
            d = r["Date"]
            out[d] = [d, float(r["Open"]), float(r["High"]), float(r["Low"]), float(r["Close"]), int(float(r.get("Volume") or 0))]
        except Exception:
            continue
    if len(out) < 50:
        raise RuntimeError("Stooq sin datos")
    return out


def coinbase_daily(product="BTC-USD"):
    end = int(time.time())
    out = {}
    for _ in range(5):
        start = end - 290 * 86400
        iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = http_json(f"https://api.exchange.coinbase.com/products/{product}/candles?granularity=86400&start={iso(start)}&end={iso(end)}")
        for t, low, high, op, cl, vol in rows:
            d = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d")
            out[d] = [d, op, high, low, cl, round(vol, 2)]
        end = start
        time.sleep(1)
    return out


def main():
    try:
        old = json.load(open(FILE, encoding="utf-8"))
    except Exception:
        old = {}
    tick = old.get("tickers", {})
    fails = []
    todo = [(k, v, False) for k, v in TICKERS.items()]
    if not LIVE:
        todo += [(k, v, True) for k, v in EXTRA.items()]
        todo += [(k, v, "nuevo") for k, v in NUEVOS.items()]
    for key, (name, ysym, ssym), flag in todo:
        extra = flag is True
        new, src = None, None
        try:
            new, src = yahoo(ysym, "5d" if LIVE and tick.get(key, {}).get("bars") else "3y"), "Yahoo"
        except Exception as e:
            print(e, file=sys.stderr)
            try:
                if key in COINBASE:
                    new, src = coinbase_daily(COINBASE[key]), "Coinbase"
                elif ssym:
                    new, src = stooq(ssym), "Stooq"
                else:
                    raise RuntimeError("sin respaldo para " + key)
            except Exception as e2:
                print(f"  {key}: tambien fallo el respaldo: {e2}", file=sys.stderr)
                fails.append(key)
        bars = {b[0]: b for b in tick.get(key, {}).get("bars", [])}
        if new:
            bars.update(new)
        if bars:
            ordered = [bars[d] for d in sorted(bars)][-(KEEP_EXTRA if extra else KEEP_BARS):]
            tick[key] = {"name": name, "src": src or tick.get(key, {}).get("src", ""), "bars": ordered}
            if flag == "nuevo":
                tick[key]["grp"] = NUEVOS_GRP[key]
            if extra:
                tick[key]["extra"] = True
        time.sleep(1 if LIVE else 2)
    # --- comprobar datos desactualizados: si una accion (no cripto/divisa) acaba antes que el resto, reintentar con Stooq ---
    lasts = {k: v["bars"][-1][0] for k, v in tick.items() if v.get("bars")}
    if lasts:
        ref = max(set(lasts.values()), key=list(lasts.values()).count)  # fecha de ultima vela mas habitual
        ref = max(ref, sorted(lasts.values())[len(lasts) // 2])
        stale = [k for k, d in lasts.items() if d < ref and k not in COINBASE and k in {**TICKERS, **EXTRA}]
        for k in stale:
            ssym = {**TICKERS, **EXTRA}[k][2]
            try:
                extra_bars = stooq(ssym)
                cur = {b[0]: b for b in tick[k]["bars"]}
                cur.update({d: b for d, b in extra_bars.items() if d > lasts[k]})
                tick[k]["bars"] = [cur[d] for d in sorted(cur)][-(KEEP_EXTRA if tick[k].get("extra") else KEEP_BARS):]
                print(f"  {k}: estaba en {lasts[k]}, tras Stooq {tick[k]['bars'][-1][0]}")
            except Exception as e:
                print(f"  {k}: desactualizada ({lasts[k]} < {ref}) y Stooq fallo: {e}", file=sys.stderr)
            if tick[k]["bars"][-1][0] < ref:
                tick[k]["stale"] = ref
            else:
                tick[k].pop("stale", None)
    if not tick:
        sys.exit("No se pudo bajar ninguna accion")
    json.dump({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "live": LIVE, "tickers": tick},
              open(FILE, "w", encoding="utf-8"), separators=(",", ":"))
    print("OK", {k: len(v["bars"]) for k, v in tick.items()}, "fallos:", fails)


if __name__ == "__main__":
    main()
