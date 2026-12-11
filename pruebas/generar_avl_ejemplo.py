#!/usr/bin/env python3
"""
Genera avl.xml de EJEMPLO (datos inventados) con la misma estructura que Busmatick,
usando las paradas que ya están dentro de app/index.html. Sirve para probar sin conexión
a Busmatick y para la verificación automática del repositorio.

Uso:  python pruebas/generar_avl_ejemplo.py [carpeta_salida]   -> sd.xml y stgo.xml
"""
import json, re, sys, random
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
html = (RAIZ / "app" / "index.html").read_text(encoding="utf-8")
red = json.loads(re.search(r"/\*RED_INICIO\*/(.*?)/\*RED_FIN\*/", html, re.S).group(1))
ahora = datetime.now(timezone(timedelta(hours=-4)))
random.seed(1)


def marcador(ciudad, lin, tra, frac, bus, edad_s=10, vel=20):
    if lin == "0":
        lat, lon = red[ciudad]["c"]; extra = ""
    else:
        q = red[ciudad]["lines"][lin]["s"][tra]["q"]
        i = min(int(frac * (len(q) - 1)), len(q) - 2); f = frac * (len(q) - 1) - i
        a, b = red[ciudad]["stops"][q[i]], red[ciudad]["stops"][q[i + 1]]
        lat, lon = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        extra = (f"<tra>{tra}</tra><sen>0</sen><lnm>{red[ciudad]['lines'][lin]['s'][tra]['n']}</lnm><sal>00:00</sal>"
                 f"<srv>900</srv><ord>0</ord><p1c>{q[i]}</p1c><p1n>x</p1n><p2c>{q[i+1]}</p2c><p2n>x</p2n><reg>0</reg><psj>0</psj>")
    t = ahora - timedelta(seconds=edad_s)
    return (f"<marker>\n<lat>{lat:.6f}</lat><lon>{lon:.7f}</lon><id>{random.randint(1,999)}</id><rum>{random.randint(0,359)}</rum>"
            f"<est>n</est><bus>{bus}</bus><bmt>X-000</bmt><bac>0</bac><bas>0</bas><bpp>0</bpp><fec>{t:%d/%m/%Y}</fec>"
            f"<hor>{t:%H:%M:%S}</hor><con>0</con><cnm>EJEMPLO</cnm><vel>{vel}</vel><lin>{lin}</lin>{extra}<ico>p0o</ico></marker>")


def main():
    salida = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "pruebas" / "salida"
    salida.mkdir(parents=True, exist_ok=True)
    sd = [marcador("sd", "102", "1", f, 9000 + k) for k, f in enumerate([.1, .42, .75])]
    sd += [marcador("sd", "102", "2", .3, 9010), marcador("sd", "102", "1", .55, 9012, edad_s=400, vel=0),
           marcador("sd", "107", "1", .2, 9020), marcador("sd", "0", "0", 0, 9040)]
    st = [marcador("stgo", "101", "1", .3, 8000), marcador("stgo", "102", "2", .5, 8002)]
    for nombre, ms in (("sd", sd), ("stgo", st)):
        xml = '<?xml version="1.0" encoding="ISO-8859-1"?>\n<list>\n' + "\n".join(ms) + "\n</list>"
        (salida / f"{nombre}.xml").write_bytes(xml.encode("cp1252"))
    print(f"Ejemplos en {salida}: sd.xml ({len(sd)} buses), stgo.xml ({len(st)} buses)")


if __name__ == "__main__":
    main()
