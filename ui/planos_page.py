from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QDialog,
    QFormLayout, QDoubleSpinBox, QSpinBox
)
from PySide6.QtCore import Qt

from database import planos as db_planos
from config.moeda import format_kz
from config.permissoes import pode_excluir_registros


class DialogoPlano(QDialog):
    def __init__(self, parent=None, plano: dict = None):
        super().__init__(parent)
        self.plano = plano
        self.setWindowTitle("Editar plano" if plano else "Novo plano")
        self.setMinimumWidth(300)
        self._build_ui()

    def _build_ui(self):
        layout = QFormLayout()

        self.nome_input = QLineEdit(self.plano["nome"] if self.plano else "")
        layout.addRow("Nome", self.nome_input)

        self.preco_input = QDoubleSpinBox()
        self.preco_input.setRange(0, 10_000_000)
        self.preco_input.setSuffix(" Kz")
        self.preco_input.setDecimals(2)
        self.preco_input.setValue(self.plano["preco"] if self.plano else 0)
        layout.addRow("Preço", self.preco_input)

        self.duracao_input = QSpinBox()
        self.duracao_input.setRange(0, 365)
        self.duracao_input.setSuffix(" dias")
        self.duracao_input.setSpecialValueText("0 dias (só inscrição, sem acesso)")
        self.duracao_input.setValue(self.plano["duracao_dias"] if self.plano else 30)
        layout.addRow("Duração", self.duracao_input)

        botoes = QHBoxLayout()
        salvar_btn = QPushButton("Salvar")
        salvar_btn.setObjectName("botaoPrimario")
        salvar_btn.clicked.connect(self.accept)
        cancelar_btn = QPushButton("Cancelar")
        cancelar_btn.setObjectName("botaoSecundario")
        cancelar_btn.clicked.connect(self.reject)
        botoes.addWidget(cancelar_btn)
        botoes.addWidget(salvar_btn)
        layout.addRow(botoes)

        self.setLayout(layout)

    def dados(self) -> dict:
        return {
            "nome": self.nome_input.text().strip(),
            "preco": self.preco_input.value(),
            "duracao_dias": self.duracao_input.value(),
        }


class PlanosPage(QWidget):
    def __init__(self, usuario_logado: dict = None):
        super().__init__()
        self.usuario_logado = usuario_logado or {"role": "funcionario"}
        self._build_ui()
        self._recarregar()

    def atualizar_dados(self):
        """Chamado automaticamente sempre que esta aba volta a ficar visível."""
        self._recarregar()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(14)

        topo = QHBoxLayout()
        titulo = QLabel("Planos")
        titulo.setObjectName("tituloPagina")
        topo.addWidget(titulo)
        topo.addStretch()
        novo_btn = QPushButton("+ Novo plano")
        novo_btn.setObjectName("botaoPrimario")
        novo_btn.clicked.connect(self._novo_plano)
        topo.addWidget(novo_btn)
        layout.addLayout(topo)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Nome", "Preço", "Duração", "Estado"])
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabela.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabela.cellDoubleClicked.connect(self._editar_selecionado)
        layout.addWidget(self.tabela)

        rodape = QHBoxLayout()
        rodape.addStretch()
        editar_btn = QPushButton("Editar")
        editar_btn.setObjectName("botaoSecundario")
        editar_btn.clicked.connect(self._editar_selecionado)
        toggle_btn = QPushButton("Ativar/Desativar")
        toggle_btn.setObjectName("botaoSecundario")
        toggle_btn.clicked.connect(self._alternar_ativo)
        rodape.addWidget(editar_btn)
        rodape.addWidget(toggle_btn)

        if pode_excluir_registros(self.usuario_logado.get("role")):
            excluir_btn = QPushButton("Excluir")
            excluir_btn.setObjectName("botaoSecundario")
            excluir_btn.setStyleSheet("color: #E74C3C;")
            excluir_btn.clicked.connect(self._excluir_selecionado)
            rodape.addWidget(excluir_btn)

        layout.addLayout(rodape)

        self.setLayout(layout)

    def _recarregar(self):
        lista = db_planos.listar_planos()
        self.tabela.setRowCount(0)
        for plano in lista:
            row = self.tabela.rowCount()
            self.tabela.insertRow(row)
            self.tabela.setItem(row, 0, QTableWidgetItem(plano["nome"]))
            self.tabela.setItem(row, 1, QTableWidgetItem(format_kz(plano["preco"])))
            self.tabela.setItem(row, 2, QTableWidgetItem(f"{plano['duracao_dias']} dias"))
            estado = "Ativo" if plano["ativo"] else "Inativo"
            self.tabela.setItem(row, 3, QTableWidgetItem(estado))
            self.tabela.item(row, 0).setData(Qt.UserRole, plano["id"])

    def _linha_selecionada_id(self):
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas:
            QMessageBox.information(self, "Seleciona um plano", "Clica numa linha da tabela primeiro.")
            return None
        return self.tabela.item(linhas[0].row(), 0).data(Qt.UserRole)

    def _novo_plano(self):
        dialogo = DialogoPlano(self)
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            if not dados["nome"]:
                QMessageBox.warning(self, "Atenção", "O nome do plano é obrigatório.")
                return
            db_planos.criar_plano(**dados)
            self._recarregar()

    def _editar_selecionado(self, *_):
        plano_id = self._linha_selecionada_id()
        if plano_id is None:
            return
        plano = next((p for p in db_planos.listar_planos() if p["id"] == plano_id), None)
        dialogo = DialogoPlano(self, plano=plano)
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            db_planos.atualizar_plano(plano_id, dados["nome"], dados["preco"], dados["duracao_dias"])
            self._recarregar()

    def _alternar_ativo(self):
        plano_id = self._linha_selecionada_id()
        if plano_id is None:
            return
        plano = next((p for p in db_planos.listar_planos() if p["id"] == plano_id), None)
        db_planos.definir_ativo(plano_id, not plano["ativo"])
        self._recarregar()

    def _excluir_selecionado(self):
        plano_id = self._linha_selecionada_id()
        if plano_id is None:
            return
        plano = next((p for p in db_planos.listar_planos() if p["id"] == plano_id), None)
        resposta = QMessageBox.question(
            self, "Confirmar exclusão",
            f"Apagar o plano \"{plano['nome']}\" do catálogo? Alunos e pagamentos já "
            "registados com este plano não são afetados.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resposta == QMessageBox.Yes:
            db_planos.excluir_plano(plano_id)
            self._recarregar()
