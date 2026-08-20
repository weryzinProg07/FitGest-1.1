"""
Passe de acesso do aluno — cartão em PDF, na horizontal, com QR code.

IMPORTANTE sobre o QR (limitação inerente a um sistema 100% offline):
o QR guarda um TEXTO com a situação do aluno no momento em que o passe foi
gerado (nome, plano, dias restantes/atraso). Não existe nenhum servidor
para "consultar ao vivo" — por isso, se os dados do aluno mudarem depois
(pagamento novo, plano alterado), o passe antigo fica desatualizado até
gerares um novo (é só voltar a clicar em "Ver Passe", demora segundos).
"""

import io
import unicodedata
from pathlib import Path
from datetime import datetime

import qrcode
from reportlab.lib.pagesizes import landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from database.alunos import obter_aluno, calcular_situacao_acesso
from config.empresa import obter_configuracao
from config.caminhos import pasta_dados
from ui.branding import FITGEST_LOGO_PATH

PASTA_PASSES = pasta_dados() / "reports" / "passes"
TAMANHO_PAGINA = landscape((70 * mm, 190 * mm))  # resultado: 190mm x 70mm

CORES_ESTADO = {
    "ativo": ("#2ECC71", "ATIVO"),
    "a_expirar": ("#F39C12", "A EXPIRAR"),
    "expirado": ("#E74C3C", "PAGAMENTO ATRASADO"),
    "sem_info": ("#9AA3B5", "SEM PAGAMENTO REGISTADO"),
}


def _nome_ficheiro_seguro(texto: str) -> str:
    invalido = '<>:"/\\|?*'
    limpo = "".join(c for c in texto if c not in invalido).strip()
    return limpo or "sem_nome"


def _sem_acentos(texto: str) -> str:
    """
    Remove acentos para o conteúdo do QR — muitos leitores de QR simples
    (câmara genérica do telemóvel) assumem codificação antiga (Latin-1) em
    vez de UTF-8 e mostram os acentos trocados. Sem acentos, funciona
    sempre certo em qualquer leitor.
    """
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def _conteudo_qr(aluno: dict, empresa: dict, situacao: dict, rotulo_estado: str) -> str:
    """
    A primeira linha (FITGEST-ID:) é o que o Check-in do FitGest usa para
    buscar os dados AO VIVO no banco local — nunca desatualiza, porque não
    é o texto abaixo que é lido, é só o ID. As linhas seguintes são um
    resumo legível para quem escanear com um leitor de QR qualquer (fora
    do FitGest), que aí sim reflete só o momento em que foi gerado.
    """
    if situacao["estado"] == "expirado":
        dias_texto = f"Pagamento atrasado ha {abs(situacao['dias_restantes'])} dia(s)"
    elif situacao["dias_restantes"] is not None:
        dias_texto = f"Dias restantes: {situacao['dias_restantes']}"
    else:
        dias_texto = "Sem pagamento registado"

    texto = (
        f"FITGEST-ID:{aluno['id']}\n"
        "FitGest - Passe de Acesso\n"
        f"Ginasio: {empresa.get('nome') or '-'}\n"
        f"Aluno: {aluno['nome']}\n"
        f"Plano: {aluno.get('plano') or '-'}\n"
        f"Estado: {rotulo_estado}\n"
        f"{dias_texto}\n"
        f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    )
    return _sem_acentos(texto)


def gerar_passe(aluno_id: int) -> str:
    """
    Gera (sempre de novo, com os dados mais recentes) o PDF do passe deste
    aluno e devolve o caminho do ficheiro de trabalho — usar copiar_passe_para
    para guardar uma cópia definitiva com o nome bonito.
    """
    aluno = obter_aluno(aluno_id)
    if aluno is None:
        raise ValueError("Aluno não encontrado.")

    empresa = obter_configuracao()
    situacao = calcular_situacao_acesso(aluno.get("data_fim"))
    cor_hex, rotulo_estado = CORES_ESTADO[situacao["estado"]]

    PASTA_PASSES.mkdir(parents=True, exist_ok=True)
    caminho_pdf = PASTA_PASSES / "_passe_atual.pdf"

    # --- Gera o QR em memória ---
    texto_qr = _conteudo_qr(aluno, empresa, situacao, rotulo_estado)
    qr_img = qrcode.make(texto_qr, border=1)
    buffer_qr = io.BytesIO()
    qr_img.save(buffer_qr, format="PNG")
    buffer_qr.seek(0)
    qr_reader = ImageReader(buffer_qr)

    _desenhar_passe(caminho_pdf, aluno, empresa, situacao, cor_hex, rotulo_estado, qr_reader)

    return str(caminho_pdf)


def nome_sugerido_ficheiro(aluno_id: int) -> str:
    aluno = obter_aluno(aluno_id)
    empresa = obter_configuracao()
    ginasio = _nome_ficheiro_seguro(empresa.get("nome") or "FitGest")
    nome_aluno = _nome_ficheiro_seguro(aluno["nome"])
    return f"Passe - {ginasio} - {nome_aluno}.pdf"


def _desenhar_passe(caminho_pdf, aluno, empresa, situacao, cor_hex, rotulo_estado, qr_reader):
    c = canvas.Canvas(str(caminho_pdf), pagesize=TAMANHO_PAGINA)
    largura, altura = TAMANHO_PAGINA
    azul = colors.HexColor("#2F5FEA")
    cinza_escuro = colors.HexColor("#14213D")
    cinza_claro = colors.HexColor("#5B6478")
    cor_estado = colors.HexColor(cor_hex)
    margem = 8 * mm

    # ---------- Faixa lateral de cor (identidade visual) ----------
    c.setFillColor(azul)
    c.rect(0, 0, 6 * mm, altura, fill=True, stroke=False)

    x = margem + 6 * mm
    y_topo = altura - margem

    # ---------- Cabeçalho: logo da empresa + nome do ginásio ----------
    logo_empresa = empresa.get("logo_path")
    if logo_empresa and Path(logo_empresa).exists():
        try:
            c.drawImage(
                logo_empresa, x, y_topo - 12 * mm, width=24 * mm, height=12 * mm,
                preserveAspectRatio=True, mask="auto", anchor="nw",
            )
        except Exception:
            pass

    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(cinza_escuro)
    c.drawString(x + 28 * mm, y_topo - 5 * mm, empresa.get("nome") or "FitGest")
    c.setFont("Helvetica", 7)
    c.setFillColor(cinza_claro)
    c.drawString(x + 28 * mm, y_topo - 9.5 * mm, "Passe de Acesso")

    # ---------- Foto do aluno ----------
    foto_y = y_topo - 42 * mm
    foto_tamanho = 26 * mm
    foto_path = aluno.get("foto_path")
    if foto_path and Path(foto_path).exists():
        try:
            c.drawImage(
                foto_path, x, foto_y, width=foto_tamanho, height=foto_tamanho,
                preserveAspectRatio=True, mask="auto",
            )
        except Exception:
            foto_path = None
    if not foto_path or not Path(foto_path).exists():
        c.setFillColor(colors.HexColor("#F4F6FB"))
        c.roundRect(x, foto_y, foto_tamanho, foto_tamanho, 3 * mm, fill=True, stroke=False)
        c.setFillColor(colors.HexColor("#9AA3B5"))
        c.setFont("Helvetica", 7)
        c.drawCentredString(x + foto_tamanho / 2, foto_y + foto_tamanho / 2 - 3, "Sem foto")

    # ---------- Nome, plano, estado ----------
    info_x = x + foto_tamanho + 6 * mm
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(cinza_escuro)
    c.drawString(info_x, foto_y + foto_tamanho - 6 * mm, aluno["nome"])

    c.setFont("Helvetica", 9)
    c.setFillColor(cinza_claro)
    c.drawString(info_x, foto_y + foto_tamanho - 13 * mm, f"Plano: {aluno.get('plano') or '-'}")

    # Selo de estado (cor conforme ativo/a expirar/expirado)
    c.setFillColor(cor_estado)
    c.roundRect(info_x, foto_y + 2 * mm, 55 * mm, 7 * mm, 3.5 * mm, fill=True, stroke=False)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(info_x + 27.5 * mm, foto_y + 4.3 * mm, rotulo_estado)

    if situacao["estado"] == "expirado":
        texto_dias = f"Atrasado há {abs(situacao['dias_restantes'])} dia(s)"
    elif situacao["dias_restantes"] is not None:
        texto_dias = f"{situacao['dias_restantes']} dia(s) restante(s)"
    else:
        texto_dias = "Sem pagamento registado"
    c.setFillColor(cinza_claro)
    c.setFont("Helvetica", 8)
    c.drawString(info_x, foto_y - 4 * mm, texto_dias)

    # ---------- QR code (lado direito) ----------
    qr_tamanho = 32 * mm
    qr_x = largura - margem - qr_tamanho
    qr_y = altura / 2 - qr_tamanho / 2 + 4 * mm
    c.drawImage(qr_reader, qr_x, qr_y, width=qr_tamanho, height=qr_tamanho)
    c.setFont("Helvetica", 6)
    c.setFillColor(cinza_claro)
    c.drawCentredString(qr_x + qr_tamanho / 2, qr_y - 4 * mm, "Escaneia para conferir")

    # ---------- Rodapé: marca do FitGest (sempre presente) ----------
    rodape_y = margem
    if FITGEST_LOGO_PATH.exists():
        try:
            c.drawImage(
                str(FITGEST_LOGO_PATH), x, rodape_y - 2 * mm, width=18 * mm, height=7 * mm,
                preserveAspectRatio=True, mask="auto",
            )
        except Exception:
            pass
    c.setFont("Helvetica", 6)
    c.setFillColor(colors.HexColor("#9AA3B5"))
    c.drawRightString(
        largura - margem, rodape_y,
        f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')} · Powered by FitGest",
    )

    c.showPage()
    c.save()
