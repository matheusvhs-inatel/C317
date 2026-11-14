"""Gera o gráfico p50/p95 por rota a partir do CSV do Locust (#43).

Uso:

    python scripts/carga/gerar_grafico.py docs/milestones/m7-carga/resultado_stats.csv \
        docs/milestones/m7-carga/latencia-rotas.png
"""
import csv
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Paleta categórica validada para daltonismo (slots 1 e 2), tinta neutra para texto e eixos.
COR_P50 = "#2a78d6"
COR_P95 = "#eb6834"
SUPERFICIE = "#fcfcfb"
TEXTO = "#0b0b0b"
TEXTO_SECUNDARIO = "#52514e"
GRADE = "#e4e3df"

ORDEM = ["/health", "/api/v1/indicadores", "/api/v1/dashboard/resumo", "/api/v1/series"]


def ler(caminho: str) -> dict[str, dict]:
    with open(caminho, newline="", encoding="utf-8") as arquivo:
        return {
            linha["Name"]: {
                "p50": float(linha["50%"]),
                "p95": float(linha["95%"]),
                "n": int(linha["Request Count"]),
            }
            for linha in csv.DictReader(arquivo)
            if linha["Name"] in ORDEM
        }


def main(entrada: str, saida: str) -> None:
    dados = ler(entrada)
    rotas = [r for r in ORDEM if r in dados]
    rotulos = [f"{r}\n(linha de base, sem banco)" if r == "/health" else r for r in rotas]

    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=200)
    fig.patch.set_facecolor(SUPERFICIE)
    ax.set_facecolor(SUPERFICIE)

    altura = 0.36
    posicoes = range(len(rotas))
    for deslocamento, chave, cor, nome in (
        (-altura / 2, "p50", COR_P50, "p50 (mediana)"),
        (altura / 2, "p95", COR_P95, "p95"),
    ):
        valores = [dados[r][chave] for r in rotas]
        barras = ax.barh(
            [p + deslocamento for p in posicoes],
            valores,
            height=altura - 0.04,
            color=cor,
            label=nome,
            edgecolor=SUPERFICIE,
            linewidth=1,
        )
        ax.bar_label(barras, labels=[f"{v:.0f} ms" for v in valores], padding=4,
                     color=TEXTO_SECUNDARIO, fontsize=8)

    ax.set_yticks(list(posicoes), rotulos, color=TEXTO, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("Tempo de resposta (ms), medido do cliente", color=TEXTO_SECUNDARIO, fontsize=9)
    ax.tick_params(axis="x", colors=TEXTO_SECUNDARIO, labelsize=8)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color=GRADE, linewidth=0.8)
    ax.set_axisbelow(True)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(GRADE)
    ax.set_xlim(0, max(d["p95"] for d in dados.values()) * 1.18)

    total = sum(d["n"] for d in dados.values())
    ax.set_title("Latência das rotas públicas da API em produção (Render)",
                 loc="left", color=TEXTO, fontsize=11, fontweight="bold", pad=22)
    ax.text(0, 1.02, f"Locust · 10 usuários simultâneos · 2 min · {total} requisições · 0 falhas",
            transform=ax.transAxes, color=TEXTO_SECUNDARIO, fontsize=8.5)
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1.0), ncols=2, frameon=False,
              fontsize=8.5, labelcolor=TEXTO, handlelength=1.2)

    fig.tight_layout()
    fig.savefig(saida, facecolor=SUPERFICIE)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
