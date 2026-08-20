"""Consultas agregadas usadas no Dashboard e na página de Relatórios."""

from database.db import get_connection


def estatisticas_dashboard() -> dict:
    conn = get_connection()

    total_alunos_ativos = conn.execute(
        "SELECT COUNT(*) as c FROM alunos WHERE ativo = 1"
    ).fetchone()["c"]

    total_alunos_inativos = conn.execute(
        "SELECT COUNT(*) as c FROM alunos WHERE ativo = 0"
    ).fetchone()["c"]

    receita_mes = conn.execute(
        """SELECT COALESCE(SUM(valor), 0) as total FROM pagamentos
           WHERE status = 'pago' AND strftime('%Y-%m', data_pagamento) = strftime('%Y-%m', 'now')"""
    ).fetchone()["total"]

    receita_total = conn.execute(
        "SELECT COALESCE(SUM(valor), 0) as total FROM pagamentos WHERE status = 'pago'"
    ).fetchone()["total"]

    pendentes_qtd = conn.execute(
        "SELECT COUNT(*) as c FROM pagamentos WHERE status = 'pendente'"
    ).fetchone()["c"]

    pendentes_valor = conn.execute(
        "SELECT COALESCE(SUM(valor), 0) as total FROM pagamentos WHERE status = 'pendente'"
    ).fetchone()["total"]

    faturas_emitidas = conn.execute("SELECT COUNT(*) as c FROM faturas").fetchone()["c"]

    receita_por_mes = conn.execute(
        """SELECT strftime('%Y-%m', data_pagamento) as mes, SUM(valor) as total
           FROM pagamentos WHERE status = 'pago'
           GROUP BY mes ORDER BY mes DESC LIMIT 6"""
    ).fetchall()

    alunos_por_plano = conn.execute(
        """SELECT COALESCE(NULLIF(plano, ''), 'Sem plano') as plano, COUNT(*) as total
           FROM alunos WHERE ativo = 1 GROUP BY plano ORDER BY total DESC"""
    ).fetchall()

    ultimos_pagamentos = conn.execute(
        """SELECT pagamentos.*, alunos.nome as aluno_nome
           FROM pagamentos JOIN alunos ON alunos.id = pagamentos.aluno_id
           ORDER BY pagamentos.id DESC LIMIT 5"""
    ).fetchall()

    conn.close()

    return {
        "total_alunos_ativos": total_alunos_ativos,
        "total_alunos_inativos": total_alunos_inativos,
        "receita_mes": receita_mes,
        "receita_total": receita_total,
        "pendentes_qtd": pendentes_qtd,
        "pendentes_valor": pendentes_valor,
        "faturas_emitidas": faturas_emitidas,
        "receita_por_mes": [dict(r) for r in reversed(receita_por_mes)],
        "alunos_por_plano": [dict(r) for r in alunos_por_plano],
        "ultimos_pagamentos": [dict(r) for r in ultimos_pagamentos],
    }


def dados_relatorio(data_inicio: str, data_fim: str) -> dict:
    conn = get_connection()

    receita_periodo = conn.execute(
        """SELECT COALESCE(SUM(valor), 0) as total FROM pagamentos
           WHERE status = 'pago' AND data_pagamento BETWEEN ? AND ?""",
        (data_inicio, data_fim),
    ).fetchone()["total"]

    qtd_pagamentos = conn.execute(
        "SELECT COUNT(*) as c FROM pagamentos WHERE data_pagamento BETWEEN ? AND ?",
        (data_inicio, data_fim),
    ).fetchone()["c"]

    por_status = conn.execute(
        """SELECT status, COUNT(*) as qtd, COALESCE(SUM(valor),0) as total
           FROM pagamentos WHERE data_pagamento BETWEEN ? AND ?
           GROUP BY status""",
        (data_inicio, data_fim),
    ).fetchall()

    por_forma_pagamento = conn.execute(
        """SELECT COALESCE(NULLIF(forma_pagamento,''), 'Não especificado') as forma,
                  COUNT(*) as qtd, COALESCE(SUM(valor),0) as total
           FROM pagamentos WHERE data_pagamento BETWEEN ? AND ? AND status = 'pago'
           GROUP BY forma""",
        (data_inicio, data_fim),
    ).fetchall()

    receita_por_dia = conn.execute(
        """SELECT data_pagamento as dia, SUM(valor) as total
           FROM pagamentos WHERE status = 'pago' AND data_pagamento BETWEEN ? AND ?
           GROUP BY dia ORDER BY dia""",
        (data_inicio, data_fim),
    ).fetchall()

    # Detalhe de cada pagamento — inclui contacto do aluno e quem registou
    # (funcionário/gerente/admin), para se conseguir rastrear a origem e
    # a responsabilidade de cada valor recebido.
    pagamentos_detalhe = conn.execute(
        """SELECT pagamentos.*, alunos.nome as aluno_nome, alunos.telefone as aluno_telefone,
                  usuarios.nome as registado_por_nome
           FROM pagamentos
           JOIN alunos ON alunos.id = pagamentos.aluno_id
           LEFT JOIN usuarios ON usuarios.id = pagamentos.registado_por
           WHERE data_pagamento BETWEEN ? AND ?
           ORDER BY data_pagamento DESC, pagamentos.id DESC""",
        (data_inicio, data_fim),
    ).fetchall()

    # Resumo por aluno — total pago no período, por aluno, para se ver
    # rapidamente de onde veio o dinheiro sem ter de somar linha a linha.
    resumo_por_aluno = conn.execute(
        """SELECT alunos.nome as aluno_nome, alunos.telefone as aluno_telefone,
                  COUNT(pagamentos.id) as qtd_pagamentos,
                  COALESCE(SUM(CASE WHEN pagamentos.status = 'pago' THEN pagamentos.valor ELSE 0 END), 0) as total_pago,
                  COALESCE(SUM(CASE WHEN pagamentos.status = 'pendente' THEN pagamentos.valor ELSE 0 END), 0) as total_pendente
           FROM pagamentos
           JOIN alunos ON alunos.id = pagamentos.aluno_id
           WHERE pagamentos.data_pagamento BETWEEN ? AND ?
           GROUP BY alunos.id
           ORDER BY total_pago DESC""",
        (data_inicio, data_fim),
    ).fetchall()

    # Total por plano — quantos pagamentos e quanto renderam, por plano.
    por_plano = conn.execute(
        """SELECT COALESCE(NULLIF(plano,''), 'Sem plano') as plano,
                  COUNT(*) as qtd, COALESCE(SUM(valor),0) as total
           FROM pagamentos WHERE data_pagamento BETWEEN ? AND ? AND status = 'pago'
           GROUP BY plano ORDER BY total DESC""",
        (data_inicio, data_fim),
    ).fetchall()

    novos_alunos = conn.execute(
        "SELECT COUNT(*) as c FROM alunos WHERE data_inicio BETWEEN ? AND ?",
        (data_inicio, data_fim),
    ).fetchone()["c"]

    # Totais gerais da academia (não filtrados pelo período) — dão contexto
    # ao relatório: quantos alunos existem ao todo, ativos e inativos.
    total_alunos_ativos = conn.execute(
        "SELECT COUNT(*) as c FROM alunos WHERE ativo = 1"
    ).fetchone()["c"]
    total_alunos_inativos = conn.execute(
        "SELECT COUNT(*) as c FROM alunos WHERE ativo = 0"
    ).fetchone()["c"]

    conn.close()

    return {
        "receita_periodo": receita_periodo,
        "qtd_pagamentos": qtd_pagamentos,
        "por_status": [dict(r) for r in por_status],
        "por_forma_pagamento": [dict(r) for r in por_forma_pagamento],
        "por_plano": [dict(r) for r in por_plano],
        "receita_por_dia": [dict(r) for r in receita_por_dia],
        "pagamentos_detalhe": [dict(r) for r in pagamentos_detalhe],
        "resumo_por_aluno": [dict(r) for r in resumo_por_aluno],
        "novos_alunos": novos_alunos,
        "total_alunos_ativos": total_alunos_ativos,
        "total_alunos_inativos": total_alunos_inativos,
    }
