"""
Módulo central de acesso à base de dados do FitGest.
Cada ginásio (instalação) tem o seu próprio ficheiro SQLite local.
"""

import sqlite3
from pathlib import Path

from config.caminhos import pasta_dados

# Fica sempre ao lado do .exe (ou da pasta do projeto, em desenvolvimento) —
# nunca dentro da pasta temporária do PyInstaller, para não se perder.
DB_PATH = pasta_dados() / "fitgest.db"


def get_connection() -> sqlite3.Connection:
    """Devolve uma ligação à BD com row_factory configurado (acesso por nome de coluna)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Cria todas as tabelas se ainda não existirem. Chamado sempre que a app arranca."""
    conn = get_connection()
    cur = conn.cursor()

    # --- Utilizadores (Funcionário / Gerente / Admin) ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            utilizador TEXT NOT NULL UNIQUE,
            senha_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('funcionario', 'gerente', 'admin')),
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_em TEXT NOT NULL DEFAULT (datetime('now'))
        );
    """)

    # --- Configurações do ginásio (dados do "Setup inicial") ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS configuracoes_ginasio (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            nome TEXT,
            nif TEXT,
            telefone TEXT,
            localizacao TEXT,
            logo_path TEXT,
            cor_destaque TEXT DEFAULT '#2F5FEA',
            tema TEXT DEFAULT 'claro' CHECK(tema IN ('claro', 'escuro')),
            setup_concluido INTEGER NOT NULL DEFAULT 0
        );
    """)
    # Garante que existe sempre exatamente 1 linha de configuração
    cur.execute("""
        INSERT OR IGNORE INTO configuracoes_ginasio (id, setup_concluido)
        VALUES (1, 0);
    """)

    # --- Licença (dados da licença offline instalada neste PC) ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS licenca (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            fingerprint TEXT,
            ginasio_nome TEXT,
            validade TEXT,
            payload_json TEXT,
            assinatura TEXT,
            ativa INTEGER NOT NULL DEFAULT 0
        );
    """)

    # --- Planos (catálogo de mensalidades) ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS planos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            preco REAL NOT NULL,
            duracao_dias INTEGER NOT NULL DEFAULT 30,
            ativo INTEGER NOT NULL DEFAULT 1
        );
    """)

    # --- Alunos ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alunos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            telefone TEXT,
            email TEXT,
            plano TEXT,
            data_inicio TEXT DEFAULT (datetime('now')),
            data_fim TEXT,
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_em TEXT NOT NULL DEFAULT (datetime('now'))
        );
    """)

    # Migração: bases de dados criadas antes desta versão não têm a coluna
    # data_fim. SQLite não suporta "ADD COLUMN IF NOT EXISTS", por isso
    # verificamos manualmente antes de adicionar.
    colunas_alunos = [linha["name"] for linha in cur.execute("PRAGMA table_info(alunos)").fetchall()]
    if "data_fim" not in colunas_alunos:
        cur.execute("ALTER TABLE alunos ADD COLUMN data_fim TEXT")
    if "foto_path" not in colunas_alunos:
        cur.execute("ALTER TABLE alunos ADD COLUMN foto_path TEXT")

    # --- Pagamentos ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pagamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL REFERENCES alunos(id) ON DELETE CASCADE,
            valor REAL NOT NULL,
            plano TEXT,
            forma_pagamento TEXT,
            status TEXT NOT NULL DEFAULT 'pago' CHECK(status IN ('pago', 'pendente')),
            data_pagamento TEXT DEFAULT (date('now')),
            registado_por INTEGER REFERENCES usuarios(id)
        );
    """)

    # --- Faturas emitidas (histórico + numeração sequencial) ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS faturas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT NOT NULL UNIQUE,
            pagamento_id INTEGER NOT NULL REFERENCES pagamentos(id) ON DELETE CASCADE,
            caminho_pdf TEXT,
            emitida_em TEXT NOT NULL DEFAULT (datetime('now'))
        );
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Base de dados criada/verificada em: {DB_PATH}")
