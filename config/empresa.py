"""
Configuração da empresa (ginásio) — preenchida uma única vez pelo Admin
no primeiro arranque (setup wizard). Fica guardada na tabela
'configuracoes_ginasio' (sempre uma única linha, id=1).
"""

from database.db import get_connection


CAMPOS = ("nome", "nif", "telefone", "localizacao", "logo_path", "cor_destaque", "tema")


def obter_configuracao() -> dict:
    conn = get_connection()
    row = conn.execute("SELECT * FROM configuracoes_ginasio WHERE id = 1").fetchone()
    conn.close()
    return dict(row) if row else {}


def setup_concluido() -> bool:
    config = obter_configuracao()
    return bool(config.get("setup_concluido"))

 
def salvar_configuracao(nome, nif, telefone, localizacao, logo_path=None,
                         cor_destaque="#2F5FEA", tema="claro"):
    conn = get_connection()
    conn.execute(
        """UPDATE configuracoes_ginasio
           SET nome = ?, nif = ?, telefone = ?, localizacao = ?,
               logo_path = COALESCE(?, logo_path),
               cor_destaque = ?, tema = ?, setup_concluido = 1
           WHERE id = 1""",
        (nome, nif, telefone, localizacao, logo_path, cor_destaque, tema),
    )
    conn.commit()
    conn.close()


def atualizar_tema(tema: str):
    """tema: 'claro' ou 'escuro' — usado no toggle de dark mode a qualquer momento."""
    conn = get_connection()
    conn.execute("UPDATE configuracoes_ginasio SET tema = ? WHERE id = 1", (tema,))
    conn.commit()
    conn.close()


def atualizar_cor_destaque(cor_hex: str):
    """Permite personalizar a cor principal da interface (ex: '#2F5FEA')."""
    conn = get_connection()
    conn.execute("UPDATE configuracoes_ginasio SET cor_destaque = ? WHERE id = 1", (cor_hex,))
    conn.commit()
    conn.close()
