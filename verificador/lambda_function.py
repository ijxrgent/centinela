import time
import urllib.request
import urllib.error

URL = "https://dz9ogl1eck6q1.cloudfront.net/"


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

    resultado = {
        "url": URL,
        "arriba": arriba,
        "codigo": codigo,
        "tipo_fallo": tipo_fallo,
        "error": error,
        "total_ms": round((time.time() - inicio) * 1000, 1),
    }

    print(resultado)
    return resultado