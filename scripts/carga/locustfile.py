"""Teste de carga das rotas públicas de leitura (#43).

Simula visitantes do portal: o catálogo e o resumo abrem a página inicial, e cada
gráfico consulta /series de um indicador. O /health entra como linha de base: ele
responde sem consultar o banco, então a diferença entre a latência de uma rota e a
do /health estima o custo da leitura no serving, descontada a rede.

Só faz GET. Uso (ver docs/milestones/m7-carga/README.md):

    locust -f scripts/carga/locustfile.py --host https://observatorio-turismo-api.onrender.com \
        --headless -u 10 -r 2 -t 2m --csv docs/milestones/m7-carga/resultado
"""
import random

from locust import HttpUser, between, task

# IDs publicados em serving.indicador; o /series aceita qualquer um.
INDICADORES = (
    "visitantes",
    "leitos",
    "ocupacao_media",
    "meios_hospedagem",
    "empregos_turismo",
    "empresas_turismo",
)


class Visitante(HttpUser):
    # Pausa de leitor: quem abre o portal não dispara requisições em rajada contínua.
    wait_time = between(1, 3)

    @task(3)
    def series(self):
        self.client.get(
            "/api/v1/series",
            params={"indicador": random.choice(INDICADORES)},
            name="/api/v1/series",
        )

    @task(2)
    def indicadores(self):
        self.client.get("/api/v1/indicadores")

    @task(2)
    def resumo(self):
        self.client.get("/api/v1/dashboard/resumo")

    @task(1)
    def health(self):
        self.client.get("/health")
