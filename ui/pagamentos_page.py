import subprocess
import sys

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QDialog,
    QFormLayout, QComboBox, QDoubleSpinBox, QDateEdit, QCheckBox
)
from PySide6.QtCore import Qt, QDate

from database import pagamentos as db_pagamentos
from database.alunos import listar_alunos
from database.planos import listar_planos
from config.moeda import format_kz
from config.permissoes import pode_excluir_registros
from reports.fatura import pre_visualizar_fatura, emitir_fatura
from ui.fatura_preview_dialog import DialogoPreviewFatura


class DialogoPagamento(QDialog):
    """
    Serve tanto para registar um pagamento novo como para corrigir um já
    existente — passa 'pagamento_existente' para entrar em modo de edição.
    """

    def __init__(self, parent=None, aluno_id_fixo: int = None, pagamento_existente: dict = None,
                 titulo_customizado: str = None):
        super().__init__(parent)
        self.aluno_id_fixo = aluno_id_fixo
        self.pagamento_existente = pagamento_existente
        if titulo_customizado:
            self.setWindowTitle(titulo_customizado)
        else:
            self.setWindowTitle("Corrigir pagamento" if pagamento_existente else "Registar pagamento")
        self.setMinimumWidth(340)
        self._build_ui()

    def _build_ui(self):
        layout = QFormLayout()

        aluno_id_para_fixar = self.aluno_id_fixo
        if self.pagamento_existente:
            aluno_id_para_fixar = self.pagamento_existente["aluno_id"]

        self.aluno_combo = QComboBox()
        self._alunos = listar_alunos(apenas_ativos=True)
        indice_fixo = 0
        for i, aluno in enumerate(self._alunos):
            self.aluno_combo.addItem(aluno["nome"], aluno["id"])
            if aluno_id_para_fixar is not None and aluno["id"] == aluno_id_para_fixar:
                indice_fixo = i
        if aluno_id_para_fixar is not None:
            self.aluno_combo.setCurrentIndex(indice_fixo)
            self.aluno_combo.setEnabled(False)  # não faz sentido trocar o aluno de um pagamento
        layout.addRow("Aluno", self.aluno_combo)

        # Lista de seleção normal (igual ao combo de aluno) — antes estava
        # editável e virava uma caixa de texto por engano.
        self.plano_combo = QComboBox()
        self._planos = listar_planos(apenas_ativos=True)
        for plano in self._planos:
            self.plano_combo.addItem(plano["nome"], plano["preco"])
        if self.pagamento_existente and self.pagamento_existente.get("plano"):
            indice_plano = self.plano_combo.findText(self.pagamento_existente["plano"])
            if indice_plano == -1:
                self.plano_combo.addItem(self.pagamento_existente["plano"])
                indice_plano = self.plano_combo.count() - 1
            self.plano_combo.setCurrentIndex(indice_plano)
        self.plano_combo.currentIndexChanged.connect(self._preencher_valor_do_plano)
        layout.addRow("Plano", self.plano_combo)

        self.valor_input = QDoubleSpinBox()
        self.valor_input.setRange(0, 10_000_000)
        self.valor_input.setSuffix(" Kz")
        self.valor_input.setDecimals(2)
        layout.addRow("Valor", self.valor_input)

        if self.pagamento_existente:
            self.valor_input.setValue(self.pagamento_existente["valor"])
        else:
            self._preencher_valor_do_plano()

        self.forma_combo = QComboBox()
        self.forma_combo.addItems(["Numerário", "Transferência", "Multicaixa", "TPA"])
        if self.pagamento_existente and self.pagamento_existente.get("forma_pagamento"):
            indice_forma = self.forma_combo.findText(self.pagamento_existente["forma_pagamento"])
            if indice_forma >= 0:
                self.forma_combo.setCurrentIndex(indice_forma)
        layout.addRow("Forma de pagamento", self.forma_combo)

        self.data_input = QDateEdit()
        self.data_input.setCalendarPopup(True)
        if self.pagamento_existente and self.pagamento_existente.get("data_pagamento"):
            self.data_input.setDate(QDate.fromString(self.pagamento_existente["data_pagamento"], "yyyy-MM-dd"))
        else:
            self.data_input.setDate(QDate.currentDate())
        layout.addRow("Data", self.data_input)

        self.pago_checkbox = QCheckBox("Já foi pago")
        if self.pagamento_existente:
            self.pago_checkbox.setChecked(self.pagamento_existente["status"] == "pago")
        else:
            self.pago_checkbox.setChecked(True)
        layout.addRow("", self.pago_checkbox)

        botoes = QHBoxLayout()
        salvar_btn = QPushButton("Salvar alteração" if self.pagamento_existente else "Registar")
        salvar_btn.setObjectName("botaoPrimario")
        salvar_btn.clicked.connect(self.accept)
        cancelar_btn = QPushButton("Cancelar")
        cancelar_btn.setObjectName("botaoSecundario")
        cancelar_btn.clicked.connect(self.reject)
        botoes.addWidget(cancelar_btn)
        botoes.addWidget(salvar_btn)
        layout.addRow(botoes)

        self.setLayout(layout)

    def _preencher_valor_do_plano(self):
        preco = self.plano_combo.currentData()
        if preco is not None:
            self.valor_input.setValue(preco)

    def dados(self) -> dict:
        return {
            "aluno_id": self.aluno_combo.currentData(),
            "plano": self.plano_combo.currentText().strip(),
            "valor": self.valor_input.value(),
            "forma_pagamento": self.forma_combo.currentText(),
            "data_pagamento": self.data_input.date().toString("yyyy-MM-dd"),
            "status": "pago" if self.pago_checkbox.isChecked() else "pendente",
        }


class PagamentosPage(QWidget):
    def __init__(self, usuario: dict):
        super().__init__()
        self.usuario = usuario
        self._build_ui()
        self._recarregar()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(14)

        topo = QHBoxLayout()
        titulo = QLabel("Pagamentos")
        titulo.setObjectName("tituloPagina")
        topo.addWidget(titulo)
        topo.addStretch()

        self.busca_input = QLineEdit()
        self.busca_input.setPlaceholderText("Pesquisar por aluno...")
        self.busca_input.setFixedWidth(220)
        self.busca_input.textChanged.connect(self._recarregar)
        topo.addWidget(self.busca_input)

        novo_btn = QPushButton("+ Registar pagamento")
        novo_btn.setObjectName("botaoPrimario")
        novo_btn.clicked.connect(self._novo_pagamento)
        topo.addWidget(novo_btn)

        layout.addLayout(topo)

        self.tabela = QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(
            ["Aluno", "Plano", "Valor", "Forma", "Data", "Estado"]
        )
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabela.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.tabela)

        rodape = QHBoxLayout()
        rodape.addStretch()
        self.marcar_pago_btn = QPushButton("Marcar como pago")
        self.marcar_pago_btn.setObjectName("botaoSecundario")
        self.marcar_pago_btn.clicked.connect(self._marcar_pago)
        rodape.addWidget(self.marcar_pago_btn)

        # Corrigir/excluir são ações sensíveis (mexem no histórico financeiro
        # e no prazo de acesso) — reservadas a admin e gerente.
        if pode_excluir_registros(self.usuario.get("role")):
            self.corrigir_btn = QPushButton("Corrigir")
            self.corrigir_btn.setObjectName("botaoSecundario")
            self.corrigir_btn.clicked.connect(self._corrigir_pagamento)
            rodape.addWidget(self.corrigir_btn)

            self.excluir_btn = QPushButton("Excluir")
            self.excluir_btn.setObjectName("botaoSecundario")
            self.excluir_btn.setStyleSheet("color: #E74C3C;")
            self.excluir_btn.clicked.connect(self._excluir_pagamento)
            rodape.addWidget(self.excluir_btn)

        self.fatura_btn = QPushButton("Emitir fatura")
        self.fatura_btn.setObjectName("botaoPrimario")
        self.fatura_btn.clicked.connect(self._emitir_fatura)
        rodape.addWidget(self.fatura_btn)
        layout.addLayout(rodape)

        self.setLayout(layout)

    def _recarregar(self):
        lista = db_pagamentos.listar_pagamentos(termo_busca=self.busca_input.text().strip())
        self.tabela.setRowCount(0)
        for p in lista:
            row = self.tabela.rowCount()
            self.tabela.insertRow(row)
            self.tabela.setItem(row, 0, QTableWidgetItem(p["aluno_nome"]))
            self.tabela.setItem(row, 1, QTableWidgetItem(p["plano"] or ""))
            self.tabela.setItem(row, 2, QTableWidgetItem(format_kz(p["valor"])))
            self.tabela.setItem(row, 3, QTableWidgetItem(p["forma_pagamento"] or ""))
            self.tabela.setItem(row, 4, QTableWidgetItem(p["data_pagamento"] or ""))
            estado = "Pago" if p["status"] == "pago" else "Pendente"
            self.tabela.setItem(row, 5, QTableWidgetItem(estado))
            self.tabela.item(row, 0).setData(Qt.UserRole, p["id"])

    def atualizar_dados(self):
        """Chamado automaticamente sempre que esta aba volta a ficar visível."""
        self._recarregar()

    def _linha_selecionada_id(self):
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas:
            QMessageBox.information(self, "Seleciona um pagamento", "Clica numa linha da tabela primeiro.")
            return None
        return self.tabela.item(linhas[0].row(), 0).data(Qt.UserRole)

    def _novo_pagamento(self):
        if not listar_alunos(apenas_ativos=True):
            QMessageBox.information(self, "Sem alunos", "Cria primeiro um aluno na aba Alunos.")
            return

        dialogo = DialogoPagamento(self)
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            db_pagamentos.registar_pagamento(
                aluno_id=dados["aluno_id"], valor=dados["valor"], plano=dados["plano"],
                forma_pagamento=dados["forma_pagamento"], status=dados["status"],
                data_pagamento=dados["data_pagamento"], registado_por=self.usuario["id"],
            )
            self._recarregar()

    def _marcar_pago(self):
        pagamento_id = self._linha_selecionada_id()
        if pagamento_id is None:
            return
        db_pagamentos.marcar_como_pago(pagamento_id)
        self._recarregar()

    def _corrigir_pagamento(self):
        pagamento_id = self._linha_selecionada_id()
        if pagamento_id is None:
            return
        pagamento = db_pagamentos.obter_pagamento(pagamento_id)
        dialogo = DialogoPagamento(self, pagamento_existente=pagamento)
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            db_pagamentos.atualizar_pagamento(
                pagamento_id, valor=dados["valor"], plano=dados["plano"],
                forma_pagamento=dados["forma_pagamento"], status=dados["status"],
                data_pagamento=dados["data_pagamento"],
            )
            self._recarregar()

    def _excluir_pagamento(self):
        pagamento_id = self._linha_selecionada_id()
        if pagamento_id is None:
            return
        pagamento = db_pagamentos.obter_pagamento(pagamento_id)
        resposta = QMessageBox.question(
            self, "Confirmar exclusão",
            f"Apagar o pagamento de {pagamento['aluno_nome']} ({format_kz(pagamento['valor'])})?\n\n"
            "Se estava marcado como pago, os dias de acesso que ele tinha concedido "
            "ao aluno também serão retirados.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resposta == QMessageBox.Yes:
            db_pagamentos.excluir_pagamento(pagamento_id)
            self._recarregar()

    def _emitir_fatura(self):
        pagamento_id = self._linha_selecionada_id()
        if pagamento_id is None:
            return
        try:
            caminho_preview = pre_visualizar_fatura(pagamento_id)
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível gerar a pré-visualização: {e}")
            return

        dialogo = DialogoPreviewFatura(caminho_preview, parent=self)
        if dialogo.exec() != QDialog.Accepted or not dialogo.confirmado:
            return  # utilizador cancelou, nada é gravado nem numerado

        try:
            caminho_final = emitir_fatura(pagamento_id)
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível emitir a fatura: {e}")
            return

        resposta = QMessageBox.information(
            self, "Fatura emitida", f"Fatura guardada em:\n{caminho_final}\n\nAbrir agora?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resposta == QMessageBox.Yes:
            self._abrir_arquivo(caminho_final)

    def _abrir_arquivo(self, caminho: str):
        try:
            if sys.platform == "win32":
                import os
                os.startfile(caminho)
            elif sys.platform == "darwin":
                subprocess.run(["open", caminho])
            else:
                subprocess.run(["xdg-open", caminho])
        except Exception:
            pass
