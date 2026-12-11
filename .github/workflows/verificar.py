#!/usr/bin/env python3
"""
Verificación rápida (la usa GitHub Actions y se puede correr a mano):
1. Las paradas dentro de app/index.html son JSON válido y tienen ambas ciudades.
2. relevo.py lee un avl.xml de ejemplo, publica /api/sd.json y NO publica datos del conductor.
3. La app, el manifiesto y el service worker se sirven con el tipo correcto.
"""
import json, re, subprocess, sys, time, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PY = sys.executable
SIN_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(url):
    with SIN_PROXY.open(url, timeout=5) as r:
        return r.headers.get("Content-Type", ""), r.read()


def esperar(prueba, segundos, que):
    """Repite prueba() hasta que devuelva algo verdadero o se acabe el tiempo."""
    fin, ultimo = time.time() + segundos, None
    while time.time() < fin:
        try:
            r = prueba()
            if r:
                return r
        except Exception as e:  # el servidor todavía no responde
            ultimo = e
        time.sleep(0.5)
    raise AssertionError(f"{que} no respondió en {segundos} s ({ultimo})")


def main():
    html = (RAIZ / "app" / "index.html").read_text(encoding="utf-8")
    red = json.loads(re.search(r"/\*RED_INICIO\*/(.*?)/\*RED_FIN\*/", html, re.S).group(1))
    assert {"sd", "stgo"} <= set(red), "faltan ciudades en la red"
    print(f"Red: SD {len(red['sd']['stops'])} paradas / {len(red['sd']['lines'])} líneas; "
          f"Santiago {len(red['stgo']['stops'])} paradas / {len(red['stgo']['lines'])} líneas", flush=True)

    ej = RAIZ / "pruebas" / "salida"
    subprocess.run([PY, str(RAIZ / "pruebas" / "generar_avl_ejemplo.py"), str(ej)], check=True)
    feed = subprocess.Popen([PY, "-m", "http.server", "18765", "--bind", "127.0.0.1", "--directory", str(ej)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    relevo = None
    try:
        # 1) esperar a que el servidor de ejemplo esté listo ANTES de arrancar el relevo
        esperar(lambda: get("http://127.0.0.1:18765/sd.xml")[1], 15, "El servidor de ejemplo")
        relevo = subprocess.Popen([PY, str(RAIZ / "relevo.py"), "--puerto", "18080", "--intervalo", "5",
                                   "--url-sd", "http://127.0.0.1:18765/sd.xml",
                                   "--url-stgo", "http://127.0.0.1:18765/stgo.xml"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # 2) esperar a que el relevo haya hecho una lectura correcta
        def lectura_ok():
            j = json.loads(get("http://127.0.0.1:18080/api/sd.json")[1])
            return j if j.get("fuente_ok") and j.get("buses") else None
        j = esperar(lectura_ok, 20, "El relevo")
        texto = json.dumps(j, ensure_ascii=False)
        assert "EJEMPLO" not in texto and "cnm" not in texto and "bmt" not in texto, \
            "se están publicando datos del conductor o la ficha"
        print(f"Relevo: {len(j['buses'])} buses publicados, sin datos del conductor")
        for ruta, tipo in (("/", "text/html"), ("/manifest.webmanifest", "application/manifest+json"),
                           ("/sw.js", "javascript")):
            ct, _ = get("http://127.0.0.1:18080" + ruta)
            assert tipo in ct, f"{ruta}: tipo {ct}"
        print("App, manifiesto y service worker: OK")
    finally:
        if relevo:
            relevo.terminate()
        feed.terminate()
    print("Verificación completa")


if __name__ == "__main__":
    main()
