# Centinela

**Monitor de disponibilidad serverless sobre AWS.** Centinela revisa una lista de sitios web cada minuto, guarda el historial, envía una alerta por correo cuando un sitio se cae (y otra cuando vuelve) y publica una página de estado pública con la disponibilidad de los últimos 30 días.

Toda la infraestructura está definida con **Terraform** y se despliega automáticamente con **GitHub Actions** usando **OIDC**, sin llaves de AWS guardadas en ningún lado.

🔗 **Página de estado en vivo:** https://TU-DISTRIBUCION.cloudfront.net

![Página de estado de Centinela](docs/captura-estado.png)

---

## Arquitectura

```mermaid
flowchart LR
    EB1[EventBridge Scheduler<br/>cada minuto] --> V[Lambda<br/>verificador]
    V -->|revisa en paralelo| SITIOS((Sitios web))
    V -->|PutItem| R[(DynamoDB<br/>resultados)]
    V -->|UpdateItem ADD| D[(DynamoDB<br/>diario)]
    R -->|Stream INSERT| A[Lambda<br/>alertas]
    A -->|Query: registro anterior| R
    A -->|solo si cambia el estado| SNS[SNS] --> MAIL[📧 Correo]

    EB2[EventBridge Scheduler<br/>cada 10 min] --> E[Lambda<br/>estado]
    E -->|Query| D
    E -->|Query: estado actual| R
    E -->|index.html| S3[(S3 privado)] --> CF[CloudFront] --> WEB[🌐 Página pública]

    CW[CloudWatch Alarms] -.->|errores / sin ejecuciones| SNS
```

| Componente | Qué hace |
|---|---|
| **Verificador** | Cada minuto revisa todos los sitios en paralelo (`ThreadPoolExecutor`). Distingue `network_error` (DNS, conexión, TLS, timeout) de `http_error` (4xx/5xx). Guarda cada resultado y suma el resumen del día. |
| **Alertas** | Reacciona a cada registro nuevo vía DynamoDB Streams. Compara con el registro anterior del mismo sitio y solo avisa cuando el estado **cambia**. |
| **Estado** | Cada 10 minutos genera una página HTML estática con el estado actual y la disponibilidad de 30 días, y la publica en S3 detrás de CloudFront. |
| **Alarmas** | Avisan si Centinela mismo falla (métrica `Errors`) o si el verificador deja de ejecutarse (métrica `Invocations`, *dead man's switch*). |

---

## Stack

- **AWS:** Lambda, DynamoDB (+ Streams y TTL), EventBridge Scheduler, SNS, CloudWatch (logs y alarmas), S3, CloudFront, IAM
- **Código:** Python 3.15, boto3
- **Infraestructura como código:** Terraform, con estado remoto en S3 y bloqueo nativo
- **CI/CD:** GitHub Actions + OIDC (credenciales temporales, sin llaves)
- **Tests:** pytest, con *mocks* para no depender de la red ni de AWS

---

## Decisiones de diseño

**Claves de DynamoDB diseñadas según la consulta.** La tabla `resultados` usa `url` como clave de partición y `ts` (fecha ISO) como clave de ordenación. "El registro anterior de este sitio" o "los últimos 30 días de este sitio" son consultas de rango que leen solo lo necesario, sin importar el tamaño de la tabla.

**Pre-agregación para la página de estado.** Calcular la disponibilidad de 30 días leyendo cada registro implicaría ~43.000 lecturas por sitio, algo inviable con 1 unidad de lectura aprovisionada. En su lugar, el verificador mantiene un contador diario por sitio (`UpdateItem` con `ADD`, atómico) en la tabla `diario`. La página de estado lee como máximo 30 registros por sitio.

**Alertas solo por cambio de estado.** Avisar en cada revisión fallida generaría un correo por minuto durante una caída (fatiga de alertas). Centinela avisa una vez al caer y otra al recuperarse.

**Arquitectura dirigida por eventos.** El verificador no sabe que existen las alertas: solo escribe en la tabla. Si las alertas fallan, las verificaciones continúan.

**Mínimo privilegio en cada rol.** Cada Lambda tiene su propio rol con las acciones exactas sobre los recursos exactos. Por ejemplo, el verificador solo puede hacer `PutItem` en `resultados` y `UpdateItem` en `diario`; la Lambda de estado solo puede escribir el archivo `index.html`. Las políticas referencian los recursos de Terraform directamente, sin ARN escritos a mano.

**OIDC en lugar de llaves.** GitHub Actions obtiene credenciales temporales (1 hora) a través de OIDC. La confianza del rol está restringida a este repositorio y a la rama `main`, usando los identificadores permanentes de la cuenta y del repo.

**El pipeline no puede modificar sus propios permisos.** El rol de GitHub Actions y su política viven en una configuración de Terraform aparte (`infra/bootstrap/`), que se aplica manualmente. Además, el rol se llama `github-actions-centinela` y no `centinela-*`, para quedar fuera del patrón de recursos que el propio pipeline puede administrar.

**Reintentos controlados.** Los reintentos asíncronos están desactivados (en un minuto llega la siguiente revisión) y la conexión con el stream tiene reintentos limitados, para que un error no bloquee el procesamiento de los eventos siguientes.

---

## Costo

**~$0 al mes**, dentro de los límites siempre gratuitos de AWS: unas 43.000 ejecuciones del verificador al mes (de 1 millón gratis), DynamoDB en modo aprovisionado con 1 unidad, y CloudFront para una página estática.

Trampas de costo evitadas a propósito:

- **Sin VPC en las Lambdas:** evita NAT Gateways (~$30/mes).
- **DynamoDB aprovisionado** en lugar de bajo demanda, y **sin escalado automático** (que crea alarmas adicionales).
- **TTL** en las tablas: el historial se borra solo (30 días en `resultados`, 40 en `diario`).
- **Retención de logs de 7 días**, en lugar de guardarlos para siempre.
- **Página estática cacheada:** las visitas no tocan DynamoDB.

---

## Lecciones aprendidas

- **Los valores por defecto de la consola no son seguros por defecto.** Al crear la primera Lambda desde la consola, AWS le asignó un rol con `PowerUserAccess`, con permisos sobre casi toda la cuenta. Lo detecté revisando el rol, lo reemplacé por uno de mínimo privilegio y desde entonces todo se define en Terraform.
- **El timeout de Lambda debe ser mayor que el timeout interno.** Con el timeout por defecto (3 s), AWS mataba la función antes de que el código pudiera registrar que un sitio estaba lento: no quedaba ningún dato. Además, el `timeout` de `urllib` aplica por operación (conectar, leer), no al total, así que el margen tiene que cubrir varias operaciones.
- **Un sitio caído es un dato, no un error del programa.** Los fallos de los sitios se capturan y se guardan como resultados; solo los fallos de Centinela mismo cuentan como errores en las métricas.
- **El formato del `sub` de OIDC en GitHub incluye identificadores permanentes** (`usuario@ID/repo@ID`). La confianza del rol fallaba hasta que inspeccioné el token real desde el workflow.
- **El pipeline bloqueó un bug real.** Un cambio que invertía la lógica de las alertas llegó a `main`; los tests fallaron y el despliegue nunca se ejecutó.
- **Hay que ver fallar a los tests.** Cada test se validó introduciendo a propósito el error que debía detectar.

---

## Limitaciones y mejoras pendientes

- **Permisos de CloudFront del pipeline:** los ARN de las distribuciones son IDs aleatorios y no se pueden limitar por prefijo de nombre. La mejora es restringirlos con permisos basados en etiquetas (`Proyecto = centinela`).
- **Vigilancia desde una sola región:** la Lambda corre en `us-east-2`, muy cerca de la red de AWS. La latencia que ve un usuario en otro país es distinta. Un monitor profesional revisa desde varias regiones.
- **Agregar o quitar sitios requiere un commit** (GitOps). Un panel de administración necesitaría una API con autenticación y validación, para que nadie pueda usar Centinela para golpear sitios ajenos o disparar los costos.
- **Los días de la página de estado son en UTC.**

---

## Estructura del repositorio

```
centinela/
├── verificador/        # Lambda que revisa los sitios
├── alertas/            # Lambda que envía las alertas
├── estado/             # Lambda que genera la página de estado
├── tests/              # pytest
├── pruebas/            # registros de ejemplo para probar las alertas
├── infra/              # Terraform de toda la infraestructura
│   └── bootstrap/      # rol de GitHub Actions (se aplica manualmente)
└── .github/workflows/  # pipeline: tests → plan → apply
```

---

## Cómo desplegarlo

1. **Estado remoto:** crear un bucket de S3 con versionado para el estado de Terraform y poner su nombre en los `versions.tf`.
2. **Bootstrap (una sola vez, manual):** en `infra/bootstrap/`, ajustar el repositorio en la condición del `sub` y ejecutar `terraform apply`. Esto crea el rol que usará GitHub Actions.
3. **GitHub:** en *Settings → Secrets and variables → Actions*, crear la variable `AWS_ROLE_ARN` (el ARN del rol del paso 2) y el secret `CORREO_ALERTAS`.
4. **Sitios:** editar la lista `sitios` en `infra/variables.tf`.
5. **Push a `main`:** el pipeline corre los tests y, si pasan, ejecuta `terraform plan` y `terraform apply`.
6. **Confirmar la suscripción** desde el correo que envía SNS.

Para correr los tests localmente:

```bash
python -m venv .venv
source .venv/bin/activate   # en Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -v
```