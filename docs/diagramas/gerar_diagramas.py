#!/usr/bin/env python3
"""Gera o .drawio de casos de uso (item 2) e modelo de dados (item 3) do Milestone III.

Executar a partir da raiz do repositorio:

    python3 docs/diagramas/gerar_diagramas.py

Depois, exportar as paginas em PNG com o XML embutido (precisa do draw.io desktop):

    drawio -x -f png -e -s 2 -b 10 --page-index 1 \
      -o docs/diagramas/04_casos_de_uso.drawio.png \
      docs/diagramas/Casos_de_Uso_e_Modelo_de_Dados.drawio
    drawio -x -f png -e -s 2 -b 10 --page-index 2 \
      -o docs/diagramas/05_modelo_dados_er.drawio.png \
      docs/diagramas/Casos_de_Uso_e_Modelo_de_Dados.drawio

As duas paginas usam formas e estilos padrao do draw.io (elipse de caso de uso,
ator UML, entidade ER com pe-de-galinha, nota). Sem cor de marca, gradiente ou
sombra: o arquivo continua editavel a mao no draw.io sem quebrar a aparencia.
"""
from html import escape

OUT = "docs/diagramas/Casos_de_Uso_e_Modelo_de_Dados.drawio"

PRETO = "#000000"
BRANCO = "#FFFFFF"
CINZA = "#F5F5F5"

cells = []


def esc(s):
    return escape(s, quote=True)


def cell(cid, value, style, x, y, w, h, parent="1"):
    cells.append(
        f'<mxCell id="{cid}" value="{esc(value)}" style="{style}" vertex="1" parent="{parent}">'
        f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
    )


def edge(cid, value, style, src, tgt, points=None, off=None):
    if off:
        geo = (f'<mxGeometry x="{off[0]}" relative="1" as="geometry">'
               f'<mxPoint x="{off[1]}" y="{off[2]}" as="offset"/>')
    else:
        geo = '<mxGeometry relative="1" as="geometry">'
    if points:
        geo += '<Array as="points">' + "".join(
            f'<mxPoint x="{px}" y="{py}"/>' for px, py in points
        ) + "</Array>"
    geo += "</mxGeometry>"
    cells.append(
        f'<mxCell id="{cid}" value="{esc(value)}" style="{style}" edge="1" parent="1" '
        f'source="{src}" target="{tgt}">{geo}</mxCell>'
    )


def texto(cid, value, x, y, w, h, size=12, align="left", bold=False):
    estilo = "fontStyle=1;" if bold else ""
    cell(
        cid, value,
        f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};{estilo}"
        "strokeColor=none;fillColor=none;",
        x, y, w, h,
    )


def titulo_pagina(p, titulo, subtitulo):
    texto(f"{p}_tit", titulo, 40, 24, 1100, 26, 16, bold=True)
    texto(f"{p}_sub", subtitulo, 40, 52, 1100, 20, 11)


# ---------------------------------------------------------------- PAGINA 1
P1_W, P1_H = 1400, 960
p = "uc"
titulo_pagina(
    p,
    "Diagrama de casos de uso - Plataforma Web do Observatório do Turismo de Santa Rita do Sapucaí",
    "C317 - Projeto Orientado - Milestone III, item 2",
)

# fronteira do sistema
cell("uc_sys", "Plataforma Web do Observatório do Turismo",
     "rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;verticalAlign=top;"
     "spacingTop=6;fontStyle=1;fontSize=13;",
     290, 100, 780, 660)

UC = "ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;fontSize=12;"
UC_INC = UC + "dashed=1;"

casos = [
    ("uc01", "UC01 - Consultar painel de indicadores", 340, 150, UC),
    ("uc02", "UC02 - Consultar e baixar relatórios", 340, 230, UC),
    ("uc03", "UC03 - Autenticar no painel", 340, 350, UC),
    ("uc04", "UC04 - Enviar planilha de dados", 340, 430, UC),
    ("uc05", "UC05 - Publicar relatório em PDF", 340, 510, UC),
    ("uc06", "UC06 - Publicar dados", 340, 590, UC),
    ("uc07", "UC07 - Acompanhar execuções do pipeline", 340, 670, UC),
    ("uc08", "UC08 - Validar schema e regras de negócio", 700, 390, UC_INC),
    ("uc09", "UC09 - Registrar trilha de auditoria", 700, 500, UC_INC),
]
for cid, label, x, y, estilo in casos:
    cell(cid, label, estilo, x, y, 320 if estilo is UC_INC else 260, 56)

# atores
ATOR = ("shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;"
        "fillColor=#FFFFFF;strokeColor=#000000;fontSize=12;")
cell("uc_a1", "Visitante do portal", ATOR, 150, 178, 40, 80)
cell("uc_a2", "Gestor SMCELT", ATOR, 150, 498, 40, 80)
cell("uc_a3", "Pipeline analítico<br>&#171;sistema&#187;", ATOR, 1200, 600, 40, 80)

ASSOC = "edgeStyle=none;html=1;endArrow=none;strokeColor=#000000;fontSize=11;"
INC = ("edgeStyle=none;html=1;endArrow=open;endSize=10;dashed=1;strokeColor=#000000;fontSize=11;"
       "labelBackgroundColor=#FFFFFF;")

associacoes = [
    ("uc_a1", "uc01"), ("uc_a1", "uc02"),
    ("uc_a2", "uc03"), ("uc_a2", "uc04"), ("uc_a2", "uc05"),
    ("uc_a2", "uc06"), ("uc_a2", "uc07"),
]
for i, (ator, caso) in enumerate(associacoes, start=1):
    edge(f"uc_e{i}", "", ASSOC + "exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0;",
         ator, caso)

edge("uc_e8", "dispara o pipeline",
     ASSOC + "exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.2;entryDx=0;entryDy=0;"
     "labelBackgroundColor=#FFFFFF;verticalAlign=bottom;",
     "uc06", "uc_a3")
edge("uc_e9", "status dos runs",
     ASSOC + "exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.8;entryDx=0;entryDy=0;"
     "labelBackgroundColor=#FFFFFF;verticalAlign=top;",
     "uc07", "uc_a3")

edge("uc_i1", "&#171;include&#187;", INC + "exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0;", "uc04", "uc08")
edge("uc_i2", "&#171;include&#187;", INC + "exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.3;entryDx=0;entryDy=0;", "uc05", "uc09")
edge("uc_i3", "&#171;include&#187;", INC + "exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.8;entryDx=0;entryDy=0;", "uc06", "uc09")

texto("uc_nota",
      "Linha cheia: associação ator - caso de uso. Linha tracejada com &#171;include&#187;: "
      "comportamento obrigatório incluído por outro caso de uso.",
      290, 772, 780, 20, 11)

cell("uc_futuro",
     "Fora do escopo do protótipo - evolução futura<br><br>"
     "- Coleta autônoma pelos estabelecimentos (formulário com token)<br>"
     "- Validação das submissões pela SMCELT<br>"
     "- Exportação dos dados do gráfico em CSV/JSON<br>"
     "- Painel Cadastur/FNRH e Inventário Turístico",
     "rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;dashed=1;"
     "align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;fontSize=11;",
     290, 800, 780, 120)

pag1 = "".join(cells)
cells = []

# ---------------------------------------------------------------- PAGINA 2
P2_W, P2_H = 1560, 1200
p = "er"
titulo_pagina(
    p,
    "Modelo de dados (ER) - Plataforma Web do Observatório do Turismo de Santa Rita do Sapucaí",
    "C317 - Projeto Orientado - Milestone III, item 3",
)

LINHA_H = 26
CAB_H = 30


def tabela(cid, x, y, nome, linhas, largura=230, fase2=False):
    h = CAB_H + LINHA_H * len(linhas)
    tracejado = "dashed=1;" if fase2 else ""
    cells.append(
        f'<mxCell id="{cid}" value="{esc(nome)}" style="swimlane;html=1;whiteSpace=wrap;'
        f'startSize={CAB_H};horizontal=1;horizontalStack=0;childLayout=stackLayout;resizeParent=1;'
        f'resizeParentMax=0;resizeLast=0;collapsible=0;marginBottom=0;fillColor={CINZA};'
        f'swimlaneFillColor={BRANCO};strokeColor={PRETO};{tracejado}fontStyle=1;fontSize=12;'
        f'align=center;verticalAlign=middle;" vertex="1" parent="1">'
        f'<mxGeometry x="{x}" y="{y}" width="{largura}" height="{h}" as="geometry"/></mxCell>'
    )
    for i, linha in enumerate(linhas):
        cell(
            f"{cid}_l{i}", linha,
            "text;html=1;whiteSpace=wrap;align=left;verticalAlign=middle;spacingLeft=6;"
            "spacingRight=6;overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];"
            "portConstraint=eastwest;strokeColor=none;fillColor=none;fontSize=11;",
            0, CAB_H + i * LINHA_H, largura, LINHA_H, parent=cid,
        )
    return h


def col(nome, tipo, marca=""):
    return f"{nome} : {tipo}" + (f"  ({marca})" if marca else "")


GRUPO = ("rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;dashed=1;"
         "align=left;verticalAlign=top;spacingLeft=40;spacingTop=4;fontStyle=1;fontSize=13;")

cell("er_app", "schema app - OLTP transacional (escrito pela API, nunca sobrescrito pelo pipeline)",
     GRUPO, 40, 100, 1480, 650)

tabela("er_relatorio", 90, 150, "app.relatorio", [
    col("id", "bigserial", "PK"),
    col("numero", "int"),
    col("ano", "int"),
    col("titulo", "text"),
    col("resumo", "text"),
    col("tags", "text[]"),
    col("url_pdf", "text"),
    col("publicado_por", "bigint", "FK"),
    col("publicado_em", "timestamptz"),
])
tabela("er_usuario", 450, 150, "app.usuario", [
    col("id", "bigserial", "PK"),
    col("nome", "text"),
    col("email", "citext", "UQ"),
    col("senha_hash", "text"),
    col("papel", "text"),
    col("ativo", "boolean"),
    col("criado_em", "timestamptz"),
])
tabela("er_upload", 810, 150, "app.upload", [
    col("id", "bigserial", "PK"),
    col("usuario_id", "bigint", "FK"),
    col("nome_arquivo", "text"),
    col("caminho_landing", "text"),
    col("hash_sha256", "text", "UQ"),
    col("tipo_dado", "text"),
    col("status", "text"),
    col("linhas_aceitas", "int"),
    col("linhas_rejeitadas", "int"),
    col("enviado_em", "timestamptz"),
])
tabela("er_exec", 1170, 150, "app.execucao_pipeline", [
    col("id", "bigserial", "PK"),
    col("upload_id", "bigint", "FK"),
    col("run_id_gh", "text"),
    col("status", "text"),
    col("iniciado_em", "timestamptz"),
    col("finalizado_em", "timestamptz"),
    col("log_url", "text"),
    col("versao_publicada", "text"),
])
tabela("er_auditoria", 450, 480, "app.auditoria", [
    col("id", "bigserial", "PK"),
    col("usuario_id", "bigint", "FK"),
    col("acao", "text"),
    col("entidade", "text"),
    col("entidade_id", "text"),
    col("detalhe", "jsonb"),
    col("ocorrido_em", "timestamptz"),
])
tabela("er_submissao", 810, 480, "app.submissao", [
    col("id", "bigserial", "PK"),
    col("estabelecimento_id", "bigint", "FK"),
    col("periodo", "date"),
    col("payload", "jsonb"),
    col("status", "text"),
    col("recebido_em", "timestamptz"),
    col("validado_por", "bigint", "FK"),
], fase2=True)
tabela("er_estab", 1170, 480, "app.estabelecimento", [
    col("id", "bigserial", "PK"),
    col("cnpj", "text", "UQ"),
    col("nome_fantasia", "text"),
    col("setor", "text"),
    col("token_coleta", "text", "UQ"),
    col("ativo", "boolean"),
], fase2=True)

cell("er_nota",
     "Regras de estado<br><br>"
     "- upload.status: rascunho, em_revisao, publicado ou rejeitado<br>"
     "- execucao_pipeline.status: enfileirado, executando, sucesso ou falha<br>"
     "- só run com dbt tests verdes materializa o schema serving<br>"
     "- nenhum dado pessoal de hóspede é armazenado (LGPD)",
     "shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#FFFFFF;strokeColor=#000000;"
     "align=left;verticalAlign=top;spacingLeft=6;spacingTop=2;fontSize=11;",
     90, 480, 260, 190)

cell("er_serving", "schema serving - espelho de leitura do gold (reconstruído a cada publicação; a API só lê)",
     GRUPO, 40, 790, 1480, 300)

tabela("er_relpub", 90, 840, "serving.relatorio", [
    col("id", "bigint", "PK"),
    col("numero", "int"),
    col("ano", "int"),
    col("titulo", "text"),
    col("resumo", "text"),
    col("tags", "text[]"),
    col("url_pdf", "text"),
])
tabela("er_serie", 380, 840, "serving.serie", [
    col("indicador_id", "text", "PK, FK"),
    col("periodo", "date", "PK"),
    col("setor", "text", "PK"),
    col("valor", "numeric"),
    col("fonte", "text"),
    col("atualizado_em", "timestamptz"),
])
tabela("er_indicador", 670, 840, "serving.indicador", [
    col("indicador_id", "text", "PK"),
    col("nome", "text"),
    col("unidade", "text"),
    col("descricao", "text"),
    col("fonte", "text"),
    col("metodologia", "text"),
    col("periodicidade", "text"),
])
tabela("er_card", 960, 840, "serving.resumo_card", [
    col("indicador_id", "text", "PK, FK"),
    col("valor_atual", "numeric"),
    col("variacao_pct", "numeric"),
    col("periodo_ref", "date"),
])
tabela("er_versao", 1250, 840, "serving.versao", [
    col("versao", "text", "PK"),
    col("gerado_em", "timestamptz"),
    col("linhas", "bigint"),
    col("checksum", "text"),
])

REL = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;"
       "startArrow=ERone;startFill=0;endArrow=ERmany;endFill=0;fontSize=11;"
       "labelBackgroundColor=#FFFFFF;")
REL_OPC = REL.replace("startArrow=ERone", "startArrow=ERzeroToOne") + "dashed=1;"
PUB = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;dashed=1;"
       "endArrow=open;endSize=10;startArrow=none;fontSize=11;labelBackgroundColor=#FFFFFF;")

edge("er_r1", "publica", REL + "exitX=0;exitY=0.4;exitDx=0;exitDy=0;entryX=1;entryY=0.4;entryDx=0;entryDy=0;",
     "er_usuario", "er_relatorio")
edge("er_r2", "envia", REL + "exitX=1;exitY=0.4;exitDx=0;exitDy=0;entryX=0;entryY=0.4;entryDx=0;entryDy=0;",
     "er_usuario", "er_upload")
edge("er_r3", "gera", REL + "exitX=1;exitY=0.4;exitDx=0;exitDy=0;entryX=0;entryY=0.4;entryDx=0;entryDy=0;",
     "er_upload", "er_exec")
edge("er_r4", "registra", REL + "exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;",
     "er_usuario", "er_auditoria")
edge("er_r5", "envia", REL + "exitX=0;exitY=0.4;exitDx=0;exitDy=0;entryX=1;entryY=0.4;entryDx=0;entryDy=0;",
     "er_estab", "er_submissao")
edge("er_r6", "valida (opcional)",
     REL_OPC + "exitX=0.85;exitY=1;exitDx=0;exitDy=0;entryX=0.15;entryY=0;entryDx=0;entryDy=0;",
     "er_usuario", "er_submissao", points=[(646, 460), (845, 460)])
edge("er_r7", "descreve", REL + "exitX=0;exitY=0.4;exitDx=0;exitDy=0;entryX=1;entryY=0.4;entryDx=0;entryDy=0;",
     "er_indicador", "er_serie")
edge("er_r8", "resume", REL + "exitX=1;exitY=0.4;exitDx=0;exitDy=0;entryX=0;entryY=0.4;entryDx=0;entryDy=0;",
     "er_indicador", "er_card")

edge("er_p1", "espelhado pelo publisher",
     PUB + "exitX=0;exitY=0.9;exitDx=0;exitDy=0;entryX=0;entryY=0.3;entryDx=0;entryDy=0;",
     "er_relatorio", "er_relpub", points=[(58, 388), (58, 903)], off=(0.43, 110, 0))
edge("er_p2", "versao_publicada",
     PUB + "exitX=1;exitY=0.9;exitDx=0;exitDy=0;entryX=1;entryY=0.4;entryDx=0;entryDy=0;",
     "er_exec", "er_versao", points=[(1497, 364), (1497, 894)], off=(0.53, -20, 0))

texto("er_leg1",
      "PK = chave primária&#160;&#160;&#183;&#160;&#160;FK = chave estrangeira&#160;&#160;&#183;&#160;&#160;"
      "UQ = índice único&#160;&#160;&#183;&#160;&#160;tabela tracejada = fora do escopo do protótipo (evolução futura)",
      40, 1105, 1480, 20, 11)
texto("er_leg2",
      "Linha cheia com pé-de-galinha: relacionamento 1:N com chave estrangeira. "
      "Linha tracejada entre os schemas: materialização feita pelo publisher - não é chave estrangeira, "
      "porque serving é reconstruído a cada publicação.",
      40, 1130, 1480, 20, 11)

pag2 = "".join(cells)


def pagina(pid, nome, w, h, corpo):
    return (
        f'<diagram id="{pid}" name="{esc(nome)}"><mxGraphModel dx="1422" dy="798" grid="1" gridSize="10" '
        f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{w}" '
        f'pageHeight="{h}" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
        f"{corpo}</root></mxGraphModel></diagram>"
    )


xml = (
    '<mxfile host="Electron" type="device">'
    + pagina("pagUC", "Casos de uso", P1_W, P1_H, pag1)
    + pagina("pagER", "Modelo de dados", P2_W, P2_H, pag2)
    + "</mxfile>"
)

with open(OUT, "w", encoding="utf-8") as f:
    f.write(xml)
print("ok:", OUT, len(xml), "bytes")
