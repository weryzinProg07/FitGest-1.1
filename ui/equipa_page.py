from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QDialog,
    QFormLayout, QComboBox
)
from PySide6.QtCore import Qt

from database import usuarios as db_usuarios


class DialogoUsuario(QDialog):
    """
    Formulário para criar/editar um utilizador.
    'papel_atual' restringe que papéis podem ser atribuídos: um gerente só
    pode criar/editar funcionários, o admin pode atribuir qualquer papel.
    """

    def __init__(self, parent=None, usuario: dict = None, papel_atual: str = "admin"):
        super().__init__(parent)
        self.usuario = usuario
        self.papel_atual = papel_atual
        self.setWindowTitle("Editar utilizador" if usuario else "Novo utilizador")
        self.setMinimumWidth(320)
        self._build_ui()

    def _build_ui(self):
        layout = QFormLayout()

        self.nome_input = QLineEdit(self.usuario["nome"] if self.usuario else "")
        layout.addRow("Nome", self.nome_input)

        self.utilizador_input = QLineEdit(self.usuario["utilizador"] if self.usuario else "")
        if self.usuario:
            self.utilizador_input.setEnabled(False)  # nome de utilizador não muda depois de criado
        layout.addRow("Utilizador", self.utilizador_input)

        self.role_combo = QComboBox()
        papeis_permitidos = ["funcionario"] if self.papel_atual == "gerente" else \
            ["funcionario", "gerente", "admin"]
        self.role_combo.addItems(papeis_permitidos)
        if self.usuario and self.usuario["role"] in papeis_permitidos:
            self.role_combo.setCurrentText(self.usuario["role"])
        layout.addRow("Papel", self.role_combo)

        self.senha_input = QLineEdit()
        self.senha_input.setEchoMode(QLineEdit.Password)
        self.senha_input.setPlaceholderText(
            "Deixa em branco para manter" if self.usuario else "Palavra-passe"
        )
        layout.addRow("Palavra-passe", self.senha_input)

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
            "utilizador": self.utilizador_input.text().strip(),
            "role": self.role_combo.currentText(),
            "senha": self.senha_input.text(),
        }


class EquipaPage(QWidget):
    def __init__(self, usuario_logado: dict):
        super().__init__()
        self.usuario_logado = usuario_logado
        self._build_ui()
        self._recarregar()

    def atualizar_dados(self):
        """Chamado automaticamente sempre que esta aba volta a ficar visível."""
        self._recarregar()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(14)

        topo = QHBoxLayout()
        titulo = QLabel("Equipa")
        titulo.setObjectName("tituloPagina")
        topo.addWidget(titulo)
        topo.addStretch()
        novo_btn = QPushButton("+ Novo utilizador")
        novo_btn.setObjectName("botaoPrimario")
        novo_btn.clicked.connect(self._novo_usuario)
        topo.addWidget(novo_btn)
        layout.addLayout(topo)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Nome", "Utilizador", "Papel", "Estado"])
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
        layout.addLayout(rodape)

        self.setLayout(layout)

    def _recarregar(self):
        lista = db_usuarios.listar_usuarios()
        # Um gerente só gere a equipa de funcionários, não vê outros gerentes/admin
        if self.usuario_logado["role"] == "gerente":
            lista = [u for u in lista if u["role"] == "funcionario"]

        self.tabela.setRowCount(0)
        for u in lista:
            row = self.tabela.rowCount()
            self.tabela.insertRow(row)
            self.tabela.setItem(row, 0, QTableWidgetItem(u["nome"]))
            self.tabela.setItem(row, 1, QTableWidgetItem(u["utilizador"]))
            self.tabela.setItem(row, 2, QTableWidgetItem(u["role"]))
            estado = "Ativo" if u["ativo"] else "Inativo"
            self.tabela.setItem(row, 3, QTableWidgetItem(estado))
            self.tabela.item(row, 0).setData(Qt.UserRole, u["id"])

    def _linha_selecionada_id(self):
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas:
            QMessageBox.information(self, "Seleciona um utilizador", "Clica numa linha da tabela primeiro.")
            return None
        return self.tabela.item(linhas[0].row(), 0).data(Qt.UserRole)

    def _novo_usuario(self):
        dialogo = DialogoUsuario(self, papel_atual=self.usuario_logado["role"])
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            if not dados["nome"] or not dados["utilizador"] or not dados["senha"]:
                QMessageBox.warning(self, "Atenção", "Preenche nome, utilizador e palavra-passe.")
                return
            if db_usuarios.utilizador_existe(dados["utilizador"]):
                QMessageBox.warning(self, "Atenção", "Já existe um utilizador com esse nome.")
                return
            db_usuarios.criar_usuario(dados["nome"], dados["utilizador"], dados["senha"], dados["role"])
            self._recarregar()

    def _editar_selecionado(self, *_):
        usuario_id = self._linha_selecionada_id()
        if usuario_id is None:
            return
        usuario = next((u for u in db_usuarios.listar_usuarios() if u["id"] == usuario_id), None)
        dialogo = DialogoUsuario(self, usuario=usuario, papel_atual=self.usuario_logado["role"])
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            db_usuarios.atualizar_usuario(
                usuario_id, dados["nome"], dados["role"],
                nova_senha=dados["senha"] if dados["senha"] else None,
            )
            self._recarregar()

    def _alternar_ativo(self):
        usuario_id = self._linha_selecionada_id()
        if usuario_id is None:
            return
        if usuario_id == self.usuario_logado["id"]:
            QMessageBox.warning(self, "Atenção", "Não podes desativar a tua própria conta.")
            return
        usuario = next((u for u in db_usuarios.listar_usuarios() if u["id"] == usuario_id), None)
        db_usuarios.definir_ativo(usuario_id, not usuario["ativo"])
        self._recarregar()
