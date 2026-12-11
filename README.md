# Bus en Vivo

App web instalable (PWA) para que los pasajeros vean en el celular dónde vienen los autobuses de su corredor, su parada más cercana y cuánto falta aproximadamente para que llegue el próximo. Cubre Santo Domingo y Santiago (República Dominicana).

Proyecto de la Dirección Técnica de FIMOVIT. **Estado: prueba piloto.** Antes de abrirla al público se requiere la autorización de Busmatick / INTRANT para usar el feed de posiciones.

## Cómo funciona

```
Busmatick avl.xml (http) ──► relevo.py (servidor FIMOVIT) ──► /api/sd.json, /api/stgo.json ──► app/ (PWA, https)
   Santo Domingo / Santiago     lee cada 15 s, solo memoria,         posiciones limpias             mapa, líneas, paradas,
                                quita datos del conductor                                           llegadas aproximadas
```

- **La ciudad se determina por el GPS del teléfono.** Los números de línea se repiten entre ciudades; la app muestra solo las de la ciudad donde está el usuario (o le pide elegirla).
- **Línea y sentido** vienen del propio feed (`lin` = línea, `tra` = sublínea) y coinciden con `datos/Recorridos_Coordenadas.xlsx`.
- **No se guardan posiciones** en ningún lado: el relevo mantiene solo la última lectura en memoria y la app instalada solo guarda su propio código.

## Estructura

| Ruta | Contenido |
|---|---|
| `app/` | La PWA: `index.html` (con las paradas incluidas), `manifest.webmanifest`, `sw.js`, `icons/`, `lib/` (Leaflet) |
| `relevo.py` | Servidor de posiciones + servidor de la app. Solo biblioteca estándar de Python |
| `actualizar_paradas.py` | Carga en `app/index.html` las paradas de `datos/Recorridos_Coordenadas.xlsx` |
| `datos/` | Archivo de recorridos (paradas, líneas, sublíneas, orden y coordenadas) |
| `pruebas/` | Generador de `avl.xml` de ejemplo (datos inventados) y verificación automática |
| `docs/` | Propuesta del proyecto (PDF) |
| `iniciar_prueba.bat` | Doble clic en Windows: arranca el relevo y abre la app |
| `.github/workflows/verificar.yml` | Verificación automática en cada cambio |

## Uso local

Requisitos: Python 3.8 o superior.

```bash
python relevo.py            # http://localhost:8080
```

En Windows basta con doble clic en `iniciar_prueba.bat`. En la PC aparece el botón **Instalar**.

Probar sin conexión a Busmatick, con datos inventados:

```bash
python pruebas/generar_avl_ejemplo.py pruebas/salida
python -m http.server 8765 --directory pruebas/salida
python relevo.py --url-sd http://127.0.0.1:8765/sd.xml --url-stgo http://127.0.0.1:8765/stgo.xml
```

Verificación completa (la misma que corre GitHub Actions):

```bash
pip install -r requirements.txt
python pruebas/verificar.py
```

## Instalar en el celular

La instalación y el GPS del teléfono **exigen https**.

- **Android (Chrome):** botón **Instalar** de la app, o menú ⋮ → *Instalar app*.
- **iPhone (Safari):** **Compartir** → *Agregar a pantalla de inicio* (la app muestra la ayuda la primera vez).

Para una prueba rápida sin servidor: con el relevo corriendo, `cloudflared tunnel --url http://localhost:8080` da una dirección https temporal. Ciérrela al terminar.

## Publicación

1. Clone el repositorio en el servidor y ejecute `relevo.py` como servicio (systemd, NSSM o el Programador de tareas de Windows).
   Variables de entorno disponibles: `PUERTO`, `INTERVALO`, `URL_SD`, `URL_STGO`.
2. Ponga delante el servidor web institucional con certificado (IIS, Nginx o Apache como proxy inverso) en **https://**.
3. En `app/index.html`, bloque `CONFIG`, ponga `MOSTRAR_COCHE: false`.

**GitHub Pages:** puede alojar la carpeta `app/` (es https), pero **no** puede ejecutar el relevo, y una página https no puede leer Busmatick (http). Si usa Pages, el relevo debe correr en otro servidor con https y en `CONFIG.URLS_RELEVO` se pone su dirección completa (el relevo ya permite CORS).

## Actualizar paradas y líneas

```bash
pip install -r requirements.txt
# reemplace datos/Recorridos_Coordenadas.xlsx (mismas hojas y columnas)
python actualizar_paradas.py
git commit -am "Actualizar paradas" && git push
```

El script también cambia la versión de `app/sw.js`, para que las apps instaladas descarguen la nueva versión. La verificación automática falla si `app/index.html` no coincide con el Excel.

## Configuración de la app (`app/index.html`, bloque `CONFIG`)

| Clave | Valor por defecto | Significado |
|---|---|---|
| `FUENTE` | `'auto'` | `auto`: archivo local → lee Busmatick directo; servida por el relevo → usa el relevo |
| `INTERVALO_S` | `15` | segundos entre consultas |
| `SIN_SENAL_MIN` | `3` | minutos sin GPS para mostrar el bus en gris |
| `OCULTAR_MIN` | `30` | minutos sin GPS para ocultarlo |
| `VELOCIDAD_KMH` | `17` | velocidad promedio para estimar llegadas |
| `MOSTRAR_COCHE` | `true` | número de coche visible (poner `false` para el público) |

## Datos del feed de Busmatick

- **Se usan:** `lat`, `lon`, `rum`, `vel`, `bus`, `lin`, `tra`, `p1c` (última parada), `p2c` (siguiente parada), `fec` y `hor` (hora de RD).
- **Nunca se leen ni se publican:** `con` y `cnm` (conductor), `bmt` (matrícula/ficha), `maq`, `psj`, `vol`.

## Limitaciones conocidas

- La llegada es aproximada (distancia por paradas ÷ velocidad promedio). Se puede calibrar con el informe «Horas de paso por parada».
- Las líneas se dibujan uniendo paradas en línea recta.
- Mapa base: Esri por defecto y CARTO como alternativa. Para mucho tráfico público conviene contratar un proveedor de mapas.

## Créditos y licencias de terceros

- [Leaflet](https://leafletjs.com) 1.9.4 — BSD 2-Clause (`app/lib/LICENSE-leaflet.txt`).
- Datos de mapa © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright); teselas de Esri y CARTO según sus condiciones de uso.
