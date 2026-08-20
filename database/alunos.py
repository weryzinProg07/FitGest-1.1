"""
Gestão de alunos: criar, listar, editar, ativar/desativar.

Cada aluno tem uma data_inicio (com hora) e uma data_fim (com hora) —
é essa data_fim que define até quando ele tem acesso ao ginásio, com
base na duração do plano dele. Cada pagamento pago 'estende' essa
data_fim (ver estender_acesso), permitindo tanto a renovação normal
como um aluno pagar adiantado para alargar o prazo de acesso.
"""

from datetime import datetime, timedelta

from database.db import get_connection

FORMATO_DATA_HORA = "%Y-%m-%d %H:%M"


def _agora_texto() -> str:
    return datetime.now().strftime(FORMATO_DATA_HORA)


def listar_alunos(apenas_ativos: bool = False, termo_busca: str = "") -> list:
    conn = get_connection()
    query = "SELECT * FROM alunos WHERE 1=1"
    params = []

    if apenas_ativos:
        query += " AND ativo = 1"

    if termo_busca:
        query += " AND (nome LIKE ? OR telefone LIKE ? OR email LIKE ?)"
        termo = f"%{termo_busca}%"
        params += [termo, termo, termo]

    query += " ORDER BY nome"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obter_aluno(aluno_id: int) -> dict:
    conn = get_connection()
    row = conn.execute("SELECT * FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def criar_aluno(nome: str, telefone: str, email: str, plano: str, data_inicio: str,
                 foto_path: str = None) -> int:
    """
    data_inicio vem só com a data (escolhida pelo utilizador no formulário);
    completamos com a hora atual.

    IMPORTANTE: cadastrar o aluno aqui NÃO concede nenhum dia de acesso —
    data_fim fica em branco. O acesso só é concedido quando um pagamento
    é registado como pago (ver estender_acesso / registar_pagamento).
    Isto evita o "dobro de dias" que acontecia quando o cadastro já dava
    dias e o pagamento seguinte dava outra vez.
    """
    data_inicio_dt = datetime.strptime(data_inicio, "%Y-%m-%d").replace(
        hour=datetime.now().hour, minute=datetime.now().minute
    )
    data_inicio_texto = data_inicio_dt.strftime(FORMATO_DATA_HORA)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO alunos (nome, telefone, email, plano, data_inicio, data_fim, foto_path)
           VALUES (?, ?, ?, ?, ?, NULL, ?)""",
        (nome, telefone, email, plano, data_inicio_texto, foto_path),
    )
    conn.commit()
    novo_id = cur.lastrowid
    conn.close()
    return novo_id


def atualizar_aluno(aluno_id: int, nome: str, telefone: str, email: str, plano: str,
                     foto_path: str = None, manter_foto_atual: bool = True):
    """
    Atualiza os dados do aluno. Se o plano for diferente do que estava
    guardado, recalcula a data_fim com base na duração do NOVO plano,
    a partir da data_inicio já registada — é uma correção explícita feita
    pelo admin/gerente (ex: "afinal ele está no Trimestral, não no Mensal"),
    diferente da concessão automática de dias que só acontece via pagamento.

    foto_path: novo caminho da foto. Se manter_foto_atual=True e foto_path
    for None, a foto anterior não é alterada.
    """
    from database.planos import obter_plano_por_nome  # import local evita ciclo

    aluno_atual = obter_aluno(aluno_id)
    if aluno_atual is None:
        return

    nova_data_fim = aluno_atual.get("data_fim")
    if plano != aluno_atual.get("plano"):
        plano_info = obter_plano_por_nome(plano)
        if plano_info and aluno_atual.get("data_inicio"):
            try:
                data_inicio_dt = datetime.strptime(aluno_atual["data_inicio"], FORMATO_DATA_HORA)
                nova_data_fim = (data_inicio_dt + timedelta(days=plano_info["duracao_dias"])).strftime(FORMATO_DATA_HORA)
            except ValueError:
                pass

    foto_final = aluno_atual.get("foto_path") if (manter_foto_atual and foto_path is None) else foto_path

    conn = get_connection()
    conn.execute(
        """UPDATE alunos SET nome = ?, telefone = ?, email = ?, plano = ?,
               data_fim = ?, foto_path = ?
           WHERE id = ?""",
        (nome, telefone, email, plano, nova_data_fim, foto_final, aluno_id),
    )
    conn.commit()
    conn.close()


def excluir_aluno(aluno_id: int):
    """Apaga o aluno e todos os pagamentos ligados a ele (ON DELETE CASCADE)."""
    conn = get_connection()
    conn.execute("DELETE FROM alunos WHERE id = ?", (aluno_id,))
    conn.commit()
    conn.close()


def definir_ativo(aluno_id: int, ativo: bool):
    conn = get_connection()
    conn.execute("UPDATE alunos SET ativo = ? WHERE id = ?", (1 if ativo else 0, aluno_id))
    conn.commit()
    conn.close()


def contar_ativos() -> int:
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) as c FROM alunos WHERE ativo = 1").fetchone()["c"]
    conn.close()
    return total


def estender_acesso(aluno_id: int, duracao_dias: int, data_referencia: str = None) -> str:
    """
    Estende o acesso do aluno em 'duracao_dias'.
 
    data_referencia (formato 'yyyy-MM-dd', opcional): a data que conta como
    "hoje" para este cálculo — normalmente a data escolhida no diálogo de
    pagamento (Data). Antes, isto era sempre ignorado e usava-se sempre a
    data real do sistema, o que fazia o prazo contar sempre a partir de
    hoje mesmo escolhendo outra data manualmente. Se não for passada,
    usa-se a data/hora real do sistema (comportamento antigo).
 
    Base usada para somar os dias:
    - Se já tem data_fim e ainda está dentro do prazo (no futuro face à
      data de referência), soma a partir dessa data_fim — é o que permite
      "pagar adiantado" e ir acumulando dias numa renovação normal.
    - Caso contrário (nunca teve acesso, ou já expirou face à data de
      referência), conta a partir da própria data de referência.
    Devolve a nova data_fim (texto).
    """
    aluno = obter_aluno(aluno_id)
    agora = datetime.now()
 
    referencia = agora
    if data_referencia:
        try:
            referencia = datetime.strptime(data_referencia, "%Y-%m-%d").replace(
                hour=agora.hour, minute=agora.minute
            )
        except ValueError:
            pass
 
    base = referencia
    if aluno and aluno.get("data_fim"):
        try:
            data_fim_atual = datetime.strptime(aluno["data_fim"], FORMATO_DATA_HORA)
            if data_fim_atual > referencia:
                base = data_fim_atual
        except ValueError:
            pass
 
    nova_data_fim = base + timedelta(days=duracao_dias)
    nova_data_fim_texto = nova_data_fim.strftime(FORMATO_DATA_HORA)
 
    conn = get_connection()
    conn.execute("UPDATE alunos SET data_fim = ? WHERE id = ?", (nova_data_fim_texto, aluno_id))
    conn.commit()
    conn.close()
 
    return nova_data_fim_texto

def reduzir_acesso(aluno_id: int, duracao_dias: int):
    """
    Inverso de estender_acesso — usado quando um pagamento pago é apagado
    por engano, para tirar os dias que ele tinha concedido.
    """
    aluno = obter_aluno(aluno_id)
    if not aluno or not aluno.get("data_fim"):
        return

    try:
        data_fim_atual = datetime.strptime(aluno["data_fim"], FORMATO_DATA_HORA)
    except ValueError:
        return

    nova_data_fim = data_fim_atual - timedelta(days=duracao_dias)
    conn = get_connection()
    conn.execute(
        "UPDATE alunos SET data_fim = ? WHERE id = ?",
        (nova_data_fim.strftime(FORMATO_DATA_HORA), aluno_id),
    )
    conn.commit()
    conn.close()


def definir_plano(aluno_id: int, plano_nome: str):
    """
    Atualiza só o nome do plano guardado no aluno, sem mexer em data_fim.
    Usado quando um pagamento é registado com um plano diferente do que
    o aluno tinha antes (ex: mudou do Mensal para o Trimestral ao pagar)
    — a duração já é tratada por estender_acesso, isto só mantém o
    'Plano: X' mostrado na ficha/tabela em sincronia com o que foi pago.
    """
    conn = get_connection()
    conn.execute("UPDATE alunos SET plano = ? WHERE id = ?", (plano_nome, aluno_id))
    conn.commit()
    conn.close()


def definir_data_fim(aluno_id: int, data_fim_texto):
    """Define diretamente a data_fim (ou None). Usado para resets pontuais."""
    conn = get_connection()
    conn.execute("UPDATE alunos SET data_fim = ? WHERE id = ?", (data_fim_texto, aluno_id))
    conn.commit()
    conn.close()


def calcular_situacao_acesso(data_fim_texto: str) -> dict:
    """
    Traduz a data_fim guardada em algo pronto a mostrar na interface:
    dias restantes (ou dias em atraso) e um estado ('ativo'/'a_expirar'/'expirado'/'sem_info').
    """
    if not data_fim_texto:
        return {"estado": "sem_info", "dias_restantes": None, "data_fim": None}

    try:
        data_fim = datetime.strptime(data_fim_texto, FORMATO_DATA_HORA)
    except ValueError:
        return {"estado": "sem_info", "dias_restantes": None, "data_fim": None}

    diferenca = data_fim - datetime.now()
    dias_restantes = diferenca.days

    if diferenca.total_seconds() < 0:
        estado = "expirado"
    elif dias_restantes <= 3:
        estado = "a_expirar"
    else:
        estado = "ativo"

    return {"estado": estado, "dias_restantes": dias_restantes, "data_fim": data_fim}

    """
Gestão de alunos: criar, listar, editar, ativar/desativar.

Cada aluno tem uma data_inicio (com hora) e uma data_fim (com hora) —
é essa data_fim que define até quando ele tem acesso ao ginásio, com
base na duração do plano dele. Cada pagamento pago 'estende' essa
data_fim (ver estender_acesso), permitindo tanto a renovação normal
como um aluno pagar adiantado para alargar o prazo de acesso.
"""

from datetime import datetime, timedelta

from database.db import get_connection

FORMATO_DATA_HORA = "%Y-%m-%d %H:%M"


def _agora_texto() -> str:
    return datetime.now().strftime(FORMATO_DATA_HORA)


def listar_alunos(apenas_ativos: bool = False, termo_busca: str = "") -> list:
    conn = get_connection()
    query = "SELECT * FROM alunos WHERE 1=1"
    params = []

    if apenas_ativos:
        query += " AND ativo = 1"

    if termo_busca:
        query += " AND (nome LIKE ? OR telefone LIKE ? OR email LIKE ?)"
        termo = f"%{termo_busca}%"
        params += [termo, termo, termo]

    query += " ORDER BY nome"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obter_aluno(aluno_id: int) -> dict:
    conn = get_connection()
    row = conn.execute("SELECT * FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def criar_aluno(nome: str, telefone: str, email: str, plano: str, data_inicio: str,
                 foto_path: str = None) -> int:
    """
    data_inicio vem só com a data (escolhida pelo utilizador no formulário);
    completamos com a hora atual.

    IMPORTANTE: cadastrar o aluno aqui NÃO concede nenhum dia de acesso —
    data_fim fica em branco. O acesso só é concedido quando um pagamento
    é registado como pago (ver estender_acesso / registar_pagamento).
    Isto evita o "dobro de dias" que acontecia quando o cadastro já dava
    dias e o pagamento seguinte dava outra vez.
    """
    data_inicio_dt = datetime.strptime(data_inicio, "%Y-%m-%d").replace(
        hour=datetime.now().hour, minute=datetime.now().minute
    )
    data_inicio_texto = data_inicio_dt.strftime(FORMATO_DATA_HORA)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO alunos (nome, telefone, email, plano, data_inicio, data_fim, foto_path)
           VALUES (?, ?, ?, ?, ?, NULL, ?)""",
        (nome, telefone, email, plano, data_inicio_texto, foto_path),
    )
    conn.commit()
    novo_id = cur.lastrowid
    conn.close()
    return novo_id


def atualizar_aluno(aluno_id: int, nome: str, telefone: str, email: str, plano: str,
                     data_inicio: str = None, foto_path: str = None, manter_foto_atual: bool = True):
    """
    Atualiza os dados do aluno, incluindo a data_inicio (antes não era
    gravada de todo — editar a data no formulário não tinha efeito nenhum).

    Se o plano OU a data_inicio mudarem, e o aluno já tiver uma data_fim
    (ou seja, já teve pelo menos um pagamento registado), a data_fim é
    recalculada a partir da (nova) data_inicio com a duração do (novo)
    plano — é uma correção explícita do admin/gerente, ex: "a mensalidade
    dele começou no dia 9, não hoje".

    Se o aluno ainda não tinha nenhuma data_fim (nunca pagou), editar a
    data_inicio só atualiza essa data — continua sem acesso, tal como
    acontece ao cadastrar (o acesso só nasce com um pagamento).
    """
    from database.planos import obter_plano_por_nome  # import local evita ciclo

    aluno_atual = obter_aluno(aluno_id)
    if aluno_atual is None:
        return

    data_inicio_texto = aluno_atual.get("data_inicio")
    if data_inicio:
        try:
            nova_data_inicio_data = datetime.strptime(data_inicio, "%Y-%m-%d")
            # mantém a hora que já estava guardada, só troca o dia/mês/ano
            hora_ref = datetime.now()
            if aluno_atual.get("data_inicio"):
                try:
                    hora_ref = datetime.strptime(aluno_atual["data_inicio"], FORMATO_DATA_HORA)
                except ValueError:
                    pass
            data_inicio_texto = nova_data_inicio_data.replace(
                hour=hora_ref.hour, minute=hora_ref.minute
            ).strftime(FORMATO_DATA_HORA)
        except ValueError:
            pass

    mudou_plano = plano != aluno_atual.get("plano")
    mudou_data_inicio = data_inicio_texto != aluno_atual.get("data_inicio")

    nova_data_fim = aluno_atual.get("data_fim")
    if aluno_atual.get("data_fim") and (mudou_plano or mudou_data_inicio):
        plano_info = obter_plano_por_nome(plano)
        if plano_info:
            try:
                data_inicio_dt = datetime.strptime(data_inicio_texto, FORMATO_DATA_HORA)
                nova_data_fim = (data_inicio_dt + timedelta(days=plano_info["duracao_dias"])).strftime(FORMATO_DATA_HORA)
            except ValueError:
                pass

    foto_final = aluno_atual.get("foto_path") if (manter_foto_atual and foto_path is None) else foto_path

    conn = get_connection()
    conn.execute(
        """UPDATE alunos SET nome = ?, telefone = ?, email = ?, plano = ?,
               data_inicio = ?, data_fim = ?, foto_path = ?
           WHERE id = ?""",
        (nome, telefone, email, plano, data_inicio_texto, nova_data_fim, foto_final, aluno_id),
    )
    conn.commit()
    conn.close()


def excluir_aluno(aluno_id: int):
    """Apaga o aluno e todos os pagamentos ligados a ele (ON DELETE CASCADE)."""
    conn = get_connection()
    conn.execute("DELETE FROM alunos WHERE id = ?", (aluno_id,))
    conn.commit()
    conn.close()


def definir_ativo(aluno_id: int, ativo: bool):
    conn = get_connection()
    conn.execute("UPDATE alunos SET ativo = ? WHERE id = ?", (1 if ativo else 0, aluno_id))
    conn.commit()
    conn.close()


def contar_ativos() -> int:
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) as c FROM alunos WHERE ativo = 1").fetchone()["c"]
    conn.close()
    return total


def reduzir_acesso(aluno_id: int, duracao_dias: int):
    """
    Inverso de estender_acesso — usado quando um pagamento pago é apagado
    por engano, para tirar os dias que ele tinha concedido.
    """
    aluno = obter_aluno(aluno_id)
    if not aluno or not aluno.get("data_fim"):
        return

    try:
        data_fim_atual = datetime.strptime(aluno["data_fim"], FORMATO_DATA_HORA)
    except ValueError:
        return

    nova_data_fim = data_fim_atual - timedelta(days=duracao_dias)
    conn = get_connection()
    conn.execute(
        "UPDATE alunos SET data_fim = ? WHERE id = ?",
        (nova_data_fim.strftime(FORMATO_DATA_HORA), aluno_id),
    )
    conn.commit()
    conn.close()


def definir_data_fim(aluno_id: int, data_fim_texto):
    """Define diretamente a data_fim (ou None). Usado para resets pontuais."""
    conn = get_connection()
    conn.execute("UPDATE alunos SET data_fim = ? WHERE id = ?", (data_fim_texto, aluno_id))
    conn.commit()
    conn.close()


def calcular_situacao_acesso(data_fim_texto: str) -> dict:
    """
    Traduz a data_fim guardada em algo pronto a mostrar na interface:
    dias restantes (ou dias em atraso) e um estado ('ativo'/'a_expirar'/'expirado'/'sem_info').
    """
    if not data_fim_texto:
        return {"estado": "sem_info", "dias_restantes": None, "data_fim": None}

    try:
        data_fim = datetime.strptime(data_fim_texto, FORMATO_DATA_HORA)
    except ValueError:
        return {"estado": "sem_info", "dias_restantes": None, "data_fim": None}

    diferenca = data_fim - datetime.now()
    dias_restantes = diferenca.days

    if diferenca.total_seconds() < 0:
        estado = "expirado"
    elif dias_restantes <= 3:
        estado = "a_expirar"
    else:
        estado = "ativo"

    return {"estado": estado, "dias_restantes": dias_restantes, "data_fim": data_fim}


def listar_alertas(limite_dias_aviso: int = 5) -> dict:
    """
    Para o sino de notificações da Dashboard: alunos ativos cujo plano
    termina em 'limite_dias_aviso' dias ou menos, e alunos com pagamento
    já em atraso. Cada item vem pronto com a mensagem a mostrar.
    """
    conn = get_connection()
    ativos = conn.execute("SELECT id, nome, data_fim FROM alunos WHERE ativo = 1").fetchall()
    conn.close()

    a_expirar = []
    atrasados = []

    for row in ativos:
        situacao = calcular_situacao_acesso(row["data_fim"])
        if situacao["estado"] == "expirado":
            dias = abs(situacao["dias_restantes"])
            atrasados.append({
                "aluno_id": row["id"],
                "nome": row["nome"],
                "dias": dias,
                "mensagem": f"O aluno {row['nome']} está com {dias} dia(s) em atraso",
            })
        elif situacao["dias_restantes"] is not None and situacao["dias_restantes"] <= limite_dias_aviso:
            dias = situacao["dias_restantes"]
            a_expirar.append({
                "aluno_id": row["id"],
                "nome": row["nome"],
                "dias": dias,
                "mensagem": f"Faltam {dias} dia(s) para terminar a mensalidade de {row['nome']}",
            })

    a_expirar.sort(key=lambda item: item["dias"])
    atrasados.sort(key=lambda item: -item["dias"])

    return {"a_expirar": a_expirar, "atrasados": atrasados}