from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QStackedWidget, QButtonGroup, QFrame, QApplication
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from config.permissoes import pode
from config.empresa import obter_configuracao, atualizar_tema
from ui.theme import aplicar_tema_app
from ui.branding import FITGEST_LOGO_PATH, FITGEST_ICON_PATH, logo_em_cartao
from ui.dashboard_page import DashboardPage

from ui.alunos_page import AlunosPage
from ui.pagamentos_page import PagamentosPage
from ui.planos_page import PlanosPage
from ui.equipa_page import EquipaPage
from ui.configuracoes_page import ConfiguracoesPage
from ui.relatorios_page import RelatoriosPage

# (permissão, rótulo do menu)
ITENS_MENU = [
    ("dashboard", "Dashboard"),
    
    ("alunos", "Alunos"),
    ("pagamentos", "Pagamentos"),
    ("planos", "Planos"),
    ("equipa", "Equipa"),
    ("relatorios", "Relatórios"),
    ("configuracoes_empresa", "Configurações"),
]


def _pagina_placeholder(texto: str) -> QWidget:
    w = QWidget()
    layout = QVBoxLayout()
    titulo = QLabel(texto)
    titulo.setObjectName("tituloPagina")
    layout.addWidget(titulo)
    aviso = QLabel("Esta secção está em construção.")
    aviso.setStyleSheet("color: #9AA3B5;")
    layout.addWidget(aviso)
    layout.addStretch()
    w.setLayout(layout)
    return w


class MainWindow(QMainWindow):
    def __init__(self, usuario: dict):
        super().__init__()
        self.usuario = usuario
        config = obter_configuracao()
        self.tema_atual = config.get("tema", "claro")
        self.cor_destaque = config.get("cor_destaque", "#2F5FEA")
        self.logo_empresa = config.get("logo_path")

        nome_ginasio = config.get("nome") or "FitGest"
        self.setWindowTitle(f"{nome_ginasio} - {usuario['nome']} ({usuario['role']})")
        if FITGEST_ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(FITGEST_ICON_PATH)))
        self.resize(1080, 680)
        self._aplicar_tema()
        self._build_ui()

    def _aplicar_tema(self):
        aplicar_tema_app(QApplication.instance(), self.cor_destaque, self.tema_atual)

    def _build_ui(self):
        config = obter_configuracao()
        nome_ginasio = config.get("nome") or ""
        self.logo_empresa = config.get("logo_path")

        central = QWidget()
        layout_geral = QHBoxLayout()
        layout_geral.setContentsMargins(0, 0, 0, 0)
        layout_geral.setSpacing(0)

        # ---------- Sidebar ----------
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        sidebar_layout = QVBoxLayout()
        sidebar_layout.setContentsMargins(16, 20, 16, 16)
        sidebar_layout.setSpacing(6)

        # Logo/nome DA EMPRESA (editável pelo admin em Configurações) —
        # é o que a equipa vê no dia a dia, porque é o negócio deles.
        if self.logo_empresa:
            sidebar_layout.addWidget(
                logo_em_cartao(self.logo_empresa, largura=140), alignment=Qt.AlignLeft
            )
            if nome_ginasio:
                nome_label = QLabel(nome_ginasio)
                nome_label.setObjectName("nomeEmpresa")
                nome_label.setWordWrap(True)
                sidebar_layout.addWidget(nome_label)
        elif nome_ginasio:
            nome_label = QLabel(nome_ginasio)
            nome_label.setObjectName("nomeEmpresa")
            nome_label.setWordWrap(True)
            sidebar_layout.addWidget(nome_label)
        else:
            titulo = QLabel("FitGest")
            titulo.setObjectName("tituloLogo")
            sidebar_layout.addWidget(titulo)

        sidebar_layout.addSpacing(16)

        self.stack = QStackedWidget()
        self.grupo_botoes = QButtonGroup(self)
        self.grupo_botoes.setExclusive(True)

        for permissao, rotulo in ITENS_MENU:
            if not pode(self.usuario["role"], permissao):
                continue  # é aqui que a interface "dá autoridade" conforme o papel

            botao = QPushButton(rotulo)
            botao.setCheckable(True)
            botao.setCursor(Qt.PointingHandCursor)
            self.grupo_botoes.addButton(botao)
            sidebar_layout.addWidget(botao)

            pagina = self._criar_pagina(permissao, rotulo)
            indice = self.stack.addWidget(pagina)
            botao.clicked.connect(lambda checked, i=indice: self.stack.setCurrentIndex(i))

        sidebar_layout.addStretch()

        # Toggle modo escuro / claro
        self.tema_btn = QPushButton(
            "Modo escuro" if self.tema_atual == "claro" else "Modo claro"
        )
        self.tema_btn.setObjectName("botaoSecundario")
        self.tema_btn.clicked.connect(self._alternar_tema)
        sidebar_layout.addWidget(self.tema_btn)

        sair_btn = QPushButton("Sair")
        sair_btn.setObjectName("botaoSecundario")
        sair_btn.clicked.connect(self.close)
        sidebar_layout.addWidget(sair_btn)

        # Logo do FITGEST (o produto) — fixo, sempre visível, nunca editável
        # pela interface. Só muda se alguém alterar assets/branding/fitgest_logo.png
        # diretamente no código.
        sidebar_layout.addSpacing(10)
        rodape_row = QHBoxLayout()
        rodape_row.addWidget(QLabel("Powered by"))
        rodape_row.addWidget(logo_em_cartao(FITGEST_LOGO_PATH, largura=70, padding=4))
        rodape_row.addStretch()
        sidebar_layout.addLayout(rodape_row)

        sidebar.setLayout(sidebar_layout)

        # Sempre que o utilizador troca de aba, atualiza os dados dessa
        # aba na hora — resolve o problema de precisar sair/entrar do
        # sistema para ver saldo, pagamentos ou prazos atualizados.
        self.stack.currentChanged.connect(self._ao_trocar_de_aba)

        # Marca o primeiro botão disponível como ativo
        if self.grupo_botoes.buttons():
            self.grupo_botoes.buttons()[0].setChecked(True)

        layout_geral.addWidget(sidebar)
        layout_geral.addWidget(self.stack, stretch=1)

        central.setLayout(layout_geral)
        self.setCentralWidget(central)

    def _criar_pagina(self, permissao: str, rotulo: str) -> QWidget:
        if permissao == "dashboard":
            return DashboardPage(tema=self.tema_atual, usuario_logado=self.usuario)
    
        if permissao == "alunos":
            return AlunosPage(usuario_logado=self.usuario)
        if permissao == "pagamentos":
            return PagamentosPage(usuario=self.usuario)
        if permissao == "planos":
            return PlanosPage(usuario_logado=self.usuario)
        if permissao == "equipa":
            return EquipaPage(usuario_logado=self.usuario)
        if permissao == "configuracoes_empresa":
            return ConfiguracoesPage(on_tema_alterado=self._recarregar_apos_configuracao)
        if permissao == "relatorios":
            return RelatoriosPage()
        return _pagina_placeholder(rotulo)

    def _ao_trocar_de_aba(self, indice: int):
        widget = self.stack.widget(indice)
        if widget is not None and hasattr(widget, "atualizar_dados"):
            widget.atualizar_dados()

    def _recarregar_apos_configuracao(self):
        """Chamado quando o admin muda nome/logo/cor em Configurações — reconstrói a janela."""
        config = obter_configuracao()
        self.cor_destaque = config.get("cor_destaque", "#2F5FEA")
        nome_ginasio = config.get("nome") or "FitGest"
        self.setWindowTitle(f"{nome_ginasio} - {self.usuario['nome']} ({self.usuario['role']})")
        indice_atual = self.stack.currentIndex()
        self._aplicar_tema()
        self._build_ui()
        self.stack.setCurrentIndex(indice_atual)

    def _alternar_tema(self):
        self.tema_atual = "escuro" if self.tema_atual == "claro" else "claro"
        atualizar_tema(self.tema_atual)
        self._aplicar_tema()
        self.tema_btn.setText("Modo escuro" if self.tema_atual == "claro" else "Modo claro")
        # Recria as páginas para os gráficos herdarem as cores do novo tema
        indice_atual = self.stack.currentIndex()
        self._build_ui()
        self.stack.setCurrentIndex(indice_atual)
