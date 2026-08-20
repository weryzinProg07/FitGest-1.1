"""
Tema visual do FitGest — construído a partir da identidade do logo:
azul principal, verde de destaque e texto azul-marinho quase preto.

O stylesheet é aplicado a nível de QApplication (não por janela), para que
TODAS as janelas — incluindo diálogos como "Novo aluno" — herdem o mesmo
tema automaticamente. Isto evita o problema de diálogos "sem estilo".
"""

VERDE_DESTAQUE = "#2ECC71"
AZUL_MARINHO = "#14213D"

PALETAS = {
    "claro": {
        "bg": "#FFFFFF",
        "bg_secundario": "#F4F6FB",
        "sidebar_bg": "#FFFFFF",
        "texto": AZUL_MARINHO,
        "texto_secundario": "#5B6478",
        "borda": "#E4E8F0",
        "card_bg": "#FFFFFF",
        "hover": "#EEF2FF",
        "selecao_texto": "#FFFFFF",
    },
    "escuro": {
        # Preto de verdade (não azulado), com um toque de verde/azul só em
        # bordas e detalhes, para não fugir da paleta do logo.
        "bg": "#0A0A0B",
        "bg_secundario": "#161617",
        "sidebar_bg": "#0F0F10",
        "texto": "#F2F3F5",
        "texto_secundario": "#9A9CA3",
        "borda": "#2A2A2D",
        "card_bg": "#151516",
        "hover": "#1D1D1F",
        "selecao_texto": "#FFFFFF",
    },
}


def gerar_stylesheet(cor_destaque: str = "#2F5FEA", tema: str = "claro") -> str:
    p = PALETAS.get(tema, PALETAS["claro"])

    return f"""
    QWidget {{
        background-color: {p['bg']};
        color: {p['texto']};
        font-family: "Segoe UI", "Inter", sans-serif;
        font-size: 13px;
    }}

    QMainWindow, QDialog {{
        background-color: {p['bg']};
    }}

    #sidebar {{
        background-color: {p['sidebar_bg']};
        border-right: 1px solid {p['borda']};
    }}

    #sidebar QPushButton {{
        text-align: left;
        padding: 10px 16px;
        border-radius: 8px;
        border: none;
        background-color: transparent;
        color: {p['texto_secundario']};
        font-weight: 500;
    }}

    #sidebar QPushButton:hover {{
        background-color: {p['hover']};
        color: {p['texto']};
    }}

    #sidebar QPushButton:checked {{
        background-color: {cor_destaque};
        color: white;
        font-weight: 600;
    }}

    QLabel#tituloLogo {{
        color: {p['texto']};
        font-size: 18px;
        font-weight: 700;
    }}

    QLabel#nomeEmpresa {{
        color: {p['texto']};
        font-size: 14px;
        font-weight: 700;
    }}

    QLabel#tituloPagina {{
        font-size: 20px;
        font-weight: 700;
        color: {p['texto']};
    }}

    #card {{
        background-color: {p['card_bg']};
        border: 1px solid {p['borda']};
        border-radius: 12px;
    }}

    QLabel#cardValor {{
        font-size: 24px;
        font-weight: 700;
        color: {p['texto']};
    }}

    QLabel#cardLabel {{
        color: {p['texto_secundario']};
        font-size: 12px;
        font-weight: 500;
    }}

    QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox {{
        background-color: {p['bg_secundario']};
        border: 1px solid {p['borda']};
        border-radius: 8px;
        padding: 8px 10px;
        color: {p['texto']};
    }}

    QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{
        border: 1px solid {cor_destaque};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p['card_bg']};
        color: {p['texto']};
        border: 1px solid {p['borda']};
        selection-background-color: {cor_destaque};
        selection-color: white;
        outline: none;
    }}

    QCalendarWidget QWidget {{
        background-color: {p['card_bg']};
        color: {p['texto']};
    }}

    QCalendarWidget QToolButton {{
        color: {p['texto']};
        background-color: transparent;
    }}

    QCalendarWidget QAbstractItemView:enabled {{
        color: {p['texto']};
        background-color: {p['card_bg']};
        selection-background-color: {cor_destaque};
        selection-color: white;
    }}

    QPushButton#botaoPrimario {{
        background-color: {cor_destaque};
        color: white;
        border: none;
        border-radius: 8px;
        padding: 10px 18px;
        font-weight: 600;
    }}

    QPushButton#botaoPrimario:hover {{
        background-color: {cor_destaque};
    }}

    QPushButton#botaoSecundario {{
        background-color: transparent;
        color: {p['texto_secundario']};
        border: 1px solid {p['borda']};
        border-radius: 8px;
        padding: 10px 18px;
    }}

    QPushButton#botaoSecundario:hover {{
        background-color: {p['hover']};
        color: {p['texto']};
    }}

    QCheckBox {{
        color: {p['texto']};
        spacing: 8px;
    }}

    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1px solid {p['borda']};
        background-color: {p['bg_secundario']};
    }}

    QCheckBox::indicator:checked {{
        background-color: {VERDE_DESTAQUE};
        border: 1px solid {VERDE_DESTAQUE};
    }}

    /* Tabelas: seleção de linha bem visível, com boa legibilidade */
    QTableWidget {{
        background-color: {p['card_bg']};
        border: 1px solid {p['borda']};
        border-radius: 8px;
        gridline-color: {p['borda']};
    }}

    QTableWidget::item {{
        padding: 6px;
        border: none;
    }}

    QTableWidget::item:selected,
    QTableWidget::item:selected:active,
    QTableWidget::item:selected:!active {{
        background-color: {cor_destaque};
        color: {p['selecao_texto']};
    }}

    QHeaderView::section {{
        background-color: {p['bg_secundario']};
        color: {p['texto_secundario']};
        padding: 8px;
        border: none;
        font-weight: 600;
    }}

    QMessageBox {{
        background-color: {p['card_bg']};
    }}

    QMessageBox QLabel {{
        color: {p['texto']};
    }}

    QToolTip {{
        background-color: {p['card_bg']};
        color: {p['texto']};
        border: 1px solid {p['borda']};
        padding: 4px;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
    }}

    QScrollBar::handle:vertical {{
        background: {p['borda']};
        border-radius: 5px;
        min-height: 20px;
    }}
    """


def cores_grafico(tema: str = "claro") -> dict:
    """Cores usadas nos gráficos do dashboard, coerentes com o tema atual."""
    p = PALETAS.get(tema, PALETAS["claro"])
    return {
        "linha_principal": "#2F5FEA",
        "linha_secundaria": VERDE_DESTAQUE,
        "grade": p["borda"],
        "texto": p["texto_secundario"],
        "fundo": p["card_bg"],
    }


def aplicar_tema_app(app, cor_destaque: str = "#2F5FEA", tema: str = "claro"):
    """
    Aplica o stylesheet a nível da aplicação inteira (QApplication), não de
    uma janela isolada. Assim, TODAS as janelas — incluindo diálogos como
    'Novo aluno' que abrem por cima — herdam sempre o tema certo.
    """
    app.setStyleSheet(gerar_stylesheet(cor_destaque, tema))
