# Gerador do boletim de demonstração — docs/milestones/m8-demo/boletim/
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.enums import TA_JUSTIFY

VERDE = HexColor("#1b5e20")
VERDE_CLARO = HexColor("#e8f2e9")
CINZA = HexColor("#444444")

OUT = "docs/milestones/m8-demo/boletim/boletim-observatorio-2026-11.pdf"

estilo_titulo = ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=VERDE, spaceAfter=2)
estilo_sub = ParagraphStyle("sub", fontName="Helvetica", fontSize=10.5, leading=14, textColor=CINZA, spaceAfter=10)
estilo_h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=VERDE, spaceBefore=10, spaceAfter=3)
estilo_corpo = ParagraphStyle("corpo", fontName="Helvetica", fontSize=10, leading=14, textColor=CINZA, alignment=TA_JUSTIFY)
estilo_nota = ParagraphStyle("nota", fontName="Helvetica-Oblique", fontSize=8, leading=11, textColor=HexColor("#777777"))


def cabecalho(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(white)
    canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    canvas.setFillColor(VERDE)
    canvas.rect(0, A4[1] - 14 * mm, A4[0], 14 * mm, stroke=0, fill=1)
    canvas.setFillColor(white)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(20 * mm, A4[1] - 9 * mm, "Observatório do Turismo de Santa Rita do Sapucaí")
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(A4[0] - 20 * mm, A4[1] - 9 * mm, "Boletim nº 12 · Novembro de 2026")
    canvas.setFillColor(HexColor("#777777"))
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(20 * mm, 10 * mm, "Prefeitura de Santa Rita do Sapucaí — SMCELT")
    canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, "Dados simulados para demonstração")
    canvas.restoreState()


doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=24 * mm, bottomMargin=16 * mm)
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="corpo")
doc.addPageTemplates([PageTemplate(id="pagina", frames=[frame], onPage=cabecalho)])

story = [
    Paragraph("Boletim mensal do turismo — novembro de 2026", estilo_titulo),
    Paragraph("Resumo executivo dos indicadores acompanhados pelo Observatório do Turismo de Santa Rita do Sapucaí, a partir das informações repassadas pelos meios de hospedagem e das fontes oficiais.", estilo_sub),

    Paragraph("Hospedagem", estilo_h2),
    Paragraph("Vinte meios de hospedagem informaram dados em novembro, totalizando <b>864 leitos</b> disponíveis. A <b>ocupação média ficou em torno de 70%</b>, alta de mais de 10 pontos percentuais sobre outubro, refletindo a temporada de feriados de fim de ano na região da Mantiqueira.", estilo_corpo),

    Paragraph("Fluxo de visitantes", estilo_h2),
    Paragraph("O município registrou <b>12.480 visitantes</b> em novembro, mantendo a trajetória de crescimento do segundo semestre. O fluxo acompanha a ocupação dos meios de hospedagem e o calendário de eventos do Circuito Turístico Caminhos da Mantiqueira.", estilo_corpo),

    Paragraph("Emprego e empresas do turismo", estilo_h2),
    Paragraph("No acumulado de 2025, as atividades características do turismo (classificação ACT/IBGE) somam <b>1.042 vínculos formais</b> — variação de +3,4% sobre 2024 — distribuídos em <b>201 empresas ativas</b> no município, com destaque para os setores de alimentação e hospedagem.", estilo_corpo),

    Spacer(1, 6),
    Table(
        [["Indicador", "Período", "Valor"],
         ["Ocupação média dos leitos", "nov/2026", "70%"],
         ["Leitos informados no mês", "nov/2026", "864"],
         ["Fluxo de visitantes", "nov/2026", "12.480"],
         ["Vínculos formais no turismo", "2025", "1.042"],
         ["Empresas do turismo", "2025", "201"]],
        colWidths=[88 * mm, 26 * mm, 30 * mm],
        style=TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("BACKGROUND", (0, 0), (-1, 0), VERDE),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, VERDE_CLARO]),
            ("TEXTCOLOR", (0, 1), (-1, -1), CINZA),
            ("GRID", (0, 0), (-1, -1), 0.25, HexColor("#c8d6c9")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ]),
    ),

    Paragraph("Nota metodológica", estilo_h2),
    Paragraph("Os indicadores de hospedagem refletem apenas os estabelecimentos que informaram dados no período; meses com menor adesão tendem a subestimar os totais do município. Vínculos e empresas seguem a classificação das Atividades Características do Turismo (ACT/IBGE). A série completa, com filtros por período e setor, está disponível no portal do Observatório.", estilo_corpo),
    Spacer(1, 4),
    Paragraph("Documento gerado para demonstração da plataforma com dados simulados.", estilo_nota),
]

doc.build(story)
print("PDF gerado:", OUT)
