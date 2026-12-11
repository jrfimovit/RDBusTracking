#!/usr/bin/env python3
"""
Actualiza las paradas, líneas y sentidos de la app a partir del Excel de recorridos.

Uso:
    python actualizar_paradas.py                       # usa datos/Recorridos_Coordenadas.xlsx
    python actualizar_paradas.py "C:/ruta/otro.xlsx"

El Excel debe tener las hojas «Santo Domingo» y «Santiago» con las columnas:
OPERADOR, LÍNEA, DES LÍNEA, SUBLÍNEA, DES SUBLÍNEA, ORDEN, PARADA, DES PARADA, LATITUD, LONGITUD
Requiere: pip install -r requirements.txt
"""
import json, re, sys
from pathlib import Path
from openpyxl import load_workbook

AQUI = Path(__file__).resolve().parent
HOJAS = {"sd": ("Santo Domingo", [18.4861, -69.9312]), "stgo": ("Santiago", [19.4517, -70.6970])}
COLS = ["OPERADOR", "LÍNEA", "DES LÍNEA", "SUBLÍNEA", "DES SUBLÍNEA", "ORDEN", "PARADA", "DES PARADA", "LATITUD", "LONGITUD"]


def leer_hoja(ws):
    filas = ws.iter_rows(values_only=True)
    enc = [str(c).strip() if c is not None else "" for c in next(filas)]
    falta = [c for c in COLS if c not in enc]
    if falta:
        raise SystemExit(f"Hoja «{ws.title}»: faltan columnas {falta}")
    idx = {c: enc.index(c) for c in COLS}
    datos = []
    for f in filas:
        if f is None or f[idx["PARADA"]] is None or f[idx["LATITUD"]] is None:
            continue
        datos.append({c: f[idx[c]] for c in COLS})
    datos.sort(key=lambda r: (int(r["LÍNEA"]), int(r["SUBLÍNEA"]), int(r["ORDEN"])))
    return datos


def construir(xlsx):
    wb = load_workbook(xlsx, read_only=True, data_only=True)
    red, avisos = {}, []
    for clave, (hoja, centro) in HOJAS.items():
        if hoja not in wb.sheetnames:
            raise SystemExit(f"No se encontró la hoja «{hoja}»")
        paradas, lineas = {}, {}
        for r in leer_hoja(wb[hoja]):
            pid = str(int(r["PARADA"]))
            lat, lon = float(r["LATITUD"]), float(r["LONGITUD"])
            if not (17 < lat < 20.5 and -72.5 < lon < -68):
                avisos.append(f"{hoja}: parada {pid} con coordenadas fuera del país ({lat}, {lon}) — omitida")
                continue
            paradas[pid] = [round(lat, 6), round(lon, 6), str(r["DES PARADA"]).strip()]
            lin = lineas.setdefault(str(int(r["LÍNEA"])), {"op": str(r["OPERADOR"]).strip(), "n": str(r["DES LÍNEA"]).strip(), "s": {}})
            sub = lin["s"].setdefault(str(int(r["SUBLÍNEA"])), {"n": str(r["DES SUBLÍNEA"]).strip(), "q": []})
            sub["q"].append(pid)
        red[clave] = {"n": hoja, "c": centro, "stops": paradas, "lines": lineas}
        print(f"{hoja}: {len(paradas)} paradas, {len(lineas)} líneas")
    return red, avisos


def main():
    xlsx = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "datos" / "Recorridos_Coordenadas.xlsx"
    red, avisos = construir(xlsx)
    for a in avisos:
        print("AVISO:", a)
    html = AQUI / "app" / "index.html"
    texto = html.read_text(encoding="utf-8")
    nuevo = json.dumps(red, ensure_ascii=False, separators=(",", ":"))
    texto, n = re.subn(r"/\*RED_INICIO\*/.*?/\*RED_FIN\*/", lambda m: f"/*RED_INICIO*/{nuevo}/*RED_FIN*/", texto, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("No se encontraron las marcas RED_INICIO / RED_FIN en index.html")
    html.write_text(texto, encoding="utf-8")
    # nueva versión del service worker para que los teléfonos descarguen las paradas actualizadas
    sw = AQUI / "app" / "sw.js"
    if sw.exists():
        s = sw.read_text(encoding="utf-8")
        s = re.sub(r'const VERSION = "bus-[^"]*";', f'const VERSION = "bus-{__import__("time").strftime("%Y%m%d%H%M%S")}";', s, count=1)
        sw.write_text(s, encoding="utf-8")
    print("Listo: index.html actualizado desde", xlsx.name)


if __name__ == "__main__":
    main()
