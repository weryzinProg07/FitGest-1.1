"""Gestão do catálogo de planos/mensalidades."""

from database.db import get_connection


def listar_planos(apenas_ativos: bool = False) -> list:
    conn = get_connection()
    if apenas_ativos:
        rows = conn.execute(
            "SELECT * FROM planos WHERE ativo = 1 ORDER BY preco"
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM planos ORDER BY preco").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obter_plano_por_nome(nome: str) -> dict:
    """Usado para calcular quantos dias um pagamento/aluno deve ganhar de acesso."""
    if not nome:
        return None
    conn = get_connection()
    row = conn.execute("SELECT * FROM planos WHERE nome = ?", (nome,)).fetchone()
    conn.close()
    return dict(row) if row else None


def criar_plano(nome: str, preco: float, duracao_dias: int) -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO planos (nome, preco, duracao_dias) VALUES (?, ?, ?)",
        (nome, preco, duracao_dias),
    )
    conn.commit()
    novo_id = cur.lastrowid
    conn.close()
    return novo_id


def atualizar_plano(plano_id: int, nome: str, preco: float, duracao_dias: int):
    conn = get_connection()
    conn.execute(
        "UPDATE planos SET nome = ?, preco = ?, duracao_dias = ? WHERE id = ?",
        (nome, preco, duracao_dias, plano_id),
    )
    conn.commit()
    conn.close()


def definir_ativo(plano_id: int, ativo: bool):
    conn = get_connection()
    conn.execute("UPDATE planos SET ativo = ? WHERE id = ?", (1 if ativo else 0, plano_id))
    conn.commit()
    conn.close()


def excluir_plano(plano_id: int):
    """
    Apaga o plano do catálogo. Não afeta alunos/pagamentos já registados
    com esse nome de plano (o texto fica guardado neles, é só o catálogo
    de opções para novos registos que perde essa entrada).
    """
    conn = get_connection()
    conn.execute("DELETE FROM planos WHERE id = ?", (plano_id,))
    conn.commit()
    conn.close()
