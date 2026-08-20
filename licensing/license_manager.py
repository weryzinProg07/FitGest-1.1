"""
Verificação de licença offline.

IMPORTANTE: este ficheiro só SABE VERIFICAR assinaturas, nunca gerar.
A chave privada usada para gerar licenças nunca entra neste projeto —
fica só na tua máquina (pasta fitgest_admin_tool/), fora do que é
entregue/compilado para o cliente.

Fluxo:
1. App lê licenca.key (JSON com dados + assinatura) da pasta do programa.
2. Verifica a assinatura com a chave pública embutida.
3. Verifica se o fingerprint guardado na licença bate com o fingerprint
   deste PC agora.
4. Verifica se a validade não expirou.
"""

import json
from datetime import date

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

from licensing.fingerprint import gerar_fingerprint
from config.caminhos import pasta_recursos, pasta_dados

# A chave pública vem empacotada com o programa (só leitura).
CHAVE_PUBLICA_PATH = pasta_recursos() / "licensing" / "chave_publica.pem"

# O licenca.key é colocado manualmente pelo admin/cliente ao lado do .exe —
# tem de ser lido sempre dessa pasta, nunca da pasta temporária do --onefile.
LICENCA_PATH = pasta_dados() / "licenca.key"


def _carregar_chave_publica() -> Ed25519PublicKey:
    with open(CHAVE_PUBLICA_PATH, "rb") as f:
        return serialization.load_pem_public_key(f.read())


class ResultadoLicenca:
    def __init__(self, valida: bool, motivo: str = "", dados: dict | None = None):
        self.valida = valida
        self.motivo = motivo
        self.dados = dados or {}


def verificar_licenca() -> ResultadoLicenca:
    """Função principal: chamar isto ao arrancar a app, antes de mostrar qualquer ecrã."""

    if not LICENCA_PATH.exists():
        return ResultadoLicenca(False, "Nenhum ficheiro de licença encontrado.")

    try:
        conteudo = json.loads(LICENCA_PATH.read_text(encoding="utf-8"))
        payload = conteudo["payload"]          # dict: ginasio, fingerprint, validade
        assinatura_hex = conteudo["assinatura"]  # string hex
    except (json.JSONDecodeError, KeyError):
        return ResultadoLicenca(False, "Ficheiro de licença corrompido ou inválido.")

    # 1. Verifica a assinatura criptográfica
    payload_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")
    assinatura_bytes = bytes.fromhex(assinatura_hex)

    try:
        chave_publica = _carregar_chave_publica()
        chave_publica.verify(assinatura_bytes, payload_bytes)
    except InvalidSignature:
        return ResultadoLicenca(False, "Assinatura da licença inválida (ficheiro adulterado ou copiado).")
    except Exception as e:
        return ResultadoLicenca(False, f"Erro ao validar licença: {e}")

    # 2. Verifica se o fingerprint bate com o deste PC
    fingerprint_atual = gerar_fingerprint()
    if payload.get("fingerprint") != fingerprint_atual:
        return ResultadoLicenca(
            False,
            "Esta licença pertence a outro computador. "
            "Contacta o suporte para reativar noutro PC."
        )

    # 3. Verifica validade (data)
    validade_str = payload.get("validade")  # formato 'YYYY-MM-DD'
    if validade_str:
        validade = date.fromisoformat(validade_str)
        if date.today() > validade:
            return ResultadoLicenca(False, f"Licença expirada em {validade_str}.", dados=payload)

    return ResultadoLicenca(True, "Licença válida.", dados=payload)


if __name__ == "__main__":
    resultado = verificar_licenca()
    print("Válida:" , resultado.valida)
    print("Motivo:", resultado.motivo)
    print("Dados:", resultado.dados)
