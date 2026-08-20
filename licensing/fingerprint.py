"""
Gera um identificador único e estável do PC onde o FitGest está instalado.
Combina MAC address + número de série do disco -> hash SHA-256.

Isto é o que impede alguém de simplesmente copiar a pasta do programa
para outro PC e continuar a usar a mesma licença: o fingerprint muda,
a assinatura da licença deixa de bater certo.
"""

import hashlib
import platform
import subprocess
import uuid


def _mac_address() -> str:
    """MAC address da máquina (via uuid, funciona em Windows/Linux/Mac)."""
    return str(uuid.getnode())


def _disk_serial() -> str:
    """
    Número de série do disco principal.
    Windows: via 'wmic'. Linux: via /sys ou lsblk. Fallback: string vazia.
    """
    sistema = platform.system()
    try:
        if sistema == "Windows":
            saida = subprocess.check_output(
                "wmic diskdrive get serialnumber",
                shell=True, stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            linhas = [l.strip() for l in saida.splitlines() if l.strip()]
            return linhas[1] if len(linhas) > 1 else ""
        elif sistema == "Linux":
            saida = subprocess.check_output(
                "lsblk -no serial 2>/dev/null | head -n1",
                shell=True, stderr=subprocess.DEVNULL
            ).decode(errors="ignore").strip()
            return saida
        else:
            return ""
    except Exception:
        return ""


def _uuid_placa_mae() -> str:
    """
    Segunda fonte de identificação, mais estável que o MAC em alguns PCs
    (útil sobretudo quando o MAC não é detetável de forma fiável).
    Windows: UUID da motherboard. Linux: machine-id do sistema (ficheiro
    estável gerado na instalação do SO, não muda entre reinícios).
    """
    sistema = platform.system()
    try:
        if sistema == "Windows":
            saida = subprocess.check_output(
                "wmic csproduct get uuid",
                shell=True, stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            linhas = [l.strip() for l in saida.splitlines() if l.strip()]
            return linhas[1] if len(linhas) > 1 else ""
        elif sistema == "Linux":
            for caminho in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
                try:
                    with open(caminho, "r") as f:
                        return f.read().strip()
                except FileNotFoundError:
                    continue
            return ""
        else:
            return ""
    except Exception:
        return ""


def gerar_fingerprint() -> str:
    """
    Devolve um código curto e único deste PC, ex: 'A1B2C3D4E5F6G7H8'.
    É isto que o cliente te envia para pedires a licença.

    Prioriza as fontes mais ESTÁVEIS primeiro (UUID da motherboard /
    machine-id do Linux, que nunca mudam depois de instalado o SO).
    O MAC só é usado como reforço quando as outras não existem, porque
    em alguns ambientes (raro, mas acontece) pode não ser 100% fixo.
    """
    uuid_estavel = _uuid_placa_mae()
    disco = _disk_serial()

    if uuid_estavel:
        # Fonte primária estável disponível: usamo-la como base principal.
        bruto = uuid_estavel + "|" + disco
    else:
        # Sem fonte estável: cai para MAC + disco (comportamento normal
        # na grande maioria dos PCs Windows reais).
        bruto = _mac_address() + "|" + disco

    hash_completo = hashlib.sha256(bruto.encode("utf-8")).hexdigest().upper()
    # Encurtamos para os primeiros 16 caracteres, formatado em blocos de 4
    curto = hash_completo[:16]
    return "-".join(curto[i:i + 4] for i in range(0, 16, 4))


if __name__ == "__main__":
    print("Fingerprint deste PC:", gerar_fingerprint())
