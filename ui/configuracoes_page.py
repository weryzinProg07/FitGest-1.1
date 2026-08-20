import shutil
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QFileDialog
)
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt

from config.empresa import obter_configuracao, salvar_configuracao
from config.caminhos import pasta_dados

ASSETS_LOGOS = pasta_dados() / "assets" / "logos"

CORES_SUGERIDAS = ["#2F5FEA", "#2ECC71", "#E74C3C", "#9B59B6", "#F39C12", "#14213D"]


class ConfiguracoesPage(QWidget):
    """
    Só o admin vê esta aba. Aqui edita-se o nome, NIF, contacto,
    localização, logo e a cor de destaque da interface — tudo o que já
    foi definido no wizard inicial pode ser alterado aqui depois.
    """

    def __init__(self, on_tema_alterado=None):
        super().__init__()
        self.on_tema_alterado = on_tema_alterado
        self.logo_novo = None
        self._build_ui()

    def _build_ui(self):
        config = obter_configuracao()

        layout = QVBoxLayout()
        layout.setSpacing(14)

        titulo = QLabel("Configurações")
        titulo.setObjectName("tituloPagina")
        layout.addWidget(titulo)

        subtitulo = QLabel("Dados do ginásio, usados nas faturas e no cabeçalho do sistema.")
        subtitulo.setStyleSheet("color: #5B6478;")
        layout.addWidget(subtitulo)

        # Logo atual + botão de trocar
        logo_row = QHBoxLayout()
        self.logo_preview = QLabel()
        self.logo_preview.setFixedSize(120, 60)
        self._atualizar_preview_logo(config.get("logo_path"))
        logo_row.addWidget(self.logo_preview)

        trocar_logo_btn = QPushButton("Trocar logo")
        trocar_logo_btn.setObjectName("botaoSecundario")
        trocar_logo_btn.clicked.connect(self._escolher_logo)
        logo_row.addWidget(trocar_logo_btn)
        logo_row.addStretch()
        layout.addLayout(logo_row)

        self.nome_input = QLineEdit(config.get("nome") or "")
        self.nome_input.setPlaceholderText("Nome do ginásio")
        layout.addWidget(self.nome_input)

        self.nif_input = QLineEdit(config.get("nif") or "")
        self.nif_input.setPlaceholderText("NIF")
        layout.addWidget(self.nif_input)

        self.telefone_input = QLineEdit(config.get("telefone") or "")
        self.telefone_input.setPlaceholderText("Contacto")
        layout.addWidget(self.telefone_input)

        self.localizacao_input = QLineEdit(config.get("localizacao") or "")
        self.localizacao_input.setPlaceholderText("Localização / morada")
        layout.addWidget(self.localizacao_input)

        # Cor de destaque
        cor_label = QLabel("Cor de destaque do sistema")
        cor_label.setStyleSheet("color: #5B6478; margin-top: 8px;")
        layout.addWidget(cor_label)

        self.cor_selecionada = config.get("cor_destaque", "#2F5FEA")
        cores_row = QHBoxLayout()
        self._botoes_cor = []
        for cor_hex in CORES_SUGERIDAS:
            botao = QPushButton()
            botao.setFixedSize(28, 28)
            botao.setCursor(Qt.PointingHandCursor)
            botao.setStyleSheet(
                f"background-color:{cor_hex}; border-radius:14px; "
                f"border: 2px solid {'#14213D' if cor_hex == self.cor_selecionada else 'transparent'};"
            )
            botao.clicked.connect(lambda checked, c=cor_hex: self._selecionar_cor(c))
            cores_row.addWidget(botao)
            self._botoes_cor.append((botao, cor_hex))
        cores_row.addStretch()
        layout.addLayout(cores_row)

        salvar_btn = QPushButton("Guardar alterações")
        salvar_btn.setObjectName("botaoPrimario")
        salvar_btn.clicked.connect(self._guardar)
        layout.addWidget(salvar_btn)

        layout.addStretch()
        self.setLayout(layout)

    def _atualizar_preview_logo(self, logo_path):
        if logo_path and Path(logo_path).exists():
            pixmap = QPixmap(logo_path).scaledToWidth(120, Qt.SmoothTransformation)
            self.logo_preview.setPixmap(pixmap)
        else:
            self.logo_preview.setText("Sem logo")
            self.logo_preview.setStyleSheet("color: #9AA3B5;")

    def _escolher_logo(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Escolher logo", "", "Imagens (*.png *.jpg *.jpeg)"
        )
        if caminho:
            self.logo_novo = caminho
            pixmap = QPixmap(caminho).scaledToWidth(120, Qt.SmoothTransformation)
            self.logo_preview.setPixmap(pixmap)

    def _selecionar_cor(self, cor_hex: str):
        self.cor_selecionada = cor_hex
        for botao, c in self._botoes_cor:
            borda = "#14213D" if c == cor_hex else "transparent"
            botao.setStyleSheet(f"background-color:{c}; border-radius:14px; border: 2px solid {borda};")

    def _guardar(self):
        nome = self.nome_input.text().strip()
        if not nome:
            QMessageBox.warning(self, "Atenção", "O nome do ginásio é obrigatório.")
            return

        logo_path_final = None
        if self.logo_novo:
            ASSETS_LOGOS.mkdir(parents=True, exist_ok=True)
            destino = ASSETS_LOGOS / f"logo_empresa{Path(self.logo_novo).suffix}"
            shutil.copy(self.logo_novo, destino)
            logo_path_final = str(destino)

        config_atual = obter_configuracao()
        salvar_configuracao(
            nome=nome,
            nif=self.nif_input.text().strip(),
            telefone=self.telefone_input.text().strip(),
            localizacao=self.localizacao_input.text().strip(),
            logo_path=logo_path_final,
            cor_destaque=self.cor_selecionada,
            tema=config_atual.get("tema", "claro"),
        )

        QMessageBox.information(self, "Guardado", "As alterações foram guardadas.")
        if self.on_tema_alterado:
            self.on_tema_alterado()  # pede à janela principal para reaplicar cor/logo
