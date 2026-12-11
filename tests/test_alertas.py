def registro(arriba, url="https://ejemplo.com"):
    """Un registro de ejemplo, como los que guarda el verificador."""
    return {
        "url": url,
        "ts": "2026-12-10T00:00:00Z",
        "arriba": arriba,
        "codigo": 200 if arriba else 500,
        "tipo_fallo": "" if arriba else "http_error",
        "error": "",
        "total_ms": 50,
    }


def test_sin_anterior_no_alerta(alertas):
    assert alertas.construir_alerta(None, registro(arriba=False)) is None


def test_de_arriba_a_caido_alerta_caido(alertas):
    asunto, mensaje = alertas.construir_alerta(registro(arriba=True), registro(arriba=False))
    assert asunto.startswith("[CAIDO]")


def test_mismo_estado_no_alerta(alertas):
    assert alertas.construir_alerta(registro(arriba=True), registro(arriba=True)) is None


def test_de_caido_a_arriba_alerta_recuperado(alertas):
    asunto, mensaje = alertas.construir_alerta(registro(arriba=False), registro(arriba=True))
    assert asunto.startswith("[RECUPERADO]")


def test_asunto_no_pasa_de_100(alertas):
    url_larga = "https://ejemplo.com/" + "a" * 200
    # Completa: llama a construir_alerta con esa url en los dos registros
    # (pista: registro(arriba=True, url=url_larga)) y revisa len(asunto)
    asunto, mensaje = alertas.construir_alerta(registro(arriba=False, url=url_larga), registro(arriba=True, url=url_larga))
    assert len(asunto) <= 100