from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtCore import Qt


class DialogoPreviewFatura(QDialog):
    """
    Mostra o PDF da fatura (rascunho) antes de o utilizador confirmar a
    emissão definitiva. Só depois de clicar em 'Confirmar e emitir' é que
    o número sequencial é atribuído e a fatura fica registada.
    """

    def __init__(self, caminho_pdf: str, parent=None):
        super().__init__(parent)
        self.confirmado = False
        self.setWindowTitle("Pré-visualização da fatura")
        self.resize(480, 520)
        self._build_ui(caminho_pdf)

    def _build_ui(self, caminho_pdf: str):
        layout = QVBoxLayout()

        aviso = QLabel("Confere os dados antes de emitir. A fatura só fica registada depois de confirmares.")
        aviso.setWordWrap(True)
        aviso.setStyleSheet("color: #5B6478; font-size: 12px;")
        layout.addWidget(aviso)

        self.documento = QPdfDocument(self)
        self.documento.load(caminho_pdf)

        self.visualizador = QPdfView(self)
        self.visualizador.setDocument(self.documento)
        self.visualizador.setPageMode(QPdfView.PageMode.SinglePage)
        self.visualizador.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        layout.addWidget(self.visualizador, stretch=1)

        botoes = QHBoxLayout()
        cancelar_btn = QPushButton("Cancelar")
        cancelar_btn.setObjectName("botaoSecundario")
        cancelar_btn.clicked.connect(self.reject)
        confirmar_btn = QPushButton("Confirmar e emitir")
        confirmar_btn.setObjectName("botaoPrimario")
        confirmar_btn.clicked.connect(self._confirmar)
        botoes.addWidget(cancelar_btn)
        botoes.addWidget(confirmar_btn)
        layout.addLayout(botoes)

        self.setLayout(layout)

    def _confirmar(self):
        self.confirmado = True
        self.accept()
