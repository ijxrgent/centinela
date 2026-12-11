import urllib.error
from unittest.mock import MagicMock


def respuesta_falsa(codigo):
    """Imita lo que devuelve urlopen dentro de un 'with'."""
    resp = MagicMock()
    resp.__enter__.return_value.status = codigo
    return resp


def test_sitio_arriba(verificador, monkeypatch):
    monkeypatch.setattr(verificador.urllib.request, "urlopen",
                        lambda url, timeout: respuesta_falsa(200))

    r = verificador.verificar("https://ejemplo.com")

    assert r["arriba"] is True
    assert r["codigo"] == 200
    assert r["tipo_fallo"] == ""


def test_error_http(verificador, monkeypatch):
    def falla_500(url, timeout):
        raise urllib.error.HTTPError(url, 500, "Internal Server Error", None, None)

    monkeypatch.setattr(verificador.urllib.request, "urlopen", falla_500)

    r = verificador.verificar("https://ejemplo.com")

    assert r["arriba"] is False
    assert r["codigo"] == 500
    assert r["tipo_fallo"] == "http_error"


def test_error_de_red(verificador, monkeypatch):
    def falla_dns(url, timeout):
        raise urllib.error.URLError("no such host")

    monkeypatch.setattr(verificador.urllib.request, "urlopen", falla_dns)

    r = verificador.verificar("https://no-existe.com")

    assert r["arriba"] is False
    assert r["codigo"] == 0
    assert r["tipo_fallo"] == "network_error"


def test_ttl_es_numero_entero(verificador, monkeypatch):
    monkeypatch.setattr(verificador.urllib.request, "urlopen",
                        lambda url, timeout: respuesta_falsa(200))

    r = verificador.verificar("https://ejemplo.com")

    # Si fuera texto, DynamoDB ignoraría el TTL y nunca borraría nada
    assert isinstance(r["expira_en"], int)
    assert isinstance(r["total_ms"], int)