# BNC Integration Service

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker)

Microservicio en Python para la integración con la API de Pagos Electrónicos del Banco Nacional de Crédito (BNC). Este proyecto proporciona una solución robusta para automatizar la validación de pagos y otras operaciones bancarias, exponiendo la funcionalidad a través de una API RESTful segura (FastAPI) y una interfaz de pruebas interactiva (Streamlit).

## 🚀 Características Principales

-   **Cliente de API Completo:** Implementación de los principales endpoints de la API del BNC, incluyendo validación P2P, emisión C2P, consultas de saldo e historial.
-   **Criptografía Compatible:** Lógica de cifrado (AES) y hashing (SHA256) replicada para ser 100% compatible con los requerimientos del banco.
-   **Gestión de Sesiones en Caché:** Sistema automático de caché para la `WorkingKey` diaria, optimizando el rendimiento y reduciendo peticiones de autenticación innecesarias.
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
    git clone https://github.com/tu_usuario/tu_repositorio.git
    cd tu_repositorio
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

4.  **Configura las credenciales:**
    Crea un archivo `.env` en la raíz del proyecto y añade tus credenciales. **Nunca subas este archivo a Git.**
    ```env
    # Credenciales de Autenticación BNC
    BNC_CLIENT_GUID="TU_GUID_DE_CLIENTE_AQUI"
    BNC_MASTER_KEY="TU_CLAVE_MAESTRA_AQUI"

    # Datos de Identificación de la Cuenta BNC
    BNC_ACCOUNT_NUMBER="TU_NUMERO_DE_CUENTA_AQUI"
    BNC_CLIENT_ID="TU_RIF_O_CEDULA_AQUI"

    # Clave de API para el microservicio interno
    INTERNAL_API_KEY="GENERA_UNA_CLAVE_SECRETA_LARGA_Y_ALEATORIA"
    ```

### 2. Ejecutar el Dashboard de Pruebas (Streamlit)

Para probar la funcionalidad de forma interactiva en tu máquina local:
```bash
streamlit run ui.py