import importlib.util
import os
import pathlib

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent

# Variables de entorno falsas: las Lambdas las leen al importarse.
# Ningún test se conecta a AWS de verdad.
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-2")
os.environ.setdefault("TABLA", "tabla-de-prueba")
os.environ.setdefault("TABLA_DIARIO", "diario-de-prueba")
os.environ.setdefault("BUCKET", "bucket-de-prueba")
os.environ.setdefault("SITIOS_JSON", '[{"nombre": "Ejemplo", "url": "https://ejemplo.com"}]')
os.environ.setdefault("SITIOS", "https://ejemplo.com")
os.environ.setdefault("TOPIC_ARN", "arn:aws:sns:us-east-2:123456789012:prueba")

def cargar(carpeta):
    """Carga carpeta/lambda_function.py con un nombre propio,
    para que los dos lambda_function.py no se confundan."""
    ruta = RAIZ / carpeta / "lambda_function.py"
    spec = importlib.util.spec_from_file_location(f"{carpeta}_lambda", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture
def verificador():
    return cargar("verificador")


@pytest.fixture
def alertas():
    return cargar("alertas")

@pytest.fixture
def estado():
    return cargar("estado")