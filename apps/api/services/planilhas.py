"""Leitura, validação e normalização das planilhas enviadas pelo painel (UC07/UC12).

As regras espelham a validação do silver (data/macros/conversoes.sql e
data/models/silver/validacao/val_*.sql), com as mesmas mensagens: o gestor vê no envio o motivo
que a linha teria na quarentena do pipeline. Ao mudar uma regra lá, mude aqui também.

A landing recebe sempre um CSV UTF-8 separado por ";" com as colunas do layout, o formato dos
mocks que o bronze já lê. É isso que o dbt_project.yml pede ao upload: planilhas do Excel
chegam em Windows-1252 ou em XLSX e precisam ser normalizadas antes do pipeline.
"""

import csv
import io
import math
import re
import unicodedata
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime

from openpyxl import load_workbook

# Proteção contra planilhas gigantes descompactadas a partir de um XLSX pequeno.
MAX_LINHAS = 50_000
MAX_COLUNAS = 256
MAX_CELULAS = 1_000_000


class PlanilhaInvalida(ValueError):
    """Arquivo ilegível ou fora do layout do tipo: nada é gravado."""


@dataclass
class Resultado:
    linhas_aceitas: int
    # (número da linha no arquivo, motivo); o cabeçalho é a linha 1.
    rejeicoes: list[tuple[int, str]]
    # Conteúdo normalizado que vai para a landing.
    csv: bytes


@dataclass
class _Linha:
    valores: list[str]
    preenchida: bool


# ---------------------------------------------------------------- conversões do silver


def _numero_br(texto: str) -> float | None:
    """numero_br: com vírgula, ponto é milhar; sem vírgula, "4.200" é milhar e "61.5" é decimal."""
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", texto):
        texto = texto.replace(".", "")
    if "_" in texto:
        return None
    try:
        numero = float(texto)
    except ValueError:
        return None
    return numero if math.isfinite(numero) else None


def _inteiro_nao_negativo(texto: str) -> bool:
    """inteiro_br >= 0: número inteiro que cabe no INTEGER do silver."""
    numero = _numero_br(texto)
    return numero is not None and numero == math.floor(numero) and 0 <= numero <= 2**31 - 1


def _periodo_valido(texto: str) -> bool:
    """periodo_para_data: mensal ("2025-01", "2025/1", "01/2025") ou anual ("2025")."""
    for formato in ("%Y-%m", "%Y/%m", "%m/%Y", "%Y"):
        try:
            datetime.strptime(texto, formato)
            return True
        except ValueError:
            continue
    return False


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def _percentual(texto: str) -> bool:
    numero = _numero_br(texto)
    return numero is not None and 0 <= numero <= 100


Regra = Callable[[str], bool]

# Colunas na ordem do layout oficial (modelos em apps/web/public/modelos/) e regra de cada uma.
LAYOUTS: dict[str, list[tuple[str, Regra]]] = {
    "hospedagem": [
        ("periodo", _periodo_valido),
        ("cnpj", lambda t: len(_digitos(t)) == 14),
        ("estabelecimento", lambda t: True),
        ("leitos", _inteiro_nao_negativo),
        ("ocupacao_pct", _percentual),
    ],
    "emprego": [
        ("periodo", _periodo_valido),
        ("cnae", lambda t: 2 <= len(_digitos(t)) <= 7),
        ("vinculos", _inteiro_nao_negativo),
    ],
    "empresas": [
        ("periodo", _periodo_valido),
        ("cnae", lambda t: 2 <= len(_digitos(t)) <= 7),
        ("empresas", _inteiro_nao_negativo),
    ],
    "fluxo": [
        ("periodo", _periodo_valido),
        ("visitantes", _inteiro_nao_negativo),
    ],
}


def _motivo(valores: dict[str, str], regras: list[tuple[str, Regra]]) -> str | None:
    """motivo_campo: o primeiro campo com problema, distinguindo vazio de inválido."""
    for campo, regra in regras:
        valor = valores[campo].strip()
        if not valor:
            return f"{campo} vazio ou ausente"
        if not regra(valor):
            return f'{campo} inválido: "{valor}"'
    return None


# ---------------------------------------------------------------- leitura dos arquivos


def nome_original(nome: str) -> str:
    """Só o nome do arquivo, sem pastas que o navegador ou um cliente malicioso enviem."""
    return nome.replace("\\", "/").rsplit("/", 1)[-1].strip()[:255] or "planilha"


def nome_landing(nome: str) -> str:
    """Parte segura do nome para o caminho no Storage: "Ocupação Jan.xlsx" -> "Ocupacao-Jan"."""
    base = nome_original(nome).rsplit(".", 1)[0]
    ascii_ = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9_-]+", "-", ascii_).strip("-")[:80] or "planilha"


def _ler_csv(conteudo: bytes) -> list[_Linha]:
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            # O Excel em português salva "CSV (separado por vírgulas)" em Windows-1252.
            texto = conteudo.decode("cp1252")
        except UnicodeDecodeError:
            raise PlanilhaInvalida("Codificação do CSV não reconhecida; salve em UTF-8") from None
    separador = ";" if ";" in texto.split("\n", 1)[0] else ","
    try:
        linhas = []
        for linha in csv.reader(io.StringIO(texto, newline=""), delimiter=separador, strict=True):
            linhas.append(_Linha(linha, any(c.strip() for c in linha)))
            if len(linhas) > MAX_LINHAS + 1:
                raise PlanilhaInvalida(f"A planilha excede {MAX_LINHAS} linhas")
        return linhas
    except csv.Error:
        raise PlanilhaInvalida("CSV malformado") from None


def _celula_xlsx(valor: object, coluna: str, formato: str = "General") -> str:
    """Texto equivalente ao que a célula teria num CSV exportado pelo Excel em português."""
    if valor is None:
        return ""
    if isinstance(valor, (datetime, date)):
        # O Excel transforma "2025-01" digitado numa data; o período é o mês dela.
        return valor.strftime("%Y-%m")
    if isinstance(valor, bool):
        return str(valor)
    if isinstance(valor, (int, float)) and "%" in formato:
        # "58,5%" digitado é guardado como 0,585: vale o número que o gestor vê na planilha.
        valor = round(valor * 100, 10)
    if isinstance(valor, int):
        # CNPJ digitado como número perde os zeros à esquerda.
        return str(valor).zfill(14) if coluna == "cnpj" else str(valor)
    if isinstance(valor, float):
        if valor.is_integer():
            return str(int(valor))
        # Vírgula decimal: "12.345" sem vírgula seria lido como milhar pelo numero_br.
        return repr(valor).replace(".", ",")
    return str(valor)


def _posicoes(tipo_dado: str, cabecalho: list[str]) -> dict[str, int]:
    colunas = [campo for campo, _ in LAYOUTS[tipo_dado]]
    cabecalho = [coluna.strip().lower() for coluna in cabecalho]
    # Colunas sem nome são ignoradas: o Excel exporta "a;b;;" quando sobra formatação à direita.
    nomeadas = [coluna for coluna in cabecalho if coluna]
    if len(set(nomeadas)) != len(nomeadas):
        raise PlanilhaInvalida("O cabeçalho tem colunas repetidas")
    ausentes = [coluna for coluna in colunas if coluna not in cabecalho]
    if ausentes:
        raise PlanilhaInvalida(
            f"Colunas ausentes para {tipo_dado}: {', '.join(ausentes)}. "
            f"Esperado: {';'.join(colunas)}"
        )
    return {coluna: cabecalho.index(coluna) for coluna in colunas}


def _ler_xlsx(conteudo: bytes, tipo_dado: str) -> list[_Linha]:
    try:
        livro = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
        try:
            folha = livro.worksheets[0]
            largura = folha.max_column or MAX_COLUNAS
            altura = folha.max_row or 0
            if largura > MAX_COLUNAS:
                raise PlanilhaInvalida(f"A planilha excede {MAX_COLUNAS} colunas")
            if altura > MAX_LINHAS + 1:
                raise PlanilhaInvalida(f"A planilha excede {MAX_LINHAS} linhas")
            if largura * altura > MAX_CELULAS:
                raise PlanilhaInvalida(f"A planilha excede {MAX_CELULAS} células")

            cabecalhos = list(folha.iter_rows(max_row=1, max_col=largura, values_only=True))
            if not cabecalhos:
                return []
            posicao = _posicoes(tipo_dado, [_celula_xlsx(c, "") for c in cabecalhos[0]])
            linhas = [_Linha(list(posicao), True)]
            # Sem values_only: o formato da célula diz se o número é uma porcentagem.
            with closing(folha.iter_rows(min_row=2, max_col=largura)) as dados:
                for numero, linha in enumerate(dados, start=2):
                    if numero > MAX_LINHAS + 1:
                        raise PlanilhaInvalida(f"A planilha excede {MAX_LINHAS} linhas")
                    if numero * largura > MAX_CELULAS:
                        raise PlanilhaInvalida(f"A planilha excede {MAX_CELULAS} células")
                    valores = [
                        _celula_xlsx(
                            linha[i].value, coluna,
                            getattr(linha[i], "number_format", None) or "General",
                        )
                        for coluna, i in posicao.items()
                    ]
                    preenchida = any(c.value is not None and str(c.value).strip() for c in linha)
                    linhas.append(_Linha(valores, preenchida))
            return linhas
        finally:
            livro.close()
    except PlanilhaInvalida:
        raise
    except Exception:
        # Arquivos não confiáveis podem causar diferentes erros do leitor; nenhum é exposto.
        raise PlanilhaInvalida("Não foi possível ler o arquivo XLSX") from None


# ---------------------------------------------------------------- validação


def processar(tipo_dado: str, nome_arquivo: str, conteudo: bytes) -> Resultado:
    """Lê o CSV ou XLSX, valida cada linha contra o layout do tipo e monta o CSV da landing."""
    extensao = nome_original(nome_arquivo).rsplit(".", 1)[-1].lower()
    if extensao == "csv":
        linhas = _ler_csv(conteudo)
    elif extensao == "xlsx":
        linhas = _ler_xlsx(conteudo, tipo_dado)
    else:
        raise PlanilhaInvalida("Envie um arquivo CSV ou XLSX")
    if not linhas:
        raise PlanilhaInvalida("A planilha está vazia")

    regras = LAYOUTS[tipo_dado]
    colunas = [campo for campo, _ in regras]
    posicao = _posicoes(tipo_dado, linhas[0].valores)

    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(colunas)
    aceitas, rejeicoes = 0, []
    for numero, linha in enumerate(linhas[1:], start=2):
        if not linha.preenchida:
            continue  # linha em branco, comum no fim de planilhas
        valores = {
            coluna: linha.valores[i] if i < len(linha.valores) else ""
            for coluna, i in posicao.items()
        }
        # Linhas rejeitadas também vão para a landing: o bronze é cópia fiel e o silver as
        # registra na quarentena do run, com o mesmo motivo devolvido aqui.
        escritor.writerow([valores[coluna] for coluna in colunas])
        motivo = _motivo(valores, regras)
        if motivo is None:
            aceitas += 1
        else:
            rejeicoes.append((numero, motivo))

    if aceitas + len(rejeicoes) == 0:
        raise PlanilhaInvalida("A planilha não tem linhas de dados")
    return Resultado(aceitas, rejeicoes, saida.getvalue().encode("utf-8"))
