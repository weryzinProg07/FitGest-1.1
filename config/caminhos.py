"""
Caminhos base do projeto — pensados para funcionar tanto quando corres
com 'python main.py' como quando corres o .exe gerado pelo PyInstaller.

O PROBLEMA que isto resolve:
Antes, cada módulo calculava o seu caminho com `Path(__file__).parent`.
Isso funciona bem em desenvolvimento, mas quando o PyInstaller empacota
tudo num .exe (principalmente em modo --onefile), o programa extrai os
ficheiros para uma pasta TEMPORÁRIA (sys._MEIPASS) que é APAGADA assim que
o programa fecha. Se o banco de dados (fitgest.db), as faturas emitidas, os
relatórios exportados ou o logo da empresa fossem guardados aí, tudo isso
desaparecia a cada vez que o utilizador fechasse o FitGest.

A SOLUÇÃO: distinguir dois tipos de ficheiro.

1. RECURSOS (só leitura, vêm empacotados com o programa):
   ex: o logo do FitGest, a chave pública de licença.
   -> usam pasta_recursos(), que aponta para dentro do .exe quando
      empacotado (nunca precisam de sobreviver a um reinício).

2. DADOS (o programa tem de conseguir escrever, e têm de sobreviver
   entre execuções):
   ex: fitgest.db, faturas emitidas, relatórios exportados, o logo que o
   admin carrega em Configurações, o próprio ficheiro licenca.key.
   -> usam pasta_dados(), que aponta SEMPRE para a pasta onde está o
      .exe (nunca para a pasta temporária), para nada se perder.
"""

import sys
from pathlib import Path


def pasta_recursos() -> Path:
    """Pasta de ficheiros só de leitura, empacotados com o programa."""
    if getattr(sys, "frozen", False):
        # PyInstaller --onefile extrai os recursos para uma pasta temporária
        # indicada em sys._MEIPASS. Em --onedir, costuma ser a própria pasta do .exe.
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


def pasta_dados() -> Path:
    """Pasta de ficheiros que têm de persistir entre execuções do programa."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent
