UMBRAL = 3


def registro(arriba, url="https://ejemplo.com"):
    return {
        "url": url,
        "ts": "2026-12-13T00:00:00Z",
        "arriba": arriba,
        "codigo": 200 if arriba else 500,
        "tipo_fallo": "" if arriba else "http_error",
        "error": "",
        "total_ms": 50,
    }


def historial(*estados):
    """historial(False, False, True) = los anteriores, del MÁS NUEVO al más viejo.
    True = arriba, False = caído."""
    return [registro(e) for e in estados]


def test_sin_historial_suficiente_no_alerta(alertas):
    assert alertas.construir_alerta(historial(True), registro(False), UMBRAL) is None


def test_tercer_fallo_seguido_alerta_caido(alertas):
    # ✅ ❌ ❌ ❌(nuevo)
    asunto, mensaje = alertas.construir_alerta(historial(False, False, True), registro(False), UMBRAL)
    assert asunto.startswith("[CAIDO]")


def test_un_solo_fallo_no_alerta(alertas):
    # ✅ ✅ ✅ ❌(nuevo)
    assert alertas.construir_alerta(historial(True, True, True), registro(False), UMBRAL) is None


def test_cuarto_fallo_no_repite_alerta(alertas):
    # ✅ ❌ ❌ ❌ ❌(nuevo): ya avisamos en el tercero
    assert alertas.construir_alerta(historial(False, False, False), registro(False), UMBRAL) is None


def test_recupera_tras_caida_confirmada(alertas):
    # ❌ ❌ ❌ ✅(nuevo)
    asunto, mensaje = alertas.construir_alerta(historial(False, False, False), registro(True), UMBRAL)
    assert asunto.startswith("[RECUPERADO]")


def test_recupera_tras_fallo_corto_no_alerta(alertas):
    # ✅ ❌ ❌ ✅(nuevo): nunca avisamos de la caída
    assert alertas.construir_alerta(historial(False, False, True), registro(True), UMBRAL) is None


def test_umbral_1_alerta_al_primer_fallo(alertas):
    # ✅ ❌(nuevo) con umbral 1: igual que la versión vieja
    asunto, mensaje = alertas.construir_alerta(historial(True), registro(False), 1)
    assert asunto.startswith("[CAIDO]")


def test_asunto_no_pasa_de_100(alertas):
    url_larga = "https://ejemplo.com/" + "a" * 200
    # ✅ ❌ ❌ ❌(nuevo), todo con la URL larga
    anteriores = [
        registro(False, url=url_larga),
        registro(False, url=url_larga),
        registro(True, url=url_larga),
    ]
    asunto, mensaje = alertas.construir_alerta(anteriores, registro(False, url=url_larga), UMBRAL)
    assert len(asunto) <= 100