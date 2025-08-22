# --- Etapa 1: Construcción (Builder) ---
FROM python:3.11 as builder

# --- PASO DE SEGURIDAD: Actualizar paquetes del SO para parchear vulnerabilidades ---
# Esto descarga la lista de paquetes más reciente y luego instala las actualizaciones.
RUN apt-get update && apt-get upgrade -y

WORKDIR /app

COPY requirements.txt .

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir -r requirements.txt

# --- Etapa 2: Producción (Final) ---
FROM python:3.11-slim

# --- PASO DE SEGURIDAD: Actualizar también los paquetes de la imagen final ---
RUN apt-get update && apt-get upgrade -y && \
    # Limpiar la caché de apt para mantener la imagen pequeña
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY ./bnc_client ./bnc_client
COPY api.py .

ENV PATH="/opt/venv/bin:$PATH"

RUN adduser --disabled-password --gecos "" appuser
USER appuser

EXPOSE 8000

CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]