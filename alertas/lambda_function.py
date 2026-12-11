import os

import boto3
from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeDeserializer

tabla = boto3.resource("dynamodb").Table(os.environ["TABLA"])
sns = boto3.client("sns")
TOPIC_ARN = os.environ["TOPIC_ARN"]
deserializar = TypeDeserializer().deserialize


def convertir(imagen):
    """Pasa del formato del stream ({'S': ...}) a un diccionario normal."""
    return {clave: deserializar(valor) for clave, valor in imagen.items()}


def buscar_anterior(url, ts):
    """El registro inmediatamente anterior del mismo sitio (lectura de 1 solo ítem)."""
    resp = tabla.query(
        KeyConditionExpression=Key("url").eq(url) & Key("ts").lt(ts),
        ScanIndexForward=False,  # del más nuevo al más viejo
        Limit=1,
    )
    items = resp["Items"]
    return items[0] if items else None


def construir_alerta(previo, nuevo):
    """Decide si hay que avisar. Devuelve (asunto, mensaje) o None.
    Función pura: no habla con DynamoDB ni con SNS, por eso es fácil de probar."""
    if previo is None or previo["arriba"] == nuevo["arriba"]:
        return None

    if not nuevo["arriba"]:
        asunto = f"[RECUPERADO] {nuevo['url']}"
        mensaje = (
            "🟢 El sitio volvió a responder.\n\n"
            f"URL: {nuevo['url']}\n"
            f"Hora (UTC): {nuevo['ts']}\n"
            f"Código: {nuevo['codigo']}\n"
            f"Tiempo de respuesta: {nuevo['total_ms']} ms"
        )
    else:
        asunto = f"[CAIDO] {nuevo['url']}"
        mensaje = (
            "🔴 El sitio no está respondiendo.\n\n"
            f"URL: {nuevo['url']}\n"
            f"Hora (UTC): {nuevo['ts']}\n"
            f"Tipo de fallo: {nuevo['tipo_fallo']}\n"
            f"Código: {nuevo['codigo']}\n"
            f"Error: {nuevo['error']}"
        )

    return asunto[:100], mensaje


def lambda_handler(event, context):
    for record in event["Records"]:
        if record["eventName"] != "INSERT":
            continue  # ignorar borrados del TTL

        nuevo = convertir(record["dynamodb"]["NewImage"])
        previo = buscar_anterior(nuevo["url"], nuevo["ts"])

        alerta = construir_alerta(previo, nuevo)
        if alerta is None:
            continue

        asunto, mensaje = alerta
        sns.publish(TopicArn=TOPIC_ARN, Subject=asunto, Message=mensaje)
        print({"alerta": asunto, "ts": nuevo["ts"]})