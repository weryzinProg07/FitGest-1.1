from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QPushButton,
    QMessageBox, QApplication
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from licensing.ativacao import ativar_licenca
from licensing.fingerprint import gerar_fingerprint
from ui.branding import FITGEST_LOGO_PATH, FITGEST_ICON_PATH, logo_em_cartao


class AtivacaoWindow(QWidget):
    """
    Primeira tela que o cliente vê se o programa ainda não foi ativado
    nesta máquina. Ele cola a chave que recebeu (por WhatsApp/email) e
    o programa tranca-se sozinho a este PC.
    """

    def __init__(self, on_success):
        super().__init__()
        self.on_success = on_success
        self.setWindowTitle("FitGest - Ativação")
        if FITGEST_ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(FITGEST_ICON_PATH)))
        self.setFixedSize(440, 480)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignTop)

        logo_card = logo_em_cartao(FITGEST_LOGO_PATH, largura=160)
        layout.addWidget(logo_card, alignment=Qt.AlignCenter)

        layout.addSpacing(10)

        titulo = QLabel("Ativar o FitGest")
        titulo.setObjectName("tituloPagina")
        titulo.setAlignment(Qt.AlignCenter)
        layout.addWidget(titulo)

        subtitulo = QLabel(
            "Cola abaixo a chave de ativação que recebeste. "
            "O programa fica automaticamente ligado a este computador."
        )
        subtitulo.setWordWrap(True)
        subtitulo.setAlignment(Qt.AlignCenter)
        subtitulo.setStyleSheet("color: #5B6478; font-size: 12px;")
        layout.addWidget(subtitulo)

        self.chave_input = QTextEdit()
        self.chave_input.setPlaceholderText("FITG-XXXXX-XXXXX-XXXXX-...")
        self.chave_input.setFixedHeight(100)
        layout.addWidget(self.chave_input)

        ativar_btn = QPushButton("Ativar")
        ativar_btn.setObjectName("botaoPrimario")
        ativar_btn.clicked.connect(self._handle_ativar)
        layout.addWidget(ativar_btn)

        layout.addSpacing(14)

        # Referência de suporte: caso seja preciso ajuda manual, o número
        # deste PC está sempre visível aqui (não precisa de nenhuma ação
        # do cliente, só é útil se algo correr mal).
        rodape_titulo = QLabel("Identificador deste computador (para suporte, se precisares):")
        rodape_titulo.setStyleSheet("color: #9AA3B5; font-size: 10px;")
        rodape_titulo.setWordWrap(True)
        layout.addWidget(rodape_titulo)

        linha_fingerprint = QHBoxLayout()
        self.fingerprint_label = QLabel(gerar_fingerprint())
        self.fingerprint_label.setStyleSheet("color: #5B6478; font-size: 11px; font-family: monospace;")
        linha_fingerprint.addWidget(self.fingerprint_label)
        copiar_btn = QPushButton("Copiar")
        copiar_btn.setObjectName("botaoSecundario")
        copiar_btn.setFixedWidth(70)
        copiar_btn.clicked.connect(self._copiar_fingerprint)
        linha_fingerprint.addWidget(copiar_btn)
        layout.addLayout(linha_fingerprint)

        self.setLayout(layout)

    def _copiar_fingerprint(self):
        QApplication.clipboard().setText(self.fingerprint_label.text())

    def _handle_ativar(self):
        chave_texto = self.chave_input.toPlainText().strip()
        if not chave_texto:
            QMessageBox.warning(self, "Atenção", "Cola a chave de ativação primeiro.")
            return

        resultado = ativar_licenca(chave_texto)
        if not resultado.valida:
            QMessageBox.critical(self, "Não foi possível ativar", resultado.motivo)
            return

        QMessageBox.information(self, "Ativado!", "FitGest ativado com sucesso neste computador.")
        self.on_success()
