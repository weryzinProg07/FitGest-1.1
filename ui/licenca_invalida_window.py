from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtCore import Qt

from licensing.fingerprint import gerar_fingerprint
from ui.branding import FITGEST_LOGO_PATH, logo_em_cartao


class LicencaInvalidaWindow(QWidget):
    """
    Ecrã mostrado quando não há licença válida. O PC do cliente não tem
    Python instalado — só o .exe — por isso o fingerprint tem de aparecer
    AQUI, pronto a copiar, em vez de pedir para correr um script.
    """

    def __init__(self, motivo: str, on_verificar_novamente):
        super().__init__()
        self.on_verificar_novamente = on_verificar_novamente
        self.setWindowTitle("FitGest - Licença necessária")
        self.setFixedSize(420, 420)
        self._build_ui(motivo)

    def _build_ui(self, motivo: str):
        layout = QVBoxLayout()
        layout.setContentsMargins(36, 36, 36, 36)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        layout.addWidget(logo_em_cartao(FITGEST_LOGO_PATH, largura=160), alignment=Qt.AlignCenter)
        layout.addSpacing(10)

        titulo = QLabel("Este computador ainda não tem uma licença ativa")
        titulo.setWordWrap(True)
        titulo.setAlignment(Qt.AlignCenter)
        titulo.setStyleSheet("font-size: 15px; font-weight: 700;")
        layout.addWidget(titulo)

        motivo_label = QLabel(motivo)
        motivo_label.setWordWrap(True)
        motivo_label.setAlignment(Qt.AlignCenter)
        motivo_label.setStyleSheet("color: #5B6478; font-size: 12px;")
        layout.addWidget(motivo_label)

        layout.addSpacing(10)

        instrucao = QLabel("Envia este código ao teu fornecedor do FitGest para ativares o programa:")
        instrucao.setWordWrap(True)
        instrucao.setAlignment(Qt.AlignCenter)
        instrucao.setStyleSheet("font-size: 12px;")
        layout.addWidget(instrucao)

        self.fingerprint_input = QLineEdit(gerar_fingerprint())
        self.fingerprint_input.setReadOnly(True)
        self.fingerprint_input.setAlignment(Qt.AlignCenter)
        self.fingerprint_input.setStyleSheet("font-size: 15px; font-weight: 700; letter-spacing: 1px;")
        layout.addWidget(self.fingerprint_input)

        copiar_btn = QPushButton("Copiar código")
        copiar_btn.setObjectName("botaoPrimario")
        copiar_btn.clicked.connect(self._copiar_fingerprint)
        layout.addWidget(copiar_btn)

        layout.addSpacing(16)

        rodape = QLabel("Depois de receberes o ficheiro licenca.key, coloca-o nesta mesma pasta do programa:")
        rodape.setWordWrap(True)
        rodape.setAlignment(Qt.AlignCenter)
        rodape.setStyleSheet("color: #9AA3B5; font-size: 11px;")
        layout.addWidget(rodape)

        verificar_btn = QPushButton("Já coloquei o ficheiro — verificar novamente")
        verificar_btn.setObjectName("botaoSecundario")
        verificar_btn.clicked.connect(self.on_verificar_novamente)
        layout.addWidget(verificar_btn)

        self.setLayout(layout)

    def _copiar_fingerprint(self):
        QGuiApplication.clipboard().setText(self.fingerprint_input.text())
        QMessageBox.information(self, "Copiado", "Código copiado. Podes colar e enviar.")
