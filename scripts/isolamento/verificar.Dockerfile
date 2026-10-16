FROM python:3.12-slim
WORKDIR /repo
COPY apps/api/requirements.txt /tmp/api.txt
COPY data/requirements.txt /tmp/dados.txt
RUN pip install --no-cache-dir -r /tmp/api.txt -r /tmp/dados.txt
COPY apps/api apps/api
COPY data data
COPY scripts/isolamento scripts/isolamento
CMD ["python", "scripts/isolamento/verificar.py"]
