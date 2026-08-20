"""
Gestão de pagamentos dos alunos.

Sempre que um pagamento fica com status 'pago' (seja já ao registar, seja
mais tarde ao marcar como pago), o acesso do aluno é automaticamente
estendido com base na duração do plano — isto é o que permite tanto a
renovação normal como um aluno pagar adiantado para alargar o prazo.
"""

from database.db import get_connection
from database.planos import obter_plano_por_nome


def listar_pagamentos(termo_busca: str = "", apenas_pendentes: bool = False) -> list:
    conn = get_connection()
    query = """
        SELECT pagamentos.*, alunos.nome as aluno_nome
        FROM pagamentos
        JOIN alunos ON alunos.id = pagamentos.aluno_id
        WHERE 1=1
    """
    params = []

    if apenas_pendentes:
        query += " AND pagamentos.status = 'pendente'"

    if termo_busca:
        query += " AND alunos.nome LIKE ?"
        params.append(f"%{termo_busca}%")

    query += " ORDER BY pagamentos.data_pagamento DESC, pagamentos.id DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def pagamentos_do_aluno(aluno_id: int, limite: int = 10) -> list:
    """Histórico de pagamentos de um aluno específico — usado na ficha dele."""
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM pagamentos WHERE aluno_id = ?
           ORDER BY data_pagamento DESC, id DESC LIMIT ?""",
        (aluno_id, limite),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obter_pagamento(pagamento_id: int) -> dict:
    conn = get_connection()
    row = conn.execute(
        """SELECT pagamentos.*, alunos.nome as aluno_nome, alunos.telefone as aluno_telefone,
                  alunos.email as aluno_email
           FROM pagamentos JOIN alunos ON alunos.id = pagamentos.aluno_id
           WHERE pagamentos.id = ?""",
        (pagamento_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def _aplicar_efeito_pagamento_pago(aluno_id: int, plano_nome: str, data_pagamento: str = None):
    """
    Estende o acesso do aluno com base na duração do plano pago, e
    atualiza também o nome do plano guardado nele — antes só a duração
    mudava (data_fim), mas 'alunos.plano' continuava a mostrar o plano
    antigo até se editar o aluno manualmente. Agora os dois ficam sempre
    em sincronia com o último pagamento pago.

    data_pagamento: a data escolhida no diálogo de pagamento — é a partir
    dela que os dias são contados (antes disto era ignorado e contava
    sempre a partir da data real de hoje, mesmo escolhendo outra data).
    """
    from database.alunos import estender_acesso, definir_plano  # import local evita ciclo de imports

    plano_info = obter_plano_por_nome(plano_nome) if plano_nome else None
    if plano_info:
        definir_plano(aluno_id, plano_nome)
        # Plano de 0 dias = só inscrição, nunca dá acesso — não mexe em
        # data_fim, para não marcar o aluno como "expirado" por engano
        # (data_fim = agora ficaria no passado por poucos segundos).
        if plano_info["duracao_dias"] > 0:
            estender_acesso(aluno_id, plano_info["duracao_dias"], data_referencia=data_pagamento)


def _reverter_efeito_pagamento_pago(aluno_id: int, plano_nome: str):
    """
    Tira os dias que um pagamento pago tinha concedido (ao apagar/corrigir).
    Se depois disto não sobrar nenhum outro pagamento pago para este aluno,
    reset total para 'sem informação' em vez de deixar uma data no passado
    que não corresponde a nada real.
    """
    from database.alunos import reduzir_acesso, definir_data_fim  # import local evita ciclo

    plano_info = obter_plano_por_nome(plano_nome) if plano_nome else None
    if not plano_info:
        return

    reduzir_acesso(aluno_id, plano_info["duracao_dias"])

    conn = get_connection()
    restam_pagos = conn.execute(
        "SELECT COUNT(*) as c FROM pagamentos WHERE aluno_id = ? AND status = 'pago'",
        (aluno_id,),
    ).fetchone()["c"]
    conn.close()

    if restam_pagos == 0:
        definir_data_fim(aluno_id, None)


def registar_pagamento(aluno_id: int, valor: float, plano: str, forma_pagamento: str,
                        status: str, data_pagamento: str, registado_por: int) -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO pagamentos (aluno_id, valor, plano, forma_pagamento, status,
                                    data_pagamento, registado_por)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (aluno_id, valor, plano, forma_pagamento, status, data_pagamento, registado_por),
    )
    conn.commit()
    novo_id = cur.lastrowid
    conn.close()

    if status == "pago":
        _aplicar_efeito_pagamento_pago(aluno_id, plano, data_pagamento)

    return novo_id


def marcar_como_pago(pagamento_id: int):
    conn = get_connection()
    linha = conn.execute(
        "SELECT aluno_id, plano FROM pagamentos WHERE id = ?", (pagamento_id,)
    ).fetchone()
    conn.execute(
        "UPDATE pagamentos SET status = 'pago', data_pagamento = date('now') WHERE id = ?",
        (pagamento_id,),
    )
    conn.commit()
    conn.close()

    if linha:
        from datetime import date
        _aplicar_efeito_pagamento_pago(linha["aluno_id"], linha["plano"], str(date.today()))


def excluir_pagamento(pagamento_id: int):
    """
    Apaga um pagamento registado por engano. Se ele estava 'pago', tira de
    volta os dias de acesso que tinha concedido, para não deixar acesso
    "fantasma" no aluno.
    """
    conn = get_connection()
    linha = conn.execute(
        "SELECT aluno_id, plano, status FROM pagamentos WHERE id = ?", (pagamento_id,)
    ).fetchone()

    if linha is None:
        conn.close()
        return

    conn.execute("DELETE FROM pagamentos WHERE id = ?", (pagamento_id,))
    conn.commit()
    conn.close()

    if linha["status"] == "pago":
        _reverter_efeito_pagamento_pago(linha["aluno_id"], linha["plano"])


def atualizar_pagamento(pagamento_id: int, valor: float, plano: str, forma_pagamento: str,
                         status: str, data_pagamento: str):
    """
    Corrige um pagamento já registado (valor errado, plano errado, etc.).
    Se o status 'pago' ou o plano mudarem, reverte o efeito antigo no
    acesso do aluno e aplica o novo — evita ficar com dias a mais/a menos
    por causa da correção.
    """
    conn = get_connection()
    antigo = conn.execute(
        "SELECT aluno_id, plano, status FROM pagamentos WHERE id = ?", (pagamento_id,)
    ).fetchone()

    if antigo is None:
        conn.close()
        return

    conn.execute(
        """UPDATE pagamentos SET valor = ?, plano = ?, forma_pagamento = ?,
               status = ?, data_pagamento = ? WHERE id = ?""",
        (valor, plano, forma_pagamento, status, data_pagamento, pagamento_id),
    )
    conn.commit()
    conn.close()

    aluno_id = antigo["aluno_id"]

    # Só mexe no acesso se algo relevante para o cálculo mudou
    if antigo["status"] == "pago":
        _reverter_efeito_pagamento_pago(aluno_id, antigo["plano"])
    if status == "pago":
        _aplicar_efeito_pagamento_pago(aluno_id, plano, data_pagamento)
