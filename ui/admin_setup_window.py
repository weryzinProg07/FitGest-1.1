from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from database.usuarios import criar_usuario
from ui.branding import FITGEST_ICON_PATH


class AdminSetupWindow(QWidget):
    """
    Só aparece uma vez: quando a BD ainda não tem nenhum utilizador.
    Cria a primeira conta, sempre com o papel 'admin'.
    """

    def __init__(self, on_success):
        super().__init__()
        self.on_success = on_success
        self.setWindowTitle("FitGest - Configuração inicial")
        if FITGEST_ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(FITGEST_ICON_PATH)))
        self.setFixedSize(380, 420)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignTop)

        titulo = QLabel("Bem-vindo ao FitGest")
        titulo.setObjectName("tituloPagina")
        layout.addWidget(titulo)

        subtitulo = QLabel("Cria a tua conta de administrador para começar.")
        subtitulo.setStyleSheet("color: #5B6478;")
        subtitulo.setWordWrap(True)
        layout.addWidget(subtitulo)

        layout.addSpacing(10)

        self.nome_input = QLineEdit()
        self.nome_input.setPlaceholderText("O teu nome")
        layout.addWidget(self.nome_input)

        self.utilizador_input = QLineEdit()
        self.utilizador_input.setPlaceholderText("Nome de utilizador")
        layout.addWidget(self.utilizador_input)

        self.senha_input = QLineEdit()
        self.senha_input.setPlaceholderText("Palavra-passe")
        self.senha_input.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.senha_input)

        self.confirmar_input = QLineEdit()
        self.confirmar_input.setPlaceholderText("Confirmar palavra-passe")
        self.confirmar_input.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.confirmar_input)

        continuar_btn = QPushButton("Criar conta e continuar")
        continuar_btn.setObjectName("botaoPrimario")
        continuar_btn.clicked.connect(self._handle_criar)
        layout.addWidget(continuar_btn)

        self.setLayout(layout)

    def _handle_criar(self):
        nome = self.nome_input.text().strip()
        utilizador = self.utilizador_input.text().strip()
        senha = self.senha_input.text()
        confirmar = self.confirmar_input.text()

        if not all([nome, utilizador, senha, confirmar]):
            QMessageBox.warning(self, "Atenção", "Preenche todos os campos.")
            return

        if senha != confirmar:
            QMessageBox.warning(self, "Atenção", "As palavras-passe não coincidem.")
            return

        if len(senha) < 6:
            QMessageBox.warning(self, "Atenção", "Usa uma palavra-passe com pelo menos 6 caracteres.")
            return

        try:
            criar_usuario(nome, utilizador, senha, role="admin")
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível criar a conta: {e}")
            return

        self.on_success()
