import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone

import boto3

URL = "https://dz9ogl1eck6q1.cloudfront.net/"
DIAS_HISTORIAL = 30

# Fuera del handler: se ejecuta una vez por entorno y se reutiliza
tabla = boto3.resource("dynamodb").Table(os.environ["TABLA"])


def lambda_handler(event, context):
    inicio = time.time()

    try:
        with urllib.request.urlopen(URL, timeout=10) as resp:
            codigo = resp.status
        arriba, tipo_fallo, error = True, "", ""

    except urllib.error.HTTPError as e:
        # El servidor respondió, pero con 4xx/5xx
        codigo, arriba, tipo_fallo, error = e.code, False, "http_error", str(e)

    except Exception as e:
        # No hubo respuesta: DNS, conexión, TLS o timeout
        codigo, arriba, tipo_fallo, error = 0, False, "network_error", str(e)

    ahora = datetime.now(timezone.utc)

    resultado = {
        "url": URL,                                            # clave de partición
        "ts": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),            # clave de ordenación
        "arriba": arriba,
        "codigo": codigo,
        "tipo_fallo": tipo_fallo,
        "error": error,
        "total_ms": int((time.time() - inicio) * 1000),
        "expira_en": int(ahora.timestamp()) + DIAS_HISTORIAL * 24 * 3600,  # TTL
    }

    tabla.put_item(Item=resultado)
    print(resultado)
    return resultado