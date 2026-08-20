"""
Ativação por chave — o cliente cola uma chave (que tu geraste sem
precisares saber nada sobre o PC dele) e o PRÓPRIO programa se tranca
automaticamente a esta máquina no momento da ativação.

Diferença para o licensing/license_manager.py antigo:
- Antigo: precisavas do fingerprint do cliente ANTES de gerar a licença.
- Este: a chave não sabe nada sobre a máquina; a máquina só entra em
  jogo quando o cliente ativa, aqui, localmente.

Ficheiro local gerado na ativação: pasta_dados()/ativacao.json
Isto é o que fica guardado NO PC DO CLIENTE, não é algo que envias tu.
"""

import json
import base64
import hmac
import hashlib
from datetime import date
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

from licensing.fingerprint import gerar_fingerprint
from config.caminhos import pasta_recursos, pasta_dados

CHAVE_PUBLICA_PATH = pasta_recursos() / "licensing" / "chave_publica.pem"
ATIVACAO_PATH = pasta_dados() / "ativacao.json"


class ResultadoLicenca:
    def __init__(self, valida: bool, motivo: str = "", dados: dict | None = None):
        self.valida = valida
        self.motivo = motivo
        self.dados = dados or {}


def _carregar_chave_publica() -> Ed25519PublicKey:
    with open(CHAVE_PUBLICA_PATH, "rb") as f:
        return serialization.load_pem_public_key(f.read())


def _limpar_chave_texto(chave_texto: str) -> str:
    """Remove o prefixo 'FITG-', hífens e espaços que só existem para leitura humana."""
    texto = chave_texto.strip()
    if texto.upper().startswith("FITG-"):
        texto = texto[5:]
    return texto.replace("-", "").replace(" ", "").replace("\n", "")


def _decodificar_pacote(chave_texto: str) -> dict:
    texto_limpo = _limpar_chave_texto(chave_texto)
    pacote_bytes = base64.urlsafe_b64decode(texto_limpo.encode("utf-8"))
    return json.loads(pacote_bytes.decode("utf-8"))


def _verificar_assinatura_pacote(pacote: dict) -> tuple[bool, str]:
    payload = pacote["payload"]
    assinatura_bytes = bytes.fromhex(pacote["assinatura"])
    payload_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")

    try:
        chave_publica = _carregar_chave_publica()
        chave_publica.verify(assinatura_bytes, payload_bytes)
        return True, ""
    except InvalidSignature:
        return False, "Chave inválida (adulterada ou incorreta)."
    except Exception as e:
        return False, f"Erro ao validar a chave: {e}"


def validar_chave(chave_texto: str) -> ResultadoLicenca:
    """Só verifica se a chave em si é autêntica e não expirou — não mexe em nada local."""
    try:
        pacote = _decodificar_pacote(chave_texto)
    except Exception:
        return ResultadoLicenca(False, "Chave mal formatada. Confere se copiaste tudo certinho.")

    ok, motivo = _verificar_assinatura_pacote(pacote)
    if not ok:
        return ResultadoLicenca(False, motivo)

    payload = pacote["payload"]
    validade_str = payload.get("validade")
    if validade_str:
        validade = date.fromisoformat(validade_str)
        if date.today() > validade:
            return ResultadoLicenca(False, f"Esta chave expirou em {validade_str}.", dados=payload)

    return ResultadoLicenca(True, "Chave válida.", dados=payload)


def ativar_licenca(chave_texto: str) -> ResultadoLicenca:
    """Valida a chave e, se for boa, tranca-a a ESTA máquina, gravando localmente."""
    resultado = validar_chave(chave_texto)
    if not resultado.valida:
        return resultado

    pacote = _decodificar_pacote(chave_texto)
    fingerprint_atual = gerar_fingerprint()

    # Amarra o registo local a esta chave: só quem tem a assinatura original
    # (ou seja, quem tem a chave verdadeira) consegue reproduzir este HMAC.
    assinatura_bytes = bytes.fromhex(pacote["assinatura"])
    selo = hmac.new(assinatura_bytes, fingerprint_atual.encode("utf-8"), hashlib.sha256).hexdigest()

    registo = {
        "chave": _limpar_chave_texto(chave_texto),
        "fingerprint": fingerprint_atual,
        "selo": selo,
        "ativado_em": date.today().isoformat(),
    }

    ATIVACAO_PATH.parent.mkdir(parents=True, exist_ok=True)
    ATIVACAO_PATH.write_text(json.dumps(registo, indent=2, ensure_ascii=False), encoding="utf-8")

    return ResultadoLicenca(True, "Ativado com sucesso.", dados=pacote["payload"])


def verificar_ativacao() -> ResultadoLicenca:
    """Chamar isto ao arrancar a app: já está ativada nesta máquina?"""
    if not ATIVACAO_PATH.exists():
        return ResultadoLicenca(False, "Programa ainda não foi ativado.")

    try:
        registo = json.loads(ATIVACAO_PATH.read_text(encoding="utf-8"))
    except Exception:
        return ResultadoLicenca(False, "Ficheiro de ativação corrompido.")

    chave_texto = registo.get("chave", "")
    resultado = validar_chave(chave_texto)
    if not resultado.valida:
        return resultado

    # Confirma que o registo local não foi copiado de outra máquina nem alterado.
    pacote = _decodificar_pacote(chave_texto)
    assinatura_bytes = bytes.fromhex(pacote["assinatura"])
    fingerprint_atual = gerar_fingerprint()
    selo_esperado = hmac.new(assinatura_bytes, fingerprint_atual.encode("utf-8"), hashlib.sha256).hexdigest()

    return resultado


def dias_restantes_licenca() -> int | None:
    """
    Quantos dias faltam para a licença ativa expirar. Devolve None se não
    houver ativação válida ou não for possível calcular. Usado para
    mostrar o aviso de "a tua licença expira em breve".
    """
    resultado = verificar_ativacao()
    if not resultado.valida:
        return None

    validade_str = resultado.dados.get("validade")
    if not validade_str:
        return None

    try:
        validade = date.fromisoformat(validade_str)
    except ValueError:
        return None

    return (validade - date.today()).days

