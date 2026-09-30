"""Gera dados SIMULADOS no layout oficial da landing (data/README.md → Layout de cada tipo).

Sem acesso aos dados reais do Observatório (issue #5), estes CSVs dão ao pipeline, à API e ao
front uma série plausível para trabalhar. Nada aqui é dado real: estabelecimentos e CNPJs são
fictícios e os números saem de um modelo simples de tendência + sazonalidade + ruído.

Determinístico (semente fixa): rodar de novo produz exatamente os mesmos arquivos.

    python3 data/mock/gerar_mock.py            # escreve em data/mock/landing/
    cd data && .venv/bin/dbt build --vars '{landing_path: mock/landing}'
"""

import csv
import random
import shutil
from pathlib import Path

SEMENTE = 317
ANOS = range(2019, 2026)            # dados anuais: até o último ano fechado
ULTIMO_MES = (2026, 8)              # dados mensais: até o último mês fechado antes do M4
MESES = [(a, m) for a in range(2019, ULTIMO_MES[0] + 1) for m in range(1, 13)
         if (a, m) <= ULTIMO_MES]
SAIDA = Path(__file__).parent / "landing"

# Sazonalidade mensal de Santa Rita do Sapucaí: férias de julho, HackTown (agosto) e FETIN
# (outubro) puxam a demanda; dezembro/janeiro esvaziam com o recesso do Inatel e da ETE.
SAZONALIDADE = {1: 0.82, 2: 0.95, 3: 0.97, 4: 0.96, 5: 1.00, 6: 1.00,
                7: 1.08, 8: 1.22, 9: 1.00, 10: 1.15, 11: 1.00, 12: 0.80}


def efeito_pandemia(ano, mes):
    """Fator multiplicativo da pandemia: queda forte em 2020, recuperação ao longo de 2021."""
    if ano == 2020 and mes >= 4:
        return 0.35 if mes <= 7 else 0.55
    if ano == 2021:
        return 0.60 + 0.03 * mes  # 0,63 em janeiro → 0,96 em dezembro
    return 1.0


def tendencia(ano):
    """Crescimento de ~2% ao ano a partir de 2019."""
    return 1.02 ** (ano - 2019)


def br(valor, casas=1):
    """Formata no padrão de planilha brasileira: 1.234,5."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def escrever(tipo, nome, cabecalho, linhas):
    pasta = SAIDA / tipo
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / nome, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cabecalho)
        w.writerows(linhas)
    return len(linhas)


# ---------------------------------------------------------------------------- hospedagem
TIPOS_HOSPEDAGEM = ["Pousada", "Hotel", "Pousada", "Hostel", "Pousada", "Hotel Fazenda"]
NOMES = ["Ipê", "Sapucaí", "Serra Azul", "Vale", "Mantiqueira", "Jacarandá", "Araucária",
         "Cachoeira", "Colina", "Estação", "Primavera", "Horizonte", "Sabiá", "Quaresmeira",
         "Pinheiros", "Recanto", "Bela Vista", "Canto", "Lago", "Solar"]


def estabelecimentos(rng):
    """20 meios de hospedagem fictícios; alguns abrem depois de 2019 e um fecha na pandemia."""
    lista = []
    for i, nome in enumerate(NOMES, start=1):
        tipo = TIPOS_HOSPEDAGEM[i % len(TIPOS_HOSPEDAGEM)]
        leitos = rng.randint(40, 120) if tipo.startswith("Hotel") else rng.randint(10, 40)
        lista.append({
            "cnpj": f"00{i:06d}000100",  # começa com 00: nunca colide com CNPJ real emitido
            "nome": f"{tipo} {nome} (fictício)",
            "leitos": leitos,
            "base": rng.uniform(48, 66),
            "abre": 2019 if i <= 15 else rng.choice([2021, 2022, 2023]),
            "fecha": 2020 if i == 7 else None,
        })
    return lista


def gerar_hospedagem(rng):
    total = 0
    estabs = estabelecimentos(rng)
    for ano in sorted({a for a, _ in MESES}):
        linhas = []
        for mes in [m for a, m in MESES if a == ano]:
            for e in estabs:
                if ano < e["abre"] or (e["fecha"] and ano > e["fecha"]):
                    continue
                if rng.random() < 0.08:  # taxa de resposta: nem todo mês todo mundo informa
                    continue
                ocup = e["base"] * SAZONALIDADE[mes] * efeito_pandemia(ano, mes) * tendencia(ano)
                ocup = min(97.0, max(4.0, ocup + rng.gauss(0, 4)))
                leitos = e["leitos"] + (2 if ano >= 2023 and rng.random() < 0.3 else 0)
                linhas.append([f"{ano}-{mes:02d}", e["cnpj"], e["nome"], leitos, br(ocup)])
        total += escrever("hospedagem", f"hospedagem_{ano}_mock.csv",
                          ["periodo", "cnpj", "estabelecimento", "leitos", "ocupacao_pct"], linhas)
    return total


# ---------------------------------------------------------------------------- emprego / empresas
# (cnae, vínculos em 2019, empresas em 2019). Os dois últimos ficam fora do turismo de propósito:
# SRS é o Vale da Eletrônica, e o pipeline precisa separar o que é e o que não é turismo.
CNAES = [
    ("5510801", 180, 12),   # hotéis
    ("5590699", 45, 9),     # outros alojamentos
    ("5611201", 420, 88),   # restaurantes
    ("5611203", 160, 41),   # lanchonetes
    ("4929901", 35, 4),     # fretamento
    ("7911200", 22, 7),     # agências de viagem
    ("8230001", 30, 6),     # organização de eventos
    ("9329899", 40, 11),    # recreação e lazer
    ("4711302", 850, 23),   # supermercados — fora do turismo
    ("2610800", 2400, 38),  # componentes eletrônicos — fora do turismo
]


def gerar_setores(rng):
    emprego, empresas = [], []
    for ano in ANOS:
        fator = tendencia(ano) * (0.82 if ano == 2020 else 0.9 if ano == 2021 else 1.0)
        for cnae, vinc, emp in CNAES:
            emprego.append([str(ano), cnae, round(vinc * fator * rng.uniform(0.95, 1.05))])
            empresas.append([str(ano), cnae, max(1, round(emp * fator * rng.uniform(0.93, 1.07)))])
    return (escrever("emprego", "emprego_mock.csv", ["periodo", "cnae", "vinculos"], emprego),
            escrever("empresas", "empresas_mock.csv", ["periodo", "cnae", "empresas"], empresas))


# ---------------------------------------------------------------------------- fluxo
def gerar_fluxo(rng):
    linhas = []
    for ano, mes in MESES:
        # O fluxo reage mais que a ocupação aos eventos (visitante de um dia não se hospeda).
        sazonal = 1 + (SAZONALIDADE[mes] - 1) * 2.2
        v = 6800 * sazonal * efeito_pandemia(ano, mes) * tendencia(ano) * rng.uniform(0.94, 1.06)
        linhas.append([f"{ano}-{mes:02d}", br(round(v), 0)])
    return escrever("fluxo", "fluxo_mock.csv", ["periodo", "visitantes"], linhas)


# ---------------------------------------------------------------------------- inválidas
def gerar_invalidas():
    """Linhas com erro de propósito, para demonstrar a quarentena na apresentação."""
    return escrever("hospedagem", "hospedagem_invalidas_mock.csv",
                    ["periodo", "cnpj", "estabelecimento", "leitos", "ocupacao_pct"], [
                        ["2025-06", "00000001000100", "Pousada Ipê (fictício)", "22", "134"],      # > 100%
                        ["2025-06", "123", "Hotel Sapucaí (fictício)", "80", "61,0"],            # CNPJ curto
                        ["13/2025", "00000003000100", "Pousada Serra Azul (fictício)", "18", "55"],  # mês 13
                        ["2025-06", "00000004000100", "Hostel Vale (fictício)", "-4", "40"],       # leitos < 0
                        ["2025-06", "00000005000100", "", "30", "50"],                           # sem nome
                    ])


def main():
    rng = random.Random(SEMENTE)
    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    n_hosp = gerar_hospedagem(rng)
    n_emp, n_empr = gerar_setores(rng)
    n_fluxo = gerar_fluxo(rng)
    n_inv = gerar_invalidas()
    print(f"hospedagem: {n_hosp} linhas + {n_inv} inválidas | emprego: {n_emp} | "
          f"empresas: {n_empr} | fluxo: {n_fluxo}  →  {SAIDA}")


if __name__ == "__main__":
    main()
