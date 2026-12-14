import os

import boto3
from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeDeserializer

tabla = boto3.resource("dynamodb").Table(os.environ["TABLA"])
sns = boto3.client("sns")
TOPIC_ARN = os.environ["TOPIC_ARN"]
UMBRAL = int(os.environ.get("UMBRAL_ALERTA", "3"))
deserializar = TypeDeserializer().deserialize


def convertir(imagen):
    """Pasa del formato del stream ({'S': ...}) a un diccionario normal."""
    return {clave: deserializar(valor) for clave, valor in imagen.items()}


def buscar_anteriores(url, ts, cantidad):
    """Los 'cantidad' registros anteriores del mismo sitio, del más nuevo al más viejo."""
    resp = tabla.query(
        KeyConditionExpression=Key("url").eq(url) & Key("ts").lt(ts),
        ScanIndexForward=False,
        Limit=cantidad,
    )
    return resp["Items"]


def construir_alerta(anteriores, nuevo, umbral):
    """Decide si hay que avisar. Devuelve (asunto, mensaje) o None.
    'anteriores' va del más nuevo al más viejo. Función pura."""
    if len(anteriores) < umbral:
        return None  # sin historial suficiente para decidir

    ultimos = anteriores[:umbral]

    if not nuevo["arriba"]:
        # Caída confirmada: los (umbral - 1) anteriores también fallaron y justo antes estaba arriba.
        # Así se avisa una sola vez, en el fallo número 'umbral'.
        fallos_previos = all(not r["arriba"] for r in ultimos[: umbral - 1])
        antes_arriba = ultimos[umbral - 1]["arriba"]
        if not (fallos_previos and antes_arriba):
            return None

        asunto = f"[CAIDO] {nuevo['url']}"
        mensaje = (
            "🔴 El sitio no está respondiendo.\n\n"
            f"URL: {nuevo['url']}\n"
            f"Confirmado tras {umbral} revisiones fallidas seguidas.\n"
            f"Hora (UTC): {nuevo['ts']}\n"
            f"Tipo de fallo: {nuevo['tipo_fallo']}\n"
            f"Código: {nuevo['codigo']}\n"
            f"Error: {nuevo['error']}"
        )
    else:
        # Recuperación: solo si veníamos de una caída confirmada
        if not all(not r["arriba"] for r in ultimos):
            return None

        asunto = f"[RECUPERADO] {nuevo['url']}"
        mensaje = (
            "🟢 El sitio volvió a responder.\n\n"
            f"URL: {nuevo['url']}\n"
            f"Hora (UTC): {nuevo['ts']}\n"
            f"Código: {nuevo['codigo']}\n"
            f"Tiempo de respuesta: {nuevo['total_ms']} ms"
        )

    return asunto[:100], mensaje


def lambda_handler(event, context):
    for record in event["Records"]:
        if record["eventName"] != "INSERT":
            continue  # ignorar borrados del TTL

        nuevo = convertir(record["dynamodb"]["NewImage"])
        anteriores = buscar_anteriores(nuevo["url"], nuevo["ts"], UMBRAL)

        alerta = construir_alerta(anteriores, nuevo, UMBRAL)
        if alerta is None:
            continue

        asunto, mensaje = alerta
        sns.publish(TopicArn=TOPIC_ARN, Subject=asunto, Message=mensaje)
        print({"alerta": asunto, "ts": nuevo["ts"]})