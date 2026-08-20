import os
import sys

from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtGui import QIcon

from database.db import init_db
from database.usuarios import existe_algum_usuario
from config.empresa import setup_concluido, obter_configuracao
from licensing.ativacao import verificar_ativacao, dias_restantes_licenca

from ui.theme import aplicar_tema_app
from ui.branding import FITGEST_ICON_PATH
from ui.ativacao_window import AtivacaoWindow
from ui.login_window import LoginWindow
from ui.admin_setup_window import AdminSetupWindow
from ui.setup_wizard import SetupWizardWindow
from ui.main_window import MainWindow


class FitGestApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.janela_atual = None
        # Ícone da app a nível global — todas as janelas herdam automaticamente
        # (barra de título, barra de tarefas do Windows, alt-tab, etc.)
        if FITGEST_ICON_PATH.exists():
            self.app.setWindowIcon(QIcon(str(FITGEST_ICON_PATH)))
        init_db()
        self._aplicar_tema_atual()

    def _aplicar_tema_atual(self):
        """Aplica o tema (cor + claro/escuro) guardado, a nível de toda a aplicação."""
        config = obter_configuracao()
        aplicar_tema_app(
            self.app,
            config.get("cor_destaque", "#2F5FEA"),
            config.get("tema", "claro"),
        )

    def iniciar(self):
        modo_dev = os.environ.get("FITGEST_DEV") == "1"

        if modo_dev:
            # Atalho só para desenvolvimento: pula a verificação de licença
            # para poderes testar a interface sem gerar licenca.key toda hora.
            # NUNCA deixar isto ativo ao empacotar o .exe para o cliente.
            print("⚠️  A correr em MODO DEV — verificação de licença desativada.")
            self._continuar_apos_licenca()
        else:
            self._verificar_licenca()

        sys.exit(self.app.exec())

    def _verificar_licenca(self):
        resultado = verificar_ativacao()
        if resultado.valida:
            self._continuar_apos_licenca()
        else:
            self.janela_atual = AtivacaoWindow(on_success=self._continuar_apos_licenca)
            self.janela_atual.show()

    def _continuar_apos_licenca(self):
        if self.janela_atual:
            self.janela_atual.close()
        if not existe_algum_usuario():
            self._mostrar_admin_setup()
        elif not setup_concluido():
            self._mostrar_setup_wizard()
        else:
            self._mostrar_login()

    def _mostrar_admin_setup(self):
        self.janela_atual = AdminSetupWindow(on_success=self._mostrar_setup_wizard)
        self.janela_atual.show()

    def _mostrar_setup_wizard(self):
        if self.janela_atual:
            self.janela_atual.close()
        self.janela_atual = SetupWizardWindow(on_success=self._mostrar_login)
        self.janela_atual.show()

    def _mostrar_login(self):
        if self.janela_atual:
            self.janela_atual.close()
        self._aplicar_tema_atual()
        config = obter_configuracao()
        self.janela_atual = LoginWindow(
            on_success=self._mostrar_main_window,
            cor_destaque=config.get("cor_destaque", "#2F5FEA"),
            tema=config.get("tema", "claro"),
        )
        self.janela_atual.show()

    def _mostrar_main_window(self, usuario: dict):
        self.janela_atual.close()
        self.janela_atual = MainWindow(usuario)
        self.janela_atual.show()
        self._avisar_se_licenca_a_expirar()

    def _avisar_se_licenca_a_expirar(self):
        dias = dias_restantes_licenca()
        if dias is not None and dias <= 15:
            if dias >= 0:
                mensagem = f"A tua licença do FitGest expira em {dias} dia(s)."
            else:
                mensagem = "A tua licença do FitGest já devia ter expirado."
            QMessageBox.warning(
                self.janela_atual, "Licença a expirar",
                f"{mensagem}\n\nContacta o suporte para renovares e evitares "
                "interrupções no acesso ao sistema."
            )


if __name__ == "__main__":
    FitGestApp().iniciar()
