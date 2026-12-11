import os
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import boto3

SITIOS = [u.strip() for u in os.environ["SITIOS"].split(",") if u.strip()]
DIAS_HISTORIAL = 30
DIAS_RESUMEN = 40

tabla_diario = boto3.resource("dynamodb").Table(os.environ["TABLA_DIARIO"])

# Fuera del handler: se ejecuta una vez por entorno y se reutiliza
tabla = boto3.resource("dynamodb").Table(os.environ["TABLA"])

def verificar(url):
    """Revisa un sitio y devuelve el resultado. No toca DynamoDB."""
    inicio = time.time()

    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            codigo = resp.status
        arriba, tipo_fallo, error = True, "", ""

    except urllib.error.HTTPError as e:
        # El servidor respondió, pero con 4xx/5xx
        codigo, arriba, tipo_fallo, error = e.code, False, "http_error", str(e)

    except Exception as e:
        # No hubo respuesta: DNS, conexión, TLS o timeout
        codigo, arriba, tipo_fallo, error = 0, False, "network_error", str(e)

    ahora = datetime.now(timezone.utc)

    return {
        "url": url,                                            # clave de partición
        "ts": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),            # clave de ordenación
        "arriba": arriba,
        "codigo": codigo,
        "tipo_fallo": tipo_fallo,
        "error": error,
        "total_ms": int((time.time() - inicio) * 1000),
        "expira_en": int(ahora.timestamp()) + DIAS_HISTORIAL * 24 * 3600,  # TTL
    }

def parametros_diario(resultado):
    """Arma la suma del día para un resultado. Función pura: no toca DynamoDB."""
    expira = int(datetime.now(timezone.utc).timestamp()) + DIAS_RESUMEN * 24 * 3600
    return {
        "Key": {"url": resultado["url"], "fecha": resultado["ts"][:10]},
        "UpdateExpression": "SET #e = :exp ADD #t :uno, #a :arriba",
        "ExpressionAttributeNames": {"#t": "total", "#a": "arriba", "#e": "expira_en"},
        "ExpressionAttributeValues": {
            ":uno": 1,
            ":arriba": 1 if resultado["arriba"] else 0,
            ":exp": expira,
        },
    }

def lambda_handler(event, context):
    # Todas las revisiones a la vez: el total dura lo que tarde el sitio más lento
    with ThreadPoolExecutor(max_workers=10) as ejecutor:
        resultados = list(ejecutor.map(verificar, SITIOS))

    # Escrituras en el hilo principal, una por sitio
    for r in resultados:
        tabla.put_item(Item=r)
        tabla_diario.update_item(**parametros_diario(r))
        print(r)

    return {"revisados": len(resultados), "caidos": sum(not r["arriba"] for r in resultados)}