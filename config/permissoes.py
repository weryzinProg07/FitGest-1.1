"""
Permissões por papel — é isto que dá "autoridade" a cada tipo de utilizador
na interface. O papel vem sempre da BD (definido quando o utilizador foi
criado), nunca é escolhido no login.
"""

PERMISSOES = {
    "admin": {
        "dashboard", "checkin", "alunos", "pagamentos", "planos",
        "equipa", "configuracoes_empresa", "relatorios",
    },
    "gerente": {
        "dashboard", "checkin", "alunos", "pagamentos", "planos",
        "equipa", "relatorios",
    },
    "funcionario": {
        "dashboard", "checkin", "alunos", "pagamentos",
    },
}


def pode(role: str, permissao: str) -> bool:
    return permissao in PERMISSOES.get(role, set())


def pode_excluir_registros(role: str) -> bool:
    """Apagar alunos, pagamentos e planos é reservado a admin e gerente."""
    return role in ("admin", "gerente")
