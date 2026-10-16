# Imagem da API para o deploy (Render free tier). O container é descartável: todo o estado está
# no Postgres, então reiniciar, hibernar ou trocar de hospedagem não perde nada.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN useradd --create-home --uid 1000 api
USER api

# A hospedagem informa a porta em $PORT; 8000 é o padrão para rodar o container localmente.
# --proxy-headers: o TLS termina no proxy da hospedagem, que repassa o esquema e o IP original.
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
