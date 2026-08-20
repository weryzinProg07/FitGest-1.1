"""
Emissão de faturas em PDF — formato de RECIBO/TALÃO, pensado para as
pequenas impressoras térmicas de loja (POS), não para impressoras normais
de A4. Essas impressoras usam papel em ROLO contínuo de largura fixa
(o mais comum é 80mm; algumas lojas pequenas usam 58mm), então:

- A LARGURA da página é sempre a mesma (LARGURA_PAPEL_MM, abaixo).
- A ALTURA não é fixa — cada fatura só ocupa a altura que precisar
  (poucas linhas = talão curto, sem desperdiçar papel), tal como um
  recibo de loja de verdade. Por isso construímos o conteúdo primeiro
  (cada linha com a sua altura), somamos tudo, e só então criamos o
  PDF com o tamanho exato da página.

Para mudar de 80mm para 58mm (impressoras mais pequenas/antigas), basta
alterar LARGURA_PAPEL_MM abaixo — o resto do desenho adapta-se sozinho.

Duas funções principais (interface igual à de antes):
- pre_visualizar_fatura(pagamento_id): gera um PDF de rascunho, SEM
  atribuir número definitivo nem gravar na BD.
- emitir_fatura(pagamento_id): gera o PDF definitivo, numerado, e
  regista na tabela 'faturas'.
"""

from pathlib import Path
from datetime import date, datetime

from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfgen import canvas

from database.db import get_connection
from database.pagamentos import obter_pagamento
from config.empresa import obter_configuracao
from config.moeda import format_kz
from config.caminhos import pasta_dados
from ui.branding import FITGEST_LOGO_PATH

PASTA_FATURAS = pasta_dados() / "reports" / "faturas"

# ---------- Tamanho do papel ----------
# 80mm é o mais comum nas impressoras térmicas de balcão/loja. Se a tua
# impressora for das pequenas (58mm), muda só esta linha.
LARGURA_PAPEL_MM = 80
LARGURA_PAGINA = LARGURA_PAPEL_MM * mm
MARGEM = 3 * mm
LARGURA_UTIL = LARGURA_PAGINA - 2 * MARGEM

AZUL = colors.HexColor("#2F5FEA")
CINZA_ESCURO = colors.HexColor("#14213D")
CINZA_CLARO = colors.HexColor("#5B6478")
LARANJA = colors.HexColor("#F39C12")


def _proximo_numero() -> str:
    ano = date.today().year
    conn = get_connection()
    total = conn.execute(
        "SELECT COUNT(*) as c FROM faturas WHERE numero LIKE ?", (f"FT-{ano}-%",)
    ).fetchone()["c"]
    conn.close()
    return f"FT-{ano}-{total + 1:04d}"


def pre_visualizar_fatura(pagamento_id: int) -> str:
    """Gera um PDF de pré-visualização (não numerado, não gravado na BD)."""
    pagamento = obter_pagamento(pagamento_id)
    if pagamento is None:
        raise ValueError("Pagamento não encontrado.")

    empresa = obter_configuracao()
    PASTA_FATURAS.mkdir(parents=True, exist_ok=True)
    caminho_pdf = PASTA_FATURAS / "_preview.pdf"
    _gerar_recibo(caminho_pdf, "PRÉ-VISUALIZAÇÃO", empresa, pagamento, is_preview=True)
    return str(caminho_pdf)


def emitir_fatura(pagamento_id: int) -> str:
    """Gera o PDF definitivo, com número sequencial, e regista na BD."""
    pagamento = obter_pagamento(pagamento_id)
    if pagamento is None:
        raise ValueError("Pagamento não encontrado.")

    empresa = obter_configuracao()
    numero = _proximo_numero()

    PASTA_FATURAS.mkdir(parents=True, exist_ok=True)
    caminho_pdf = PASTA_FATURAS / f"{numero}.pdf"
    _gerar_recibo(caminho_pdf, numero, empresa, pagamento, is_preview=False)

    conn = get_connection()
    conn.execute(
        "INSERT INTO faturas (numero, pagamento_id, caminho_pdf) VALUES (?, ?, ?)",
        (numero, pagamento_id, str(caminho_pdf)),
    )
    conn.commit()
    conn.close()

    return str(caminho_pdf)


# ---------------------------------------------------------------------
# Construção do talão: primeiro monta-se a lista de "linhas" (cada uma
# com a sua altura e uma função que sabe desenhar-se a si própria), só
# depois se cria o PDF já com a altura total certa — é isto que faz o
# talão ficar do tamanho exato do conteúdo, como um recibo verdadeiro.
# ---------------------------------------------------------------------

class _Recibo:
    def __init__(self):
        self._linhas = []  # lista de (altura_pt, desenhar_fn ou None)

    def espaco(self, altura_mm: float):
        self._linhas.append((altura_mm * mm, None))

    def linha(self, altura_mm: float, desenhar_fn):
        self._linhas.append((altura_mm * mm, desenhar_fn))

    def divisor(self, tracejado=True):
        def desenhar(c, y):
            c.setStrokeColor(colors.HexColor("#C7CCDA"))
            c.setLineWidth(0.6)
            if tracejado:
                c.setDash(1.5, 1.5)
            c.line(MARGEM, y, LARGURA_PAGINA - MARGEM, y)
            c.setDash()
        self._linhas.append((3 * mm, desenhar))

    def texto_centrado(self, texto: str, tamanho: float, cor, negrito=False, altura_mm=4.2):
        fonte = "Helvetica-Bold" if negrito else "Helvetica"
        def desenhar(c, y):
            c.setFont(fonte, tamanho)
            c.setFillColor(cor)
            c.drawCentredString(LARGURA_PAGINA / 2, y, texto)
        self.linha(altura_mm, desenhar)

    def linha_dupla(self, esquerda: str, direita: str, tamanho: float, cor, negrito=False, altura_mm=4.5):
        fonte = "Helvetica-Bold" if negrito else "Helvetica"
        def desenhar(c, y):
            c.setFont(fonte, tamanho)
            c.setFillColor(cor)
            c.drawString(MARGEM, y, esquerda)
            c.drawRightString(LARGURA_PAGINA - MARGEM, y, direita)
        self.linha(altura_mm, desenhar)

    def imagem_centrada(self, caminho: str, altura_mm: float, largura_max_mm: float):
        def desenhar(c, y):
            try:
                c.drawImage(
                    caminho, (LARGURA_PAGINA - largura_max_mm * mm) / 2, y - altura_mm * mm + 1.5 * mm,
                    width=largura_max_mm * mm, height=altura_mm * mm,
                    preserveAspectRatio=True, mask="auto", anchor="n",
                )
            except Exception:
                pass
        self.linha(altura_mm, desenhar)

    def altura_total_pt(self) -> float:
        return sum(altura for altura, _ in self._linhas)

    def renderizar(self, caminho_pdf: Path, margem_topo_mm=4, margem_baixo_mm=4):
        altura_total = self.altura_total_pt() + (margem_topo_mm + margem_baixo_mm) * mm
        c = canvas.Canvas(str(caminho_pdf), pagesize=(LARGURA_PAGINA, altura_total))
        y = altura_total - margem_topo_mm * mm
        for altura, desenhar_fn in self._linhas:
            y -= altura
            if desenhar_fn:
                desenhar_fn(c, y + altura * 0.28)  # pequeno ajuste para centrar o texto na "linha"
        c.showPage()
        c.save()


def _gerar_recibo(caminho_pdf: Path, numero: str, empresa: dict, pagamento: dict, is_preview: bool):
    r = _Recibo()

    # ---------- Cabeçalho: logo + dados da empresa (tudo centrado, como num talão) ----------
    logo_path = empresa.get("logo_path")
    if logo_path and Path(logo_path).exists():
        r.espaco(1.5)
        r.imagem_centrada(logo_path, altura_mm=12, largura_max_mm=28)
        r.espaco(1)

    r.texto_centrado(empresa.get("nome") or "FitGest", tamanho=10.5, cor=CINZA_ESCURO, negrito=True, altura_mm=4.8)
    if empresa.get("nif"):
        r.texto_centrado(f"NIF: {empresa['nif']}", tamanho=7, cor=CINZA_CLARO)
    if empresa.get("localizacao"):
        r.texto_centrado(empresa["localizacao"], tamanho=7, cor=CINZA_CLARO)
    if empresa.get("telefone"):
        r.texto_centrado(empresa["telefone"], tamanho=7, cor=CINZA_CLARO)

    r.espaco(1.5)
    r.divisor()
    r.espaco(1.5)

    # ---------- Título / rascunho ----------
    if is_preview:
        r.texto_centrado("RASCUNHO — AINDA NÃO EMITIDA", tamanho=7, cor=LARANJA, negrito=True)
        r.espaco(1)

    r.texto_centrado("FATURA", tamanho=13, cor=AZUL, negrito=True, altura_mm=5.5)
    r.texto_centrado(f"Nº {numero}", tamanho=8, cor=CINZA_CLARO)
    r.texto_centrado(datetime.now().strftime("%d/%m/%Y %H:%M"), tamanho=7, cor=CINZA_CLARO)

    r.espaco(1.5)
    r.divisor()
    r.espaco(1.5)

    # ---------- Cliente ----------
    r.linha_dupla("Cliente:", pagamento.get("aluno_nome", ""), tamanho=8, cor=CINZA_ESCURO, negrito=True)
    if pagamento.get("aluno_telefone"):
        r.linha_dupla("Tel:", pagamento["aluno_telefone"], tamanho=7.5, cor=CINZA_CLARO)

    r.espaco(1.5)
    r.divisor()
    r.espaco(1.5)

    # ---------- Descrição / valor ----------
    descricao = pagamento.get("plano") or "Mensalidade"
    r.linha_dupla(descricao, format_kz(pagamento["valor"]), tamanho=8.5, cor=CINZA_ESCURO)

    r.espaco(1.5)
    r.divisor(tracejado=False)
    r.espaco(1.5)

    r.linha_dupla("TOTAL", format_kz(pagamento["valor"]), tamanho=10.5, cor=AZUL, negrito=True, altura_mm=5.5)

    r.espaco(1.5)
    r.divisor()
    r.espaco(2)

    # ---------- Estado / forma de pagamento ----------
    status_txt = "Pago" if pagamento["status"] == "pago" else "Pendente"
    r.linha_dupla("Estado:", status_txt, tamanho=7.5, cor=CINZA_CLARO)
    r.linha_dupla("Forma:", pagamento.get("forma_pagamento") or "-", tamanho=7.5, cor=CINZA_CLARO)

    r.espaco(2.5)
    r.divisor()
    r.espaco(2)

    # ---------- Rodapé: crédito discreto ao FitGest ----------
    if FITGEST_LOGO_PATH.exists():
        r.imagem_centrada(str(FITGEST_LOGO_PATH), altura_mm=6, largura_max_mm=16)
        r.espaco(0.5)
    r.texto_centrado("Documento gerado com FitGest", tamanho=6, cor=colors.HexColor("#9AA3B5"))
    r.espaco(3)

    r.renderizar(caminho_pdf)
