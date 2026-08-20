"""
Identidade visual fixa do FitGest (o produto).

IMPORTANTE: o caminho abaixo é FIXO no código. Não existe nenhuma tela na
aplicação que permita trocar este logo — só alterando este ficheiro é que
muda. É diferente do logo da EMPRESA/ginásio (esse sim é editável pelo
admin em Configurações, e fica em config/empresa.py + assets/logos/).
"""

from pathlib import Path

from PySide6.QtWidgets import QLabel, QFrame, QVBoxLayout
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt

from config.caminhos import pasta_recursos

FITGEST_LOGO_PATH = pasta_recursos() / "assets" / "branding" / "fitgest_logo.png"
FITGEST_ICON_PATH = pasta_recursos() / "assets" / "branding" / "fitgest_icon.ico"


def logo_em_cartao(caminho, largura: int, padding: int = 10) -> QFrame:
    """
    Mostra um logo dentro de um pequeno cartão branco com cantos arredondados.
    Isto garante que o logo (que tem texto escuro) continua legível mesmo
    quando o resto da interface está em modo escuro.
    """
    cartao = QFrame()
    cartao.setObjectName("cartaoLogo")
    cartao.setStyleSheet(
        "#cartaoLogo { background-color: #FFFFFF; border-radius: 10px; }"
    )
    layout = QVBoxLayout()
    layout.setContentsMargins(padding, padding, padding, padding)

    label = QLabel()
    if caminho and Path(caminho).exists():
        pixmap = QPixmap(str(caminho)).scaledToWidth(largura, Qt.SmoothTransformation)
        label.setPixmap(pixmap)
    else:
        label.setText("Logo")
        label.setStyleSheet("color: #9AA3B5;")
    label.setAlignment(Qt.AlignCenter)
    layout.addWidget(label)

    cartao.setLayout(layout)
    return cartao
