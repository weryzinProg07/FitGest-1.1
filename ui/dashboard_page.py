from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QPushButton, QMenu
)
from PySide6.QtCore import Qt
from PySide6.QtCharts import (
    QChart, QChartView, QBarSeries, QBarSet, QValueAxis,
    QBarCategoryAxis, QPieSeries
)
from PySide6.QtGui import QPainter, QColor, QAction

from database.relatorios import estatisticas_dashboard
from database.alunos import listar_alertas
from ui.theme import cores_grafico
from config.moeda import format_kz


def _botao_notificacoes(alertas: dict, usuario_logado: dict, parent_widget) -> QPushButton:
    total = len(alertas["a_expirar"]) + len(alertas["atrasados"])

    botao = QPushButton(f"🔔 {total}" if total else "🔔")
    botao.setObjectName("botaoSecundario")
    if total:
        botao.setStyleSheet(
            "QPushButton#botaoSecundario { border: 1px solid #E74C3C; color: #E74C3C; font-weight: 700; }"
        )

    menu = QMenu(parent_widget)

    if total == 0:
        acao_vazia = QAction("Sem alertas no momento", parent_widget)
        acao_vazia.setEnabled(False)
        menu.addAction(acao_vazia)
    else:
        if alertas["atrasados"]:
            titulo_atrasados = QAction("⚠ Pagamentos em atraso", parent_widget)
            titulo_atrasados.setEnabled(False)
            menu.addAction(titulo_atrasados)
            for item in alertas["atrasados"]:
                _adicionar_item_alerta(menu, item, usuario_logado, parent_widget)
            menu.addSeparator()

        if alertas["a_expirar"]:
            titulo_expirar = QAction("⏳ A expirar em breve", parent_widget)
            titulo_expirar.setEnabled(False)
            menu.addAction(titulo_expirar)
            for item in alertas["a_expirar"]:
                _adicionar_item_alerta(menu, item, usuario_logado, parent_widget)

    botao.setMenu(menu)
    return botao


def _adicionar_item_alerta(menu: QMenu, item: dict, usuario_logado: dict, parent_widget):
    acao = QAction(item["mensagem"], parent_widget)
    aluno_id = item["aluno_id"]

    def abrir_ficha():
        from ui.aluno_detalhe_dialog import AlunoDetalheDialog
        dialogo = AlunoDetalheDialog(aluno_id, usuario_logado=usuario_logado, parent=parent_widget)
        dialogo.exec()

    acao.triggered.connect(abrir_ficha)
    menu.addAction(acao)


def _card(valor: str, label: str, destaque: bool = False) -> QFrame:
    card = QFrame()
    card.setObjectName("card")
    card.setMinimumHeight(85)
    layout = QVBoxLayout()
    layout.setContentsMargins(18, 14, 18, 14)

    valor_label = QLabel(valor)
    valor_label.setObjectName("cardValor")
    if destaque:
        valor_label.setStyleSheet("color: #2F5FEA; font-size: 24px; font-weight: 700;")
    layout.addWidget(valor_label)

    texto_label = QLabel(label)
    texto_label.setObjectName("cardLabel")
    layout.addWidget(texto_label)

    card.setLayout(layout)
    return card


def _grafico_receita(dados: list, tema: str) -> QChartView:
    cores = cores_grafico(tema)

    bar_set = QBarSet("Receita")
    bar_set.setColor(QColor(cores["linha_principal"]))
    bar_set.setBorderColor(QColor(cores["linha_principal"]))

    categorias, valores = [], []
    for row in dados:
        categorias.append(row["mes"] or "-")
        valores.append(row["total"] or 0)
    if not categorias:
        categorias, valores = ["Sem dados"], [0]
    bar_set.append(valores)

    series = QBarSeries()
    series.append(bar_set)

    chart = QChart()
    chart.addSeries(series)
    chart.legend().hide()
    chart.setTitle("Receita nos últimos meses (Kz)")
    chart.setAnimationOptions(QChart.SeriesAnimations)

    eixo_x = QBarCategoryAxis()
    eixo_x.append(categorias)
    chart.addAxis(eixo_x, Qt.AlignBottom)
    series.attachAxis(eixo_x)

    eixo_y = QValueAxis()
    maior = max(valores) if valores else 0
    eixo_y.setRange(0, maior * 1.2 if maior > 0 else 10)
    chart.addAxis(eixo_y, Qt.AlignLeft)
    series.attachAxis(eixo_y)

    view = QChartView(chart)
    view.setRenderHint(QPainter.Antialiasing)
    view.setMinimumHeight(260)
    return view


def _grafico_planos(dados: list) -> QChartView:
    cores_disponiveis = ["#2F5FEA", "#2ECC71", "#F39C12", "#9B59B6", "#E74C3C", "#14213D"]

    series = QPieSeries()
    if dados:
        for i, row in enumerate(dados):
            fatia = series.append(f"{row['plano']} ({row['total']})", row["total"])
            fatia.setBrush(QColor(cores_disponiveis[i % len(cores_disponiveis)]))
            fatia.setLabelVisible(True)
    else:
        series.append("Sem alunos", 1)

    chart = QChart()
    chart.addSeries(series)
    chart.setTitle("Alunos ativos por plano")
    chart.legend().setVisible(True)
    chart.legend().setAlignment(Qt.AlignBottom)

    view = QChartView(chart)
    view.setRenderHint(QPainter.Antialiasing)
    view.setMinimumHeight(260)
    return view


def _tabela_ultimos_pagamentos(dados: list) -> QTableWidget:
    tabela = QTableWidget(0, 4)
    tabela.setHorizontalHeaderLabels(["Aluno", "Valor", "Data", "Estado"])
    tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    tabela.setEditTriggers(QTableWidget.NoEditTriggers)
    tabela.setMaximumHeight(190)

    for p in dados:
        row = tabela.rowCount()
        tabela.insertRow(row)
        tabela.setItem(row, 0, QTableWidgetItem(p["aluno_nome"]))
        tabela.setItem(row, 1, QTableWidgetItem(format_kz(p["valor"])))
        tabela.setItem(row, 2, QTableWidgetItem(p["data_pagamento"] or ""))
        estado = "Pago" if p["status"] == "pago" else "Pendente"
        tabela.setItem(row, 3, QTableWidgetItem(estado))

    return tabela


class DashboardPage(QWidget):
    def __init__(self, tema: str = "claro", usuario_logado: dict = None):
        super().__init__()
        self.tema = tema
        self.usuario_logado = usuario_logado or {"id": None, "nome": "Sistema", "role": "funcionario"}
        self._build_ui()

    def atualizar_dados(self):
        """Chamado automaticamente sempre que esta aba volta a ficar visível."""
        layout_antigo = self.layout()
        if layout_antigo is not None:
            while layout_antigo.count():
                item = layout_antigo.takeAt(0)
                w = item.widget()
                if w:
                    w.deleteLater()
                else:
                    sub = item.layout()
                    if sub:
                        while sub.count():
                            sub_item = sub.takeAt(0)
                            if sub_item.widget():
                                sub_item.widget().deleteLater()
            from PySide6.QtWidgets import QWidget as _QWidget
            _QWidget().setLayout(layout_antigo)  # "desengata" o layout antigo desta widget
        self._build_ui()

    def _build_ui(self):
        stats = estatisticas_dashboard()

        layout = QVBoxLayout()
        layout.setSpacing(18)

        titulo_row = QHBoxLayout()
        titulo = QLabel("Dashboard")
        titulo.setObjectName("tituloPagina")
        titulo_row.addWidget(titulo)
        titulo_row.addStretch()

        alertas = listar_alertas(limite_dias_aviso=5)
        titulo_row.addWidget(_botao_notificacoes(alertas, self.usuario_logado, self))
        layout.addLayout(titulo_row)

        # ---------- Cards ----------
        grid_cards = QGridLayout()
        grid_cards.setSpacing(14)
        grid_cards.addWidget(_card(str(stats["total_alunos_ativos"]), "Alunos ativos", destaque=True), 0, 0)
        grid_cards.addWidget(_card(str(stats["total_alunos_inativos"]), "Alunos inativos"), 0, 1)
        grid_cards.addWidget(_card(format_kz(stats["receita_mes"]), "Receita este mês", destaque=True), 0, 2)
        grid_cards.addWidget(_card(format_kz(stats["receita_total"]), "Receita total"), 0, 3)
        grid_cards.addWidget(
            _card(f"{stats['pendentes_qtd']} ({format_kz(stats['pendentes_valor'])})", "Pagamentos pendentes"),
            1, 0, 1, 2,
        )
        grid_cards.addWidget(_card(str(stats["faturas_emitidas"]), "Faturas emitidas"), 1, 2)
        layout.addLayout(grid_cards)

        # ---------- Gráficos lado a lado ----------
        graficos_row = QHBoxLayout()
        graficos_row.setSpacing(14)
        graficos_row.addWidget(_grafico_receita(stats["receita_por_mes"], self.tema), stretch=2)
        graficos_row.addWidget(_grafico_planos(stats["alunos_por_plano"]), stretch=1)
        layout.addLayout(graficos_row)

        # ---------- Últimos pagamentos ----------
        subtitulo = QLabel("Últimos pagamentos")
        subtitulo.setStyleSheet("font-size: 14px; font-weight: 600; color: #5B6478;")
        layout.addWidget(subtitulo)
        layout.addWidget(_tabela_ultimos_pagamentos(stats["ultimos_pagamentos"]))

        layout.addStretch()
        self.setLayout(layout)
