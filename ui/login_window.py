from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from database.usuarios import autenticar
from ui.branding import FITGEST_LOGO_PATH, FITGEST_ICON_PATH, logo_em_cartao


class LoginWindow(QWidget):
    """
    Tela de login. O nível de acesso (funcionário/gerente/admin) NUNCA é
    escolhido aqui — vem automaticamente do registo do utilizador na BD.
    O tema (cor/claro/escuro) já vem aplicado a nível de aplicação, esta
    janela só precisa de existir.
    """

    def __init__(self, on_success, cor_destaque="#2F5FEA", tema="claro"):
        super().__init__()
        self.on_success = on_success
        self.setWindowTitle("FitGest")
        if FITGEST_ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(FITGEST_ICON_PATH)))
        self.setFixedSize(380, 480)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(14)
        layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        logo_card = logo_em_cartao(FITGEST_LOGO_PATH, largura=200)
        layout.addWidget(logo_card, alignment=Qt.AlignCenter)

        layout.addSpacing(16)

        subtitulo = QLabel("Entrar na tua conta")
        subtitulo.setAlignment(Qt.AlignCenter)
        subtitulo.setStyleSheet("font-size: 14px; color: #5B6478;")
        layout.addWidget(subtitulo)

        self.utilizador_input = QLineEdit()
        self.utilizador_input.setPlaceholderText("Utilizador")
        layout.addWidget(self.utilizador_input)

        self.senha_input = QLineEdit()
        self.senha_input.setPlaceholderText("Palavra-passe")
        self.senha_input.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.senha_input)

        entrar_btn = QPushButton("Entrar")
        entrar_btn.setObjectName("botaoPrimario")
        entrar_btn.setCursor(Qt.PointingHandCursor)
        entrar_btn.clicked.connect(self._handle_login)
        layout.addWidget(entrar_btn)

        linha = QFrame()
        linha.setFrameShape(QFrame.HLine)
        linha.setStyleSheet("color: #E4E8F0;")
        layout.addSpacing(10)
        layout.addWidget(linha)

        rodape = QLabel("FitGest — gestão simples para o teu ginásio")
        rodape.setAlignment(Qt.AlignCenter)
        rodape.setStyleSheet("color: #9AA3B5; font-size: 11px;")
        layout.addWidget(rodape)

        self.setLayout(layout)
        self.senha_input.returnPressed.connect(self._handle_login)

    def _handle_login(self):
        utilizador = self.utilizador_input.text().strip()
        senha = self.senha_input.text()

        if not utilizador or not senha:
            QMessageBox.warning(self, "Atenção", "Preenche utilizador e palavra-passe.")
            return

        registo = autenticar(utilizador, senha)
        if registo is None:
            QMessageBox.critical(self, "Erro", "Utilizador ou palavra-passe inválidos.")
            return

        # O papel (role) vem só daqui, do registo guardado na BD.
        self.on_success(registo)
