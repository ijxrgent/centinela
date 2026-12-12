import json
import html
import os
from datetime import datetime, timedelta, timezone

import boto3
from boto3.dynamodb.conditions import Key

SITIOS = json.loads(os.environ["SITIOS_JSON"])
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
.intro { color: #b5bac4; line-height: 1.5; margin: 8px 0 0; }
.nombre { font-weight: 600; font-size: 1.05rem; }
.enlace { color: #8b93a1; font-size: 0.85rem; text-decoration: none; word-break: break-all; }
.enlace:hover { text-decoration: underline; }
.leyenda { display: flex; gap: 16px; flex-wrap: wrap; color: #9ca3af; font-size: 0.85rem; margin-top: 8px; }
.leyenda .b { display: inline-block; width: 12px; height: 12px; flex: none; vertical-align: middle; margin-right: 4px; }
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

def texto_periodo(dias):
    """'en el último día' o 'en los últimos N días'. Función pura."""
    return "en el último día" if dias == 1 else f"en los últimos {dias} días"

def generar_html(sitios, fechas, generado):
    """Arma la página completa. Función pura: recibe datos y devuelve texto."""
    tarjetas = []
    for s in sitios:
        nombre = html.escape(s["nombre"])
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
            disponibilidad = f'{s["porcentaje"]:.2f} % de disponibilidad {texto_periodo(s["dias"])}'

        barras = "".join(barra(s["por_fecha"].get(f), f) for f in fechas)

        tarjetas.append(f"""
<div class="sitio">
  <div class="cabecera">
    <div>
      <div class="nombre">{nombre}</div>
      <a class="enlace" href="{url}" target="_blank" rel="noopener">{url}</a>
    </div>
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
<h1>Centinela · Estado de los servicios</h1>
<p class="intro">Centinela revisa cada sitio <strong>cada minuto</strong> desde AWS y registra si responde.
Esta página muestra el estado actual y la disponibilidad de los últimos {DIAS} días.
Si un sitio se cae, se envía una alerta por correo.</p>
<div class="leyenda">
  <span><span class="b ok"></span>100 % del día arriba</span>
  <span><span class="b medio"></span>99 % o más</span>
  <span><span class="b mal"></span>menos del 99 %</span>
  <span><span class="b sin"></span>sin datos</span>
</div>
{resumen}
{"".join(tarjetas)}
<footer>Cada barra es un día (UTC) · Actualizado: {generado.strftime("%Y-%m-%d %H:%M")} UTC ·
Monitoreado por Centinela (AWS Lambda, DynamoDB, EventBridge)</footer>
</body>
</html>"""


def lambda_handler(event, context):
    ahora = datetime.now(timezone.utc)
    fechas = [(ahora - timedelta(days=i)).strftime("%Y-%m-%d") for i in reversed(range(DIAS))]

    sitios = []
    for s in SITIOS:
        dias = leer_dias(s["url"], fechas[0])
        ultimo = leer_ultimo(s["url"])
        sitios.append({
            "nombre": s["nombre"],
            "url": s["url"],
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