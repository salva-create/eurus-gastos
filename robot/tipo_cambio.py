"""
🤖 Robot del tipo de cambio para "Eurus · Control de gastos"

Lee el tipo de cambio del dólar publicado en el Diario Oficial de la Federación (DOF)
y lo guarda en tipo-cambio.json, junto a la app. Así la app lo lee de SU PROPIO sitio:
sin CORS y sin token.

Lo corre GitHub Actions cada mañana (ver .github/workflows/tipo-cambio.yml),
pero también lo puedes correr en tu compu:
    python robot/tipo_cambio.py tipo-cambio.json
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

# Para que los emojis se puedan imprimir también en la consola de Windows
sys.stdout.reconfigure(encoding="utf-8")

# Hora de la Ciudad de México (UTC-6; México ya no cambia de horario desde 2022)
CDMX = timezone(timedelta(hours=-6))

# La misma página que nos pasaste, pero pidiendo un RANGO de fechas
URL = ("https://dof.gob.mx/indicadores_detalle.php?cod_tipo_indicador=158"
       "&dfecha={desde}&hfecha={hasta}")

# Cada renglón de la tabla del DOF se ve así:
#   <td ...>23-12-2026</td>
#   <td ...>19.964000</td>
RENGLON = re.compile(
    r"<td[^>]*>\s*(\d{2})-(\d{2})-(\d{4})\s*</td>\s*<td[^>]*>\s*([\d.,]+)\s*</td>"
)

MAXIMO_HISTORIAL = 800  # unos 3 años de días hábiles; suficiente y el archivo queda chico


def fecha_dof(fecha):
    """datetime → "23%2F12%2F2026" (así la quiere la dirección del DOF)."""
    return fecha.strftime("%d") + "%2F" + fecha.strftime("%m") + "%2F" + fecha.strftime("%Y")


def descargar(desde, hasta, intentos=4):
    """Baja la página del DOF. El servidor del DOF a veces corta la conexión a medias,
    así que lo intentamos varias veces, esperando un poco más cada vez."""
    url = URL.format(desde=fecha_dof(desde), hasta=fecha_dof(hasta))
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (robot tipo de cambio)"})
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(pedido, timeout=60) as respuesta:
                return respuesta.read().decode("utf-8", errors="replace")
        except OSError as error:  # cortes de conexión, tiempo agotado, etc.
            print(f"⚠️ Intento {intento} falló: {error}")
            if intento == intentos:
                raise  # ya no hay más intentos: que el robot falle (y GitHub te avise)
            time.sleep(10 * intento)  # esperar 10 s, luego 20 s, luego 30 s


def leer_tabla(html):
    """Saca [{"fecha": "2026-12-23", "valor": 19.964}, ...] del HTML."""
    datos = []
    for dia, mes, anio, numero in RENGLON.findall(html):
        valor = float(numero.replace(",", ""))
        # Revisión de cordura: si sale algo absurdo, mejor no guardarlo
        if 5 < valor < 100:
            datos.append({"fecha": f"{anio}-{mes}-{dia}", "valor": round(valor, 6)})
    return datos


def main():
    salida = sys.argv[1] if len(sys.argv) > 1 else "tipo-cambio.json"
    hoy = datetime.now(CDMX)

    # Lo que ya teníamos guardado (si existe)
    try:
        with open(salida, encoding="utf-8") as archivo:
            historial = json.load(archivo).get("historial", [])
    except (FileNotFoundError, json.JSONDecodeError):
        historial = []

    # La primera vez traemos 4 meses; después, solo las últimas 2 semanas
    dias = 15 if historial else 120
    nuevos = leer_tabla(descargar(hoy - timedelta(days=dias), hoy))

    if not nuevos:
        # Si el DOF cambió su página, NO tocar el archivo y avisar con un error
        # (GitHub te manda un correo cuando el robot falla)
        print("❌ No encontré ningún tipo de cambio en la página del DOF.")
        sys.exit(1)

    # Juntar lo viejo con lo nuevo (un diccionario por fecha evita repetidos)
    por_fecha = {d["fecha"]: d["valor"] for d in historial}
    for d in nuevos:
        por_fecha[d["fecha"]] = d["valor"]
    nuevo_historial = [{"fecha": f, "valor": v} for f, v in sorted(por_fecha.items())][-MAXIMO_HISTORIAL:]

    # Si no hay nada nuevo, NO tocar el archivo (así GitHub no guarda "cambios" vacíos)
    if nuevo_historial == historial:
        print(f"Sin cambios: el último sigue siendo {historial[-1]['valor']} del {historial[-1]['fecha']}.")
        return
    historial = nuevo_historial

    resultado = {
        "fuente": "Diario Oficial de la Federación (dof.gob.mx), tipo de cambio del dólar",
        "actualizado": hoy.strftime("%Y-%m-%d %H:%M") + " (hora CDMX)",
        "ultimo": historial[-1],
        "historial": historial,
    }
    with open(salida, "w", encoding="utf-8") as archivo:
        json.dump(resultado, archivo, ensure_ascii=False, indent=1)

    print(f"✅ Último tipo de cambio: {historial[-1]['valor']} del {historial[-1]['fecha']} "
          f"({len(nuevos)} días leídos, {len(historial)} en el historial)")


if __name__ == "__main__":
    main()
