import html
import os
from datetime import datetime, timedelta, timezone

import boto3
from boto3.dynamodb.conditions import Key

SITIOS = [u.strip() for u in os.environ["SITIOS"].split(",") if u.strip()]
DIAS = 30

dynamo = boto3.resource("dynamodb")
tabla = dynamo.Table(os.environ["TABLA"])
tabla_diario = dynamo.Table(os.environ["TABLA_DIARIO"])
s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]

ESTILOS = """
body { font-family: system-ui, sans-serif; max-width: 760px; margin: 40px auto;
       padding: 0 16px; background: #0f1115; color: #e6e6e6; }
h1 { font-size: 1.6rem; margin-bottom: 4px; }
.resumen { padding: 14px 18px; border-radius: 10px; margin: 20px 0 28px; font-weight: 600; }
.resumen.ok { background: #12351f; color: #6ee7a0; }
.resumen.mal { background: #3d1518; color: #fca5a5; }
.sitio { border: 1px solid #262a33; border-radius: 10px; padding: 16px 18px; margin-bottom: 16px; }
.cabecera { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.url { font-weight: 600; word-break: break-all; }
.estado.ok { color: #6ee7a0; } .estado.mal { color: #fca5a5; } .estado.sin { color: #9ca3af; }
.barras { display: flex; gap: 3px; margin: 12px 0 6px; }
.b { flex: 1; height: 30px; border-radius: 3px; }
.b.ok { background: #22c55e; } .b.medio { background: #eab308; }
.b.mal { background: #ef4444; } .b.sin { background: #2a2f3a; }
.dato { color: #9ca3af; font-size: 0.9rem; }
footer { color: #6b7280; font-size: 0.85rem; margin-top: 32px; }
"""


def leer_dias(url, desde):
    """Los resúmenes diarios de un sitio desde una fecha (máximo 30 registros)."""
    resp = tabla_diario.query(
        KeyConditionExpression=Key("url").eq(url) & Key("fecha").gte(desde)
    )
    return resp["Items"]


def leer_ultimo(url):
    """El resultado más reciente de un sitio, para el estado actual."""
    resp = tabla.query(
        KeyConditionExpression=Key("url").eq(url),
        ScanIndexForward=False,
        Limit=1,
    )
    items = resp["Items"]
    return items[0] if items else None


def calcular(dias):
    """Porcentaje de disponibilidad a partir de los resúmenes diarios. Función pura."""
    total = sum(int(d["total"]) for d in dias)
    arriba = sum(int(d["arriba"]) for d in dias)
    porcentaje = round(100 * arriba / total, 2) if total else None
    return {"dias": len(dias), "total": total, "arriba": arriba, "porcentaje": porcentaje}


def barra(dia, fecha):
    """Una barrita del gráfico de 30 días. Función pura."""
    if dia is None:
        return f'<span class="b sin" title="{fecha}: sin datos"></span>'
    pct = 100 * int(dia["arriba"]) / int(dia["total"])
    clase = "ok" if pct == 100 else "medio" if pct >= 99 else "mal"
    return f'<span class="b {clase}" title="{fecha}: {pct:.2f} %"></span>'


def generar_html(sitios, fechas, generado):
    """Arma la página completa. Función pura: recibe datos y devuelve texto."""
    tarjetas = []
    for s in sitios:
        url = html.escape(s["url"])

        if s["arriba_ahora"] is None:
            estado, clase = "Sin datos", "sin"
        elif s["arriba_ahora"]:
            estado, clase = "Operativo", "ok"
        else:
            estado, clase = "Caído", "mal"

        if s["porcentaje"] is None:
            disponibilidad = "Sin datos todavía"
        else:
            disponibilidad = f'{s["porcentaje"]:.2f} % de disponibilidad en los últimos {s["dias"]} días'

        barras = "".join(barra(s["por_fecha"].get(f), f) for f in fechas)

        tarjetas.append(f"""
<div class="sitio">
  <div class="cabecera">
    <span class="url">{url}</span>
    <span class="estado {clase}">● {estado}</span>
  </div>
  <div class="barras">{barras}</div>
  <div class="dato">{disponibilidad}</div>
</div>""")

    todo_ok = all(s["arriba_ahora"] for s in sitios)
    resumen = ('<div class="resumen ok">Todos los sitios están operativos</div>' if todo_ok
               else '<div class="resumen mal">Hay sitios con problemas</div>')

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Estado de los servicios · Centinela</title>
<style>{ESTILOS}</style>
</head>
<body>
<h1>Estado de los servicios</h1>
<div class="dato">Últimos {DIAS} días · cada barra es un día (UTC)</div>
{resumen}
{"".join(tarjetas)}
<footer>Actualizado: {generado.strftime("%Y-%m-%d %H:%M")} UTC ·
Monitoreado por Centinela (AWS Lambda, DynamoDB, EventBridge)</footer>
</body>
</html>"""


def lambda_handler(event, context):
    ahora = datetime.now(timezone.utc)
    fechas = [(ahora - timedelta(days=i)).strftime("%Y-%m-%d") for i in reversed(range(DIAS))]

    sitios = []
    for url in SITIOS:
        dias = leer_dias(url, fechas[0])
        ultimo = leer_ultimo(url)
        sitios.append({
            "url": url,
            "arriba_ahora": ultimo["arriba"] if ultimo else None,
            "por_fecha": {d["fecha"]: d for d in dias},
            **calcular(dias),
        })

    pagina = generar_html(sitios, fechas, ahora)

    s3.put_object(
        Bucket=BUCKET,
        Key="index.html",
        Body=pagina.encode("utf-8"),
        ContentType="text/html; charset=utf-8",
        CacheControl="max-age=300",
    )
    return {"sitios": len(sitios)}