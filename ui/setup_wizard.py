import shutil
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QFileDialog, QHBoxLayout
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from config.empresa import salvar_configuracao
from config.caminhos import pasta_dados
from ui.branding import FITGEST_ICON_PATH

ASSETS_LOGOS = pasta_dados() / "assets" / "logos"


class SetupWizardWindow(QWidget):
    """
    Cadastro da empresa (ginásio): nome, NIF, contacto, localização, logo.
    Aparece apenas uma vez, logo após a criação da conta admin (ou se
    'setup_concluido' ainda for 0 na BD). Depois disso nunca mais aparece
    automaticamente — só se o admin quiser editar nas Configurações.
    """

    def __init__(self, on_success):
        super().__init__()
        self.on_success = on_success
        self.logo_selecionado = None
        self.setWindowTitle("FitGest - Dados do ginásio")
        if FITGEST_ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(FITGEST_ICON_PATH)))
        self.setFixedSize(420, 520)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 40, 40, 30)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignTop)

        titulo = QLabel("Dados do teu ginásio")
        titulo.setObjectName("tituloPagina")
        layout.addWidget(titulo)

        subtitulo = QLabel(
            "Estas informações aparecem nos recibos, relatórios e no "
            "cabeçalho do sistema. Podes editar depois em Configurações."
        )
        subtitulo.setWordWrap(True)
        subtitulo.setStyleSheet("color: #5B6478;")
        layout.addWidget(subtitulo)

        layout.addSpacing(6)

        self.nome_input = QLineEdit()
        self.nome_input.setPlaceholderText("Nome do ginásio")
        layout.addWidget(self.nome_input)

        self.nif_input = QLineEdit()
        self.nif_input.setPlaceholderText("NIF")
        layout.addWidget(self.nif_input)

        self.telefone_input = QLineEdit()
        self.telefone_input.setPlaceholderText("Contacto (telefone)")
        layout.addWidget(self.telefone_input)

        self.localizacao_input = QLineEdit()
        self.localizacao_input.setPlaceholderText("Localização / morada")
        layout.addWidget(self.localizacao_input)

        logo_row = QHBoxLayout()
        self.logo_label = QLabel("Nenhum logo selecionado")
        self.logo_label.setStyleSheet("color: #9AA3B5; font-size: 12px;")
        logo_btn = QPushButton("Escolher logo")
        logo_btn.setObjectName("botaoSecundario")
        logo_btn.clicked.connect(self._escolher_logo)
        logo_row.addWidget(self.logo_label, stretch=1)
        logo_row.addWidget(logo_btn)
        layout.addLayout(logo_row)

        layout.addSpacing(10)

        concluir_btn = QPushButton("Concluir configuração")
        concluir_btn.setObjectName("botaoPrimario")
        concluir_btn.clicked.connect(self._handle_concluir)
        layout.addWidget(concluir_btn)

        self.setLayout(layout)

    def _escolher_logo(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Escolher logo", "", "Imagens (*.png *.jpg *.jpeg)"
        )
        if caminho:
            self.logo_selecionado = caminho
            self.logo_label.setText(Path(caminho).name)
            self.logo_label.setStyleSheet("color: #14213D; font-size: 12px;")

    def _handle_concluir(self):
        nome = self.nome_input.text().strip()
        nif = self.nif_input.text().strip()
        telefone = self.telefone_input.text().strip()
        localizacao = self.localizacao_input.text().strip()

        if not nome:
            QMessageBox.warning(self, "Atenção", "O nome do ginásio é obrigatório.")
            return

        logo_path_final = None
        if self.logo_selecionado:
            ASSETS_LOGOS.mkdir(parents=True, exist_ok=True)
            destino = ASSETS_LOGOS / f"logo_empresa{Path(self.logo_selecionado).suffix}"
            shutil.copy(self.logo_selecionado, destino)
            logo_path_final = str(destino)

        salvar_configuracao(
            nome=nome, nif=nif, telefone=telefone, localizacao=localizacao,
            logo_path=logo_path_final, cor_destaque="#2F5FEA", tema="claro",
        )

        self.on_success()
