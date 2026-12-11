def test_calcula_porcentaje(estado):
    dias = [
        {"total": 1440, "arriba": 1440},
        {"total": 1440, "arriba": 1430},
    ]
    r = estado.calcular(dias)
    assert r["dias"] == 2
    assert r["porcentaje"] == 99.65


def test_url_se_escapa_en_html(estado):
    sitio = {
        "url": "https://x.com/<script>",
        "arriba_ahora": True,
        "por_fecha": {},
        "dias": 0,
        "total": 0,
        "arriba": 0,
        "porcentaje": None,
    }
    pagina = estado.generar_html([sitio], ["2026-12-11"], estado.datetime.now(estado.timezone.utc))
    assert "<script>" not in pagina
    assert "&lt;script&gt;" in pagina

def test_sin_datos_no_divide_por_cero(estado):
    dias = [
        {"total": 0, "arriba": 0},
        {"total": 0, "arriba": 0},
    ]
    r = estado.calcular(dias)
    assert r["porcentaje"] is None

def test_sitio_caido_se_muestra_caido(estado):
    sitio = {
        "url": "https://ejemplo.com",
        "arriba_ahora": False,
        "por_fecha": {},
        "dias": 0,
        "total": 0,
        "arriba": 0,
        "porcentaje": None,
    }
    pagina = estado.generar_html([sitio], ["2026-12-11"], estado.datetime.now(estado.timezone.utc))
    assert "Caído" in pagina
    assert "Hay sitios con problemas" in pagina