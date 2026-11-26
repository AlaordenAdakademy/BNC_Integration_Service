# BNC Integration Service

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python)![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi)![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit)![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker)

Microservicio en Python para la integración con la API de Pagos Electrónicos del Banco Nacional de Crédito (BNC). Este proyecto proporciona una solución robusta para automatizar la validación de pagos y otras operaciones bancarias, exponiendo la funcionalidad a través de una API RESTful segura (FastAPI) y una interfaz de pruebas interactiva (Streamlit).

## 🚀 Características Principales

-   **Cliente de API Completo:** Implementación de los principales endpoints de la API del BNC, incluyendo validación P2P, emisión C2P, consultas de saldo e historial.
-   **Criptografía Compatible:** Lógica de cifrado (AES) y hashing (SHA256) replicada para ser 100% compatible con los requerimientos del banco.
-   **Gestión de Sesiones en Caché:** Sistema automático de caché para la `WorkingKey` diaria, optimizando el rendimiento y reduciendo peticiones de autenticación innecesarias.
-   **Soporte Multi-Entorno:** Configuración flexible para apuntar a los entornos de desarrollo o producción del BNC a través de variables de entorno.
-   **Microservicio RESTful:** Una API segura construida con **FastAPI** para integrar la lógica del BNC en otros sistemas, como **n8n**.
-   **Dashboard de Pruebas:** Una interfaz web interactiva construida con **Streamlit** para probar cada endpoint de forma visual y rápida.
-   **Listo para Despliegue:** Configuración de **Docker** incluida para un despliegue fácil, seguro y consistente.

## 🛠️ Configuración y Ejecución

### Requisitos Previos

-   Python 3.11+
-   Docker y Docker Compose (recomendado)
-   Una cuenta en [Railway.app](https://railway.app) o una plataforma similar para el despliegue.

### 1. Configuración del Entorno Local

1.  **Clona el repositorio:**
    ```bash
    git clone https://github.com/AlaordenAdakademy/BNC_Integration_Service.git
    cd BNC_Integration_Service
    ```

2.  **Crea y activa un entorno virtual:**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Instala las dependencias:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configura las variables de entorno:**
    Crea un archivo `.env` en la raíz del proyecto y añade tus credenciales. **Nunca subas este archivo a Git.**

    ```env
    # Credenciales de Autenticación BNC
    BNC_CLIENT_GUID="TU_GUID_DE_CLIENTE_AQUI"
    BNC_MASTER_KEY="TU_CLAVE_MAESTRA_AQUI"

    # Datos de Identificación de la Cuenta BNC
    BNC_ACCOUNT_NUMBER="TU_NUMERO_DE_CUENTA_AQUI"
    BNC_CLIENT_ID="TU_RIF_O_CEDULA_AQUI"
    BNC_TERMINAL_ID="TU_TERMINAL_C2P_AQUI"

    # Clave de API para el microservicio interno y firma HMAC-SHA256
    INTERNAL_API_KEY="GENERA_UNA_CLAVE_SECRETA_LARGA_Y_ALEATORIA"

    # Entorno de la API del BNC ("development" o "production")
    # development -> apunta a https://servicios.bncenlinea.com:16500/api
    # production  -> apunta a https://servicios.bncenlinea.com:16000/api
    BNC_ENVIRONMENT="development"
    BNC_VERIFY_SSL="true"
    ```

### Endpoints C2P y Seguridad
- `POST /send-c2p` y `POST /reverse-c2p`: requieren `X-API-Key`, firma HMAC-SHA256 (`X-BNC-Timestamp` + `X-BNC-Signature` sobre `"{ts}." + raw_body`) e idempotencia (`X-Idempotency-Key`) anti-doble-débito.
- `GET /health`: chequeo rápido de disponibilidad.
- En `BNC_ENVIRONMENT=production`, `/docs`, `/redoc` y `/openapi.json` se deshabilitan por defecto (`ENABLE_DOCS=true` para habilitarlos).
    
    **Nota importante:** La variable `BNC_ENVIRONMENT` controla a qué URL de la API del BNC se conectará la aplicación. Para pruebas locales, usa `development`. Cuando despliegues la aplicación en un servidor de producción, asegúrate de establecer esta variable a `production`.

### 2. Ejecutar con Docker

Usar Docker es la forma recomendada para ejecutar la API de FastAPI, ya que crea un entorno consistente y aislado. Asegúrate de tener el archivo `.env` configurado como se describe en el paso 1.

1.  **Construye la imagen de Docker:**
    Desde la raíz del proyecto, ejecuta el siguiente comando. Esto leerá el `Dockerfile` y empaquetará la aplicación en una imagen llamada `bnc-service`.
    ```bash
    docker build -t bnc-service .
    ```

2.  **Inicia el contenedor:**
    Una vez construida la imagen, inicia un contenedor a partir de ella.
    ```bash
    docker run -d -p 8000:8000 --name bnc-api-container --env-file ./.env bnc-service
    ```

    Desglose del comando:
    -   `-d`: Ejecuta el contenedor en modo "detached" (en segundo plano).
    -   `-p 8000:8000`: Mapea el puerto 8000 de tu máquina local al puerto 8000 del contenedor (donde se ejecuta FastAPI).
    -   `--name bnc-api-container`: Le da un nombre fácil de recordar al contenedor.
    -   `--env-file ./.env`: **(Importante)** Carga todas las variables de tu archivo `.env` en el contenedor.
    -   `bnc-service`: El nombre de la imagen que quieres usar.

3.  **Verifica el funcionamiento:**
    -   Para ver los logs de la aplicación en tiempo real:
        ```bash
        docker logs -f bnc-api-container
        ```
    -   Para detener el contenedor:
        ```bash
        docker stop bnc-api-container
        ```

    Una vez que el contenedor esté en ejecución, la API RESTful estará disponible en `http://localhost:8000`. Puedes interactuar con ella usando herramientas como Postman, Insomnia o directamente desde `n8n`.

### 3. Ejecutar el Dashboard de Pruebas (Streamlit)

Para probar la funcionalidad de forma interactiva en tu máquina local:
```bash
streamlit run ui.py
```

### Ejecutar la API localmente (FastAPI)

Si prefieres ejecutar la API sin Docker durante el desarrollo puedes usar uvicorn:

```bash
# desde la raíz del proyecto, con el entorno virtual activado
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

La documentación automática de OpenAPI estará entonces disponible en:

- http://localhost:8000/docs  (interfaz Swagger UI)
- http://localhost:8000/redoc  (ReDoc)

Nota: asegúrate de tener el archivo `.env` configurado antes de arrancar la aplicación. No subas `.env` al repositorio.

### Licencia

Este proyecto está licenciado bajo la Licencia MIT — ver el archivo `LICENSE` en la raíz del repositorio para más detalles.
