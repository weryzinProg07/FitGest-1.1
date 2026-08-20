import subprocess
import sys
import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDateEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QFrame
)
from PySide6.QtCore import Qt, QDate
from PySide6.QtCharts import QChart, QChartView, QBarSeries, QBarSet, QValueAxis, QBarCategoryAxis
from PySide6.QtGui import QPainter, QColor

from database.relatorios import dados_relatorio
from reports.exportador import exportar_relatorio_excel
from config.moeda import format_kz


def _card(valor: str, label: str) -> QFrame:
    card = QFrame()
    card.setObjectName("card")
    card.setMinimumHeight(80)
    layout = QVBoxLayout()
    layout.setContentsMargins(18, 12, 18, 12)
    valor_label = QLabel(valor)
    valor_label.setObjectName("cardValor")
    layout.addWidget(valor_label)
    texto_label = QLabel(label)
    texto_label.setObjectName("cardLabel")
    layout.addWidget(texto_label)
    card.setLayout(layout)
    return card


class RelatoriosPage(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()
        self._gerar()

    def atualizar_dados(self):
        """Chamado automaticamente sempre que esta aba volta a ficar visível (mantém o período escolhido)."""
        self._gerar()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(14)

        titulo = QLabel("Relatórios")
        titulo.setObjectName("tituloPagina")
        layout.addWidget(titulo)

        # ---------- Filtro de período ----------
        filtro_row = QHBoxLayout()
        filtro_row.addWidget(QLabel("De:"))
        self.data_inicio_input = QDateEdit()
        self.data_inicio_input.setCalendarPopup(True)
        self.data_inicio_input.setDate(QDate.currentDate().addMonths(-1))
        filtro_row.addWidget(self.data_inicio_input)

        filtro_row.addWidget(QLabel("Até:"))
        self.data_fim_input = QDateEdit()
        self.data_fim_input.setCalendarPopup(True)
        self.data_fim_input.setDate(QDate.currentDate())
        filtro_row.addWidget(self.data_fim_input)

        gerar_btn = QPushButton("Gerar relatório")
        gerar_btn.setObjectName("botaoPrimario")
        gerar_btn.clicked.connect(self._gerar)
        filtro_row.addWidget(gerar_btn)

        filtro_row.addStretch()

        exportar_btn = QPushButton("Exportar para Excel")
        exportar_btn.setObjectName("botaoSecundario")
        exportar_btn.clicked.connect(self._exportar)
        filtro_row.addWidget(exportar_btn)

        layout.addLayout(filtro_row)

        # ---------- Área de conteúdo (recriada a cada geração) ----------
        self.conteudo_layout = QVBoxLayout()
        layout.addLayout(self.conteudo_layout)

        layout.addStretch()
        self.setLayout(layout)

    def _limpar_conteudo(self):
        while self.conteudo_layout.count():
            item = self.conteudo_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            else:
                sub_layout = item.layout()
                if sub_layout:
                    self._limpar_layout(sub_layout)

    def _limpar_layout(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _gerar(self):
        self._limpar_conteudo()

        data_inicio = self.data_inicio_input.date().toString("yyyy-MM-dd")
        data_fim = self.data_fim_input.date().toString("yyyy-MM-dd")
        self._dados_atuais = dados_relatorio(data_inicio, data_fim)
        self._periodo_atual = (data_inicio, data_fim)
        dados = self._dados_atuais

        # Cards resumo
        cards_row = QHBoxLayout()
        cards_row.addWidget(_card(format_kz(dados["receita_periodo"]), "Receita no período"))
        cards_row.addWidget(_card(str(dados["qtd_pagamentos"]), "Pagamentos no período"))
        cards_row.addWidget(_card(str(dados["novos_alunos"]), "Novos alunos"))
        self.conteudo_layout.addLayout(cards_row)

        # Gráfico de evolução diária da receita
        self.conteudo_layout.addWidget(self._grafico_evolucao(dados["receita_por_dia"]))

        # Tabela de pagamentos do período
        subtitulo = QLabel("Pagamentos do período")
        subtitulo.setStyleSheet("font-size: 14px; font-weight: 600; color: #5B6478; margin-top: 8px;")
        self.conteudo_layout.addWidget(subtitulo)
        self.conteudo_layout.addWidget(self._tabela_pagamentos(dados["pagamentos_detalhe"]))

    def _grafico_evolucao(self, dados_dia: list) -> QChartView:
        bar_set = QBarSet("Receita")
        bar_set.setColor(QColor("#2F5FEA"))
        bar_set.setBorderColor(QColor("#2F5FEA"))

        categorias, valores = [], []
        for row in dados_dia:
            categorias.append(row["dia"])
            valores.append(row["total"] or 0)
        if not categorias:
            categorias, valores = ["Sem dados"], [0]
        bar_set.append(valores)

        series = QBarSeries()
        series.append(bar_set)

        chart = QChart()
        chart.addSeries(series)
        chart.legend().hide()
        chart.setTitle("Evolução da receita no período (Kz)")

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
        view.setMinimumHeight(240)
        return view

    def _tabela_pagamentos(self, dados: list) -> QTableWidget:
        tabela = QTableWidget(0, 6)
        tabela.setHorizontalHeaderLabels(["Aluno", "Valor", "Forma", "Estado", "Data", "Registado por"])
        tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        tabela.setMaximumHeight(260)

        for p in dados:
            row = tabela.rowCount()
            tabela.insertRow(row)
            tabela.setItem(row, 0, QTableWidgetItem(p["aluno_nome"]))
            tabela.setItem(row, 1, QTableWidgetItem(format_kz(p["valor"])))
            tabela.setItem(row, 2, QTableWidgetItem(p["forma_pagamento"] or ""))
            estado = "Pago" if p["status"] == "pago" else "Pendente"
            tabela.setItem(row, 3, QTableWidgetItem(estado))
            tabela.setItem(row, 4, QTableWidgetItem(p["data_pagamento"] or ""))
            tabela.setItem(row, 5, QTableWidgetItem(p.get("registado_por_nome") or "—"))

        return tabela

    def _exportar(self):
        if not hasattr(self, "_dados_atuais"):
            return
        data_inicio, data_fim = self._periodo_atual
        try:
            caminho = exportar_relatorio_excel(self._dados_atuais, data_inicio, data_fim)
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível exportar: {e}")
            return

        resposta = QMessageBox.information(
            self, "Exportado", f"Relatório guardado em:\n{caminho}\n\nAbrir agora?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resposta == QMessageBox.Yes:
            self._abrir_arquivo(caminho)

    def _abrir_arquivo(self, caminho: str):
        try:
            if sys.platform == "win32":
                os.startfile(caminho)
            elif sys.platform == "darwin":
                subprocess.run(["open", caminho])
            else:
                subprocess.run(["xdg-open", caminho])
        except Exception:
            pass
