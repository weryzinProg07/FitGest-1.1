"""
Gestão de utilizadores: criação e autenticação.
As passwords NUNCA são guardadas em texto simples — usamos bcrypt.
"""

import bcrypt
from database.db import get_connection


def criar_usuario(nome: str, utilizador: str, senha: str, role: str) -> int:
    """Cria um novo utilizador. role: 'funcionario' | 'gerente' | 'admin'."""
    senha_hash = bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO usuarios (nome, utilizador, senha_hash, role)
           VALUES (?, ?, ?, ?)""",
        (nome, utilizador, senha_hash, role),
    )
    conn.commit()
    novo_id = cur.lastrowid
    conn.close()
    return novo_id


def autenticar(utilizador: str, senha: str):
    """
    Verifica utilizador + palavra-passe.
    Devolve o registo do utilizador (dict) se válido, ou None se inválido.
    O 'role' vem já embutido no registo — não é escolhido no login.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM usuarios WHERE utilizador = ? AND ativo = 1",
        (utilizador,),
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return None

    if bcrypt.checkpw(senha.encode("utf-8"), row["senha_hash"].encode("utf-8")):
        return dict(row)
    return None


def existe_algum_usuario() -> bool:
    """Usado para saber se é a primeira vez que a app corre (ainda sem Admin criado)."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as total FROM usuarios")
    total = cur.fetchone()["total"]
    conn.close()
    return total > 0


def listar_usuarios(incluir_inativos: bool = True) -> list:
    conn = get_connection()
    if incluir_inativos:
        rows = conn.execute("SELECT * FROM usuarios ORDER BY nome").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM usuarios WHERE ativo = 1 ORDER BY nome"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def atualizar_usuario(usuario_id: int, nome: str, role: str, nova_senha: str = None):
    """Edita nome/role de um utilizador. Se nova_senha vier preenchida, também a troca."""
    conn = get_connection()
    if nova_senha:
        senha_hash = bcrypt.hashpw(nova_senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        conn.execute(
            "UPDATE usuarios SET nome = ?, role = ?, senha_hash = ? WHERE id = ?",
            (nome, role, senha_hash, usuario_id),
        )
    else:
        conn.execute(
            "UPDATE usuarios SET nome = ?, role = ? WHERE id = ?",
            (nome, role, usuario_id),
        )
    conn.commit()
    conn.close()


def definir_ativo(usuario_id: int, ativo: bool):
    """Desativa (ou reativa) um utilizador. Preferível a apagar, mantém o histórico."""
    conn = get_connection()
    conn.execute("UPDATE usuarios SET ativo = ? WHERE id = ?", (1 if ativo else 0, usuario_id))
    conn.commit()
    conn.close()


def utilizador_existe(utilizador: str) -> bool:
    conn = get_connection()
    row = conn.execute(
        "SELECT 1 FROM usuarios WHERE utilizador = ?", (utilizador,)
    ).fetchone()
    conn.close()
    return row is not None
