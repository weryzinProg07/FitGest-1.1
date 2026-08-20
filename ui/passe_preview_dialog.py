import shutil

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFileDialog, QMessageBox
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView


class DialogoPreviewPasse(QDialog):
    """
    Mostra o passe do aluno (sempre gerado na hora, com os dados mais
    recentes) e permite baixar uma cópia em PDF com nome pronto:
    'Passe - {ginásio} - {aluno}.pdf'.
    """

    def __init__(self, caminho_pdf: str, nome_sugerido: str, parent=None):
        super().__init__(parent)
        self.caminho_pdf = caminho_pdf
        self.nome_sugerido = nome_sugerido
        self.setWindowTitle("Passe do aluno")
        self.resize(560, 380)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()

        aviso = QLabel(
            "Este passe reflete a situação do aluno neste momento. Se algo mudar "
            "depois (pagamento, plano), volta a abrir esta janela para gerar um novo."
        )
        aviso.setWordWrap(True)
        aviso.setStyleSheet("color: #5B6478; font-size: 12px;")
        layout.addWidget(aviso)

        self.documento = QPdfDocument(self)
        self.documento.load(self.caminho_pdf)

        self.visualizador = QPdfView(self)
        self.visualizador.setDocument(self.documento)
        self.visualizador.setPageMode(QPdfView.PageMode.SinglePage)
        self.visualizador.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        layout.addWidget(self.visualizador, stretch=1)

        botoes = QHBoxLayout()
        fechar_btn = QPushButton("Fechar")
        fechar_btn.setObjectName("botaoSecundario")
        fechar_btn.clicked.connect(self.reject)
        baixar_btn = QPushButton("Baixar PDF")
        baixar_btn.setObjectName("botaoPrimario")
        baixar_btn.clicked.connect(self._baixar)
        botoes.addWidget(fechar_btn)
        botoes.addWidget(baixar_btn)
        layout.addLayout(botoes)

        self.setLayout(layout)

    def _baixar(self):
        destino, _ = QFileDialog.getSaveFileName(
            self, "Guardar passe", self.nome_sugerido, "PDF (*.pdf)"
        )
        if not destino:
            return
        try:
            shutil.copy(self.caminho_pdf, destino)
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível guardar o ficheiro: {e}")
            return
        QMessageBox.information(self, "Guardado", f"Passe guardado em:\n{destino}")
