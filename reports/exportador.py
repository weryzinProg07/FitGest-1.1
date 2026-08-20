"""
Exporta o relatório de um período para um ficheiro Excel (.xlsx) completo:
totais gerais, detalhe de cada pagamento (quem, como, quando, quanto),
rankings por aluno/plano/forma de pagamento, e gráficos nativos do Excel
(não são imagens — dá para clicar e editar/mover dentro do próprio ficheiro).
"""

from pathlib import Path
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList

from config.caminhos import pasta_dados

PASTA_RELATORIOS = pasta_dados() / "reports" / "gerados"

# ---------- Estilos reutilizados em todas as folhas ----------
AZUL = "2F5FEA"
VERDE = "2ECC71"
CINZA_CLARO = "F4F6FB"
FUNDO_CABECALHO = PatternFill(start_color=AZUL, end_color=AZUL, fill_type="solid")
FONTE_CABECALHO = Font(color="FFFFFF", bold=True, size=11)
FONTE_TITULO = Font(bold=True, size=16, color=AZUL)
FONTE_SUBTITULO = Font(size=10, color="5B6478")
FONTE_KPI_VALOR = Font(bold=True, size=13, color="14213D")
FONTE_KPI_LABEL = Font(size=9, color="5B6478")
FONTE_TOTAL = Font(bold=True, size=10)
FORMATO_KZ = '#,##0.00" Kz"'
BORDA_FINA = Border(bottom=Side(style="thin", color="E4E7EF"))
BORDA_TOTAL = Border(top=Side(style="thin", color="14213D"))


def _cabecalho(ws, linha: int, titulos: list):
    """Escreve e formata a linha de cabeçalho de uma tabela."""
    for col, titulo in enumerate(titulos, start=1):
        cel = ws.cell(row=linha, column=col, value=titulo)
        cel.fill = FUNDO_CABECALHO
        cel.font = FONTE_CABECALHO
        cel.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[linha].height = 20


def _kpi(ws, linha: int, coluna: int, label: str, valor):
    """Um 'cartão' simples de KPI: label pequeno em cima, valor grande em baixo."""
    ws.cell(row=linha, column=coluna, value=label).font = FONTE_KPI_LABEL
    cel_valor = ws.cell(row=linha + 1, column=coluna, value=valor)
    cel_valor.font = FONTE_KPI_VALOR
    if isinstance(valor, (int, float)) and label.lower().startswith(("receita", "total", "ticket")):
        cel_valor.number_format = FORMATO_KZ


def _ajustar_larguras(ws, larguras: dict = None):
    for coluna in ws.columns:
        letra = coluna[0].column_letter
        if larguras and letra in larguras:
            ws.column_dimensions[letra].width = larguras[letra]
            continue
        maior = max((len(str(c.value)) if c.value is not None else 0) for c in coluna)
        ws.column_dimensions[letra].width = min(maior + 4, 42)


def exportar_relatorio_excel(dados: dict, data_inicio: str, data_fim: str) -> str:
    PASTA_RELATORIOS.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    qtd_pagamentos = dados["qtd_pagamentos"] or 0
    receita_periodo = dados["receita_periodo"] or 0
    ticket_medio = (receita_periodo / qtd_pagamentos) if qtd_pagamentos else 0
    forma_mais_usada = "—"
    if dados["por_forma_pagamento"]:
        forma_mais_usada = max(dados["por_forma_pagamento"], key=lambda r: r["total"])["forma"]
    total_pendente_periodo = sum(
        r["total"] for r in dados["por_status"] if r["status"] == "pendente"
    )

    # ================= ABA 1 — RESUMO (visão geral + gráfico de evolução) =================
    ws = wb.active
    ws.title = "Resumo"
    ws["A1"] = "Relatório FitGest"
    ws["A1"].font = FONTE_TITULO
    ws["A2"] = f"Período: {data_inicio} a {data_fim}  ·  Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ws["A2"].font = FONTE_SUBTITULO

    # Linha de KPIs (cartões lado a lado)
    kpis = [
        ("Receita do período", receita_periodo),
        ("Nº de pagamentos", qtd_pagamentos),
        ("Ticket médio", round(ticket_medio, 2)),
        ("Pendente no período", total_pendente_periodo),
        ("Novos alunos", dados["novos_alunos"]),
        ("Alunos ativos (total)", dados.get("total_alunos_ativos", "—")),
        ("Alunos inativos (total)", dados.get("total_alunos_inativos", "—")),
        ("Forma mais usada", forma_mais_usada),
    ]
    linha_kpi = 4
    for i, (label, valor) in enumerate(kpis):
        _kpi(ws, linha_kpi, i + 1, label, valor)

    # Tabela de apoio ao gráfico (evolução diária da receita)
    linha_tabela_dia = linha_kpi + 4
    ws.cell(row=linha_tabela_dia, column=1, value="Evolução diária da receita").font = Font(bold=True, size=11)
    _cabecalho(ws, linha_tabela_dia + 1, ["Dia", "Receita (Kz)"])
    inicio_dados_dia = linha_tabela_dia + 2
    for i, row in enumerate(dados["receita_por_dia"]):
        r = inicio_dados_dia + i
        ws.cell(row=r, column=1, value=row["dia"])
        cel = ws.cell(row=r, column=2, value=row["total"] or 0)
        cel.number_format = FORMATO_KZ
    fim_dados_dia = inicio_dados_dia + max(len(dados["receita_por_dia"]), 1) - 1
    if not dados["receita_por_dia"]:
        ws.cell(row=inicio_dados_dia, column=1, value="Sem pagamentos no período")

    grafico_evolucao = BarChart()
    grafico_evolucao.type = "col"
    grafico_evolucao.title = "Receita por dia (Kz)"
    grafico_evolucao.y_axis.title = "Kz"
    grafico_evolucao.style = 10
    dados_grafico = Reference(ws, min_col=2, min_row=linha_tabela_dia + 1, max_row=fim_dados_dia)
    categorias = Reference(ws, min_col=1, min_row=inicio_dados_dia, max_row=fim_dados_dia)
    grafico_evolucao.add_data(dados_grafico, titles_from_data=True)
    grafico_evolucao.set_categories(categorias)
    grafico_evolucao.width = 22
    grafico_evolucao.height = 10
    grafico_evolucao.legend = None
    ws.add_chart(grafico_evolucao, f"D{linha_kpi}")

    _ajustar_larguras(ws, {"A": 26, "B": 16, "C": 16, "D": 16})

    # ================= ABA 2 — POR ESTADO (pago vs pendente) =================
    ws2 = wb.create_sheet("Por estado")
    _cabecalho(ws2, 1, ["Estado", "Quantidade", "Total (Kz)"])
    for i, row in enumerate(dados["por_status"]):
        r = 2 + i
        estado = "Pago" if row["status"] == "pago" else "Pendente"
        ws2.cell(row=r, column=1, value=estado)
        ws2.cell(row=r, column=2, value=row["qtd"])
        ws2.cell(row=r, column=3, value=row["total"]).number_format = FORMATO_KZ
    fim_estado = 1 + max(len(dados["por_status"]), 1)
    if dados["por_status"]:
        pizza_estado = PieChart()
        pizza_estado.title = "Pagamentos por estado"
        dados_pizza = Reference(ws2, min_col=3, min_row=1, max_row=fim_estado)
        cats_pizza = Reference(ws2, min_col=1, min_row=2, max_row=fim_estado)
        pizza_estado.add_data(dados_pizza, titles_from_data=True)
        pizza_estado.set_categories(cats_pizza)
        pizza_estado.dataLabels = DataLabelList()
        pizza_estado.dataLabels.showPercent = True
        pizza_estado.width = 14
        pizza_estado.height = 9
        ws2.add_chart(pizza_estado, "E2")
    _ajustar_larguras(ws2)

    # ================= ABA 3 — FORMAS DE PAGAMENTO =================
    ws3 = wb.create_sheet("Formas de pagamento")
    _cabecalho(ws3, 1, ["Forma", "Quantidade", "Total (Kz)"])
    for i, row in enumerate(dados["por_forma_pagamento"]):
        r = 2 + i
        ws3.cell(row=r, column=1, value=row["forma"])
        ws3.cell(row=r, column=2, value=row["qtd"])
        ws3.cell(row=r, column=3, value=row["total"]).number_format = FORMATO_KZ
    fim_forma = 1 + max(len(dados["por_forma_pagamento"]), 1)
    if dados["por_forma_pagamento"]:
        pizza_forma = PieChart()
        pizza_forma.title = "Receita por forma de pagamento"
        dados_pizza = Reference(ws3, min_col=3, min_row=1, max_row=fim_forma)
        cats_pizza = Reference(ws3, min_col=1, min_row=2, max_row=fim_forma)
        pizza_forma.add_data(dados_pizza, titles_from_data=True)
        pizza_forma.set_categories(cats_pizza)
        pizza_forma.dataLabels = DataLabelList()
        pizza_forma.dataLabels.showPercent = True
        pizza_forma.width = 14
        pizza_forma.height = 9
        ws3.add_chart(pizza_forma, "E2")
    _ajustar_larguras(ws3)

    # ================= ABA 4 — POR PLANO =================
    ws4 = wb.create_sheet("Por plano")
    _cabecalho(ws4, 1, ["Plano", "Nº pagamentos", "Total (Kz)"])
    for i, row in enumerate(dados.get("por_plano", [])):
        r = 2 + i
        ws4.cell(row=r, column=1, value=row["plano"])
        ws4.cell(row=r, column=2, value=row["qtd"])
        ws4.cell(row=r, column=3, value=row["total"]).number_format = FORMATO_KZ
    fim_plano = 1 + max(len(dados.get("por_plano", [])), 1)
    if dados.get("por_plano"):
        grafico_plano = BarChart()
        grafico_plano.type = "bar"  # barras horizontais, lê-se melhor com nomes de plano
        grafico_plano.title = "Receita por plano"
        dados_grafico = Reference(ws4, min_col=3, min_row=1, max_row=fim_plano)
        cats_grafico = Reference(ws4, min_col=1, min_row=2, max_row=fim_plano)
        grafico_plano.add_data(dados_grafico, titles_from_data=True)
        grafico_plano.set_categories(cats_grafico)
        grafico_plano.legend = None
        grafico_plano.width = 16
        grafico_plano.height = 9
        ws4.add_chart(grafico_plano, "E2")
    _ajustar_larguras(ws4)

    # ================= ABA 5 — PAGAMENTOS (detalhe linha a linha) =================
    # O coração do relatório: cada pagamento individual — quem pagou, como
    # pagou, quando pagou, quanto pagou, e quem da equipa o registou.
    ws5 = wb.create_sheet("Pagamentos")
    colunas5 = ["Data", "Aluno", "Telefone", "Plano", "Valor (Kz)", "Forma", "Estado", "Registado por"]
    _cabecalho(ws5, 1, colunas5)
    linha = 2
    total_pago, total_pendente = 0, 0
    for p in dados["pagamentos_detalhe"]:
        estado = "Pago" if p["status"] == "pago" else "Pendente"
        valores = [
            p["data_pagamento"], p["aluno_nome"], p.get("aluno_telefone") or "",
            p.get("plano") or "", p["valor"], p.get("forma_pagamento") or "",
            estado, p.get("registado_por_nome") or "—",
        ]
        for col, valor in enumerate(valores, start=1):
            cel = ws5.cell(row=linha, column=col, value=valor)
            cel.border = BORDA_FINA
            if col == 5:
                cel.number_format = FORMATO_KZ
        if p["status"] == "pago":
            total_pago += p["valor"]
        else:
            total_pendente += p["valor"]
        linha += 1

    if dados["pagamentos_detalhe"]:
        ws5.auto_filter.ref = f"A1:H{linha - 1}"
    ws5.freeze_panes = "A2"

    ws5.cell(row=linha, column=1, value="Totais").font = FONTE_TOTAL
    cel_pago = ws5.cell(row=linha, column=5, value=total_pago)
    cel_pago.font = FONTE_TOTAL
    cel_pago.number_format = FORMATO_KZ
    for col in range(1, 9):
        ws5.cell(row=linha, column=col).border = BORDA_TOTAL
    ws5.cell(row=linha + 1, column=1, value="Total pago").font = FONTE_KPI_LABEL
    ws5.cell(row=linha + 1, column=5, value=total_pago).number_format = FORMATO_KZ
    ws5.cell(row=linha + 2, column=1, value="Total pendente").font = FONTE_KPI_LABEL
    ws5.cell(row=linha + 2, column=5, value=total_pendente).number_format = FORMATO_KZ
    ws5.cell(row=linha + 3, column=1, value="Nº de pagamentos").font = FONTE_KPI_LABEL
    ws5.cell(row=linha + 3, column=5, value=len(dados["pagamentos_detalhe"]))
    _ajustar_larguras(ws5, {"B": 20, "D": 18, "H": 20})

    # ================= ABA 6 — POR ALUNO (ranking + gráfico top 10) =================
    ws6 = wb.create_sheet("Por aluno")
    _cabecalho(ws6, 1, ["Aluno", "Telefone", "Nº pagamentos", "Total pago (Kz)", "Total pendente (Kz)"])
    resumo_alunos = dados.get("resumo_por_aluno", [])
    for i, a in enumerate(resumo_alunos):
        r = 2 + i
        ws6.cell(row=r, column=1, value=a["aluno_nome"])
        ws6.cell(row=r, column=2, value=a.get("aluno_telefone") or "")
        ws6.cell(row=r, column=3, value=a["qtd_pagamentos"])
        ws6.cell(row=r, column=4, value=a["total_pago"]).number_format = FORMATO_KZ
        ws6.cell(row=r, column=5, value=a["total_pendente"]).number_format = FORMATO_KZ

    if resumo_alunos:
        # Só os 10 primeiros no gráfico, para não ficar ilegível com muitos alunos
        # (a lista já vem ordenada por total pago, do maior para o menor).
        fim_top10 = 1 + min(len(resumo_alunos), 10)
        grafico_alunos = BarChart()
        grafico_alunos.type = "bar"
        grafico_alunos.title = "Top alunos por valor pago"
        dados_grafico = Reference(ws6, min_col=4, min_row=1, max_row=fim_top10)
        cats_grafico = Reference(ws6, min_col=1, min_row=2, max_row=fim_top10)
        grafico_alunos.add_data(dados_grafico, titles_from_data=True)
        grafico_alunos.set_categories(cats_grafico)
        grafico_alunos.legend = None
        grafico_alunos.width = 18
        grafico_alunos.height = 11
        ws6.add_chart(grafico_alunos, "G2")
    _ajustar_larguras(ws6, {"A": 22, "B": 18})

    nome_ficheiro = f"relatorio_{data_inicio}_a_{data_fim}_{datetime.now().strftime('%H%M%S')}.xlsx"
    caminho = PASTA_RELATORIOS / nome_ficheiro
    wb.save(caminho)
    return str(caminho)
