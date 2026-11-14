# Teste de carga nas rotas públicas — #43

Executado em 09/11/2026, das 12:02 às 12:04 UTC, contra a API em produção
(`observatorio-turismo-api.onrender.com`, Render plano free, região Virginia; banco Supabase
us-east-1). O cliente rodou de Santa Rita do Sapucaí. O teste só faz `GET` em rotas públicas
de leitura: não escreve nada no banco e não usa credenciais.

## Status

| Etapa | Situação |
|---|---|
| Script Locust em `/series`, `/indicadores` e `/dashboard/resumo` | ✅ Feito |
| Carga na produção e p50/p95 do lado do cliente | ✅ Feito (resultados abaixo) |
| Gráfico dos resultados para o relatório | ✅ Feito ([`latencia-rotas.png`](latencia-rotas.png)) |
| Tempo da consulta no PostgreSQL (`EXPLAIN ANALYZE`), para comparar com a meta de ~20 ms | ⏳ **Pendente.** O script está pronto, falta rodar e registrar o resultado |

**O que falta:**

1. Rodar [`scripts/carga/medir_consultas.py`](../../../scripts/carga/medir_consultas.py) com
   `DATABASE_URL` do banco de produção (ver [Reproduzir](#reproduzir)). O script gera
   `consultas.json` nesta pasta.
2. Atualizar o item 4 de [Leitura dos números](#leitura-dos-números) e a
   [Conclusão](#conclusão) com o p50/p95 medido. Isso confirma ou descarta a hipótese de que o
   custo do lado do servidor vem da CPU do Render e não da consulta.

Até lá, a comparação com a meta de ~20 ms continua **em aberto**. Os números de latência abaixo
são medidos do cliente e incluem rede e API.

## Cenário

- **Ferramenta:** Locust 2.47 ([`scripts/carga/locustfile.py`](../../../scripts/carga/locustfile.py)).
- **Carga:** 10 usuários simultâneos, entrando 2 por segundo, durante 2 minutos. Cada usuário
  espera de 1 a 3 s entre requisições, imitando uma pessoa navegando no portal.
- **Mistura de rotas:** `/series` com peso 3 (um indicador sorteado entre os 6 publicados),
  `/indicadores` e `/dashboard/resumo` com peso 2, e `/health` com peso 1.
- **Aquecimento:** antes da medição, três chamadas a `/health` confirmaram que o serviço estava
  acordado. Assim o arranque a frio do plano free (23 s medidos em 09/11) não entra nos
  percentis.
- **Linha de base:** o `/health` responde sem consultar o banco. A latência dele mede só a rede
  entre o cliente e o Render, e a diferença para as outras rotas mostra o custo que fica do lado
  do servidor.

## Resultados

![Latência p50/p95 por rota](latencia-rotas.png)

| Rota | Requisições | Falhas | p50 | p95 | p99 | Mínimo | Resposta média |
|---|---:|---:|---:|---:|---:|---:|---:|
| `/health` (linha de base) | 48 | 0 | 150 ms | 200 ms | 460 ms | 142 ms | 15 B |
| `/api/v1/indicadores` | 93 | 0 | 500 ms | 740 ms | 1.500 ms | 484 ms | 2,3 kB |
| `/api/v1/dashboard/resumo` | 112 | 0 | 500 ms | 760 ms | 7.200 ms | 486 ms | 0,6 kB |
| `/api/v1/series` | 166 | 0 | 610 ms | 750 ms | 1.200 ms | 486 ms | 17,4 kB |
| **Total** | **419** | **0** | 500 ms | 740 ms | 1.200 ms | | |

Vazão média de 3,5 req/s. Os dados brutos estão em [`resultado_stats.csv`](resultado_stats.csv)
e a evolução a cada segundo em [`resultado_stats_history.csv`](resultado_stats_history.csv).

## Leitura dos números

1. **Disponibilidade:** 0 falhas em 419 requisições. A API sustentou a carga de 10 usuários
   simultâneos sem erro, e o p95 de todas as rotas públicas ficou abaixo de 0,8 s.
2. **Rede:** cerca de 150 ms de cada resposta é ida e volta entre o Brasil e a Virgínia. Esse
   custo não depende da aplicação e não sumiria sem hospedagem na América do Sul. O Render não
   tem essa região (ver `render.yaml`).
3. **Lado do servidor:** mesmo no melhor caso (mínimo), as rotas com banco gastam cerca de
   **340 ms a mais** que o `/health`. Com a rede descontada, isso fica muito acima dos ~20 ms que
   a arquitetura prevê para a leitura no serving (`docs/arquitetura.md` §2).
4. **De onde vem esse custo:** a API e o banco estão na mesma região, então a culpa não é de
   uma consulta cruzando o oceano. Duas pistas apontam para a CPU do plano free do Render
   (0,1 vCPU) e não para o PostgreSQL:
   - O tempo cresce com o tamanho da resposta. `/series` (17 kB) tem p50 110 ms acima de
     `/indicadores` (2,3 kB), mesmo lendo tabelas igualmente pequenas. Isso combina com o custo
     de montar e serializar os objetos Pydantic numa CPU limitada.
   - O piso é quase constante (484–486 ms nas três rotas), o que sugere um custo fixo por
     requisição (sessão, `pool_pre_ping`, validação) e não variação de consulta.

   Essa é uma **hipótese ainda não confirmada**. O teste do cliente não separa o tempo de CPU do
   tempo do banco. Para medir só a consulta,
   [`scripts/carga/medir_consultas.py`](../../../scripts/carga/medir_consultas.py) roda as
   mesmas consultas das rotas com `EXPLAIN ANALYZE` (somente leitura) e grava p50/p95 do tempo
   de execução no PostgreSQL. Esse é o número que se compara aos 20 ms (pendente, ver
   [Status](#status)).
5. **Picos isolados:** o `/dashboard/resumo` teve uma requisição de 9,4 s e outra perto de
   7,2 s, que puxam o p99. Foram casos isolados, sem erro, e o p95 continua em 760 ms. A causa
   provável é o pooler do Supabase reciclando uma conexão ociosa ou uma limitação momentânea de
   CPU no Render.

## Conclusão

O site em produção atende com folga a carga esperada de um portal municipal (0 falhas e p95
abaixo de 0,8 s com 10 usuários simultâneos). Do ponto de vista do usuário, a latência é
dominada pela rede até os EUA e por cerca de 340 ms de custo do lado do servidor. Se a medição
pendente com `EXPLAIN ANALYZE` mostrar consultas dentro dos ~20 ms, esse custo é da CPU do
plano gratuito e não da leitura no serving. Nesse caso, o caminho é um plano com CPU dedicada,
sem mudar a arquitetura: o modelo de espelho de leitura é o que mantém as consultas simples.

## Reproduzir

Na raiz do repositório:

```bash
python -m venv scripts/carga/.venv
scripts/carga/.venv/Scripts/python -m pip install -r scripts/carga/requirements.txt   # Linux/macOS: .venv/bin/

# Acordar o serviço antes de medir (o plano free dorme após 15 min sem tráfego)
curl -s https://observatorio-turismo-api.onrender.com/health

scripts/carga/.venv/Scripts/python -m locust -f scripts/carga/locustfile.py \
    --host https://observatorio-turismo-api.onrender.com \
    --headless -u 10 -r 2 -t 2m --csv docs/milestones/m7-carga/resultado --only-summary

scripts/carga/.venv/Scripts/python scripts/carga/gerar_grafico.py \
    docs/milestones/m7-carga/resultado_stats.csv docs/milestones/m7-carga/latencia-rotas.png
```

Medição das consultas no PostgreSQL (pendente). Precisa do `DATABASE_URL` em `apps/api/.env`
e roda só leitura:

```bash
set -a && . apps/api/.env && set +a
apps/api/.venv/Scripts/python scripts/carga/medir_consultas.py > docs/milestones/m7-carga/consultas.json
```

Se o Windows bloquear a DLL compilada do gevent (usado pelo Locust), defina `PURE_PYTHON=1`
antes do comando do Locust para usar a implementação em Python puro.

Mantenha a carga leve: o alvo é a produção compartilhada (Render free e Supabase). Não aumente
usuários ou duração sem combinar com a equipe.
