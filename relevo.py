#!/usr/bin/env python3
"""
Relevo de posiciones de autobuses (FIMOVIT · prueba)

Qué hace
- Cada INTERVALO segundos lee avl.xml de Busmatick para Santo Domingo y Santiago.
- Conserva SOLO en memoria la última lectura (no escribe archivos ni base de datos).
- Quita los datos del conductor y los campos internos; publica solo lo necesario.
- Sirve:   /api/sd.json   /api/stgo.json   y la app (carpeta app/).

Requisitos: Python 3.8+ (solo biblioteca estándar, no instala nada).

Uso
    python relevo.py                     # puerto 8080, intervalo 15 s, sirve la carpeta app/
    python relevo.py --puerto 9000 --intervalo 10
    Variables de entorno equivalentes (útiles en servidores): PUERTO, INTERVALO, URL_SD, URL_STGO

Para publicar con https:// ponga este servicio detrás del servidor web institucional
(IIS, Nginx o Apache como proxy inverso con certificado) y en index.html use FUENTE: 'relevo'.
"""
import argparse, json, os, threading, time, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

FUENTES = {
    "sd":   "http://intrant.busmatick.com:2780/intrant/avl.xml",
    "stgo": "http://santiagocaballeros.busmatick.com:2780/santiagocaballeros/avl.xml",
}
TZ_RD = timezone(timedelta(hours=-4))
# Campos que se publican. Los del conductor (con, cnm) y otros internos (bmt, maq, vol, psj...) NO se publican.
CAMPOS = ("lat", "lon", "rum", "vel", "bus", "lin", "tra", "p1c", "p2c")

ULTIMO = {k: {"generado": None, "fuente_ok": False, "error": "Sin lectura todavía", "buses": []} for k in FUENTES}
LOCK = threading.Lock()


def leer(url, timeout=10):
    req = urllib.request.Request(f"{url}?noCache=A{int(time.time()*1000)}",
                                 headers={"User-Agent": "FIMOVIT-relevo/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    texto = raw.decode("cp1252", errors="replace")
    if texto.lstrip().startswith("<?xml"):
        texto = texto[texto.index("?>") + 2:]
    raiz = ET.fromstring(texto)
    buses = []
    for m in raiz.iter("marker"):
        g = lambda t: (m.findtext(t) or "").strip()
        try:
            lat, lon = float(g("lat")), float(g("lon"))
        except ValueError:
            continue
        if lat == 0 or lon == 0:
            continue
        b = {k: g(k) for k in CAMPOS}
        b["lat"], b["lon"] = lat, lon
        b["rum"] = int(float(b["rum"] or 0))
        b["vel"] = int(float(b["vel"] or 0))
        try:
            dt = datetime.strptime(f'{g("fec")} {g("hor")}', "%d/%m/%Y %H:%M:%S").replace(tzinfo=TZ_RD)
            b["ts"] = int(dt.timestamp() * 1000)
        except ValueError:
            b["ts"] = None
        buses.append(b)
    return buses


def ciclo(ciudad, url, intervalo):
    while True:
        try:
            buses = leer(url)
            with LOCK:
                ULTIMO[ciudad] = {"generado": int(time.time()*1000), "fuente_ok": True, "error": None, "buses": buses}
            print(f"{time.strftime('%H:%M:%S')} {ciudad}: {len(buses)} autobuses")
        except Exception as e:  # se conserva la última lectura buena; la app sabrá su antigüedad
            with LOCK:
                ULTIMO[ciudad]["fuente_ok"] = False
                ULTIMO[ciudad]["error"] = str(e)[:200]
            print(f"{time.strftime('%H:%M:%S')} {ciudad}: ERROR {e}")
        time.sleep(intervalo)


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        ruta = self.path.split("?")[0]
        if ruta.startswith("/api/") and ruta.endswith(".json"):
            ciudad = ruta[5:-5]
            if ciudad not in ULTIMO:
                self.send_error(404, "Ciudad no disponible")
                return
            with LOCK:
                cuerpo = json.dumps(ULTIMO[ciudad], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=5")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
            return
        if ruta == "/":
            self.path = "/index.html"
        return super().do_GET()

    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".webmanifest": "application/manifest+json", ".js": "text/javascript",
                      ".json": "application/json", ".png": "image/png"}

    def end_headers(self):
        ruta = self.path.split("?")[0]
        if ruta.endswith("sw.js") or ruta.endswith(".html") or ruta == "/":
            self.send_header("Cache-Control", "no-cache")   # para que la app instalada reciba las actualizaciones
        super().end_headers()

    def log_message(self, fmt, *args):  # no registrar cada consulta de los usuarios
        pass


def main():
    ap = argparse.ArgumentParser(description="Relevo de posiciones Busmatick -> JSON público")
    ap.add_argument("--puerto", type=int, default=int(os.environ.get("PUERTO", 8080)))
    ap.add_argument("--intervalo", type=int, default=int(os.environ.get("INTERVALO", 15)), help="segundos entre lecturas (mínimo 5)")
    ap.add_argument("--url-sd", default=os.environ.get("URL_SD", FUENTES["sd"]))
    ap.add_argument("--url-stgo", default=os.environ.get("URL_STGO", FUENTES["stgo"]))
    ap.add_argument("--carpeta", default=str(Path(__file__).resolve().parent / "app"), help="carpeta de la app web")
    a = ap.parse_args()
    fuentes = {"sd": a.url_sd, "stgo": a.url_stgo}
    for ciudad, url in fuentes.items():
        threading.Thread(target=ciclo, args=(ciudad, url, max(5, a.intervalo)), daemon=True).start()
    carpeta = a.carpeta
    srv = ThreadingHTTPServer(("0.0.0.0", a.puerto), lambda *x, **k: Handler(*x, directory=carpeta, **k))
    print(f"Relevo activo en http://localhost:{a.puerto}  (Ctrl+C para detener)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
