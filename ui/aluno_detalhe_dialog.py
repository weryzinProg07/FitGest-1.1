from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

from database.alunos import obter_aluno, calcular_situacao_acesso
from database.pagamentos import pagamentos_do_aluno, registar_pagamento
from config.moeda import format_kz

CORES_ESTADO = {
    "ativo": ("#2ECC71", "Ativo"),
    "a_expirar": ("#F39C12", "A expirar"),
    "expirado": ("#E74C3C", "Expirado"),
    "sem_info": ("#9AA3B5", "Sem informação de plano"),
}


class AlunoDetalheDialog(QDialog):
    """
    Ficha do aluno — mesmo tamanho da janela de login (380x480), pra manter
    a identidade visual consistente. Mostra foto, início/fim de acesso,
    dias restantes, e permite editar, ativar/desativar ou registar um
    pagamento sem sair daqui.
    """

    def __init__(self, aluno_id: int, usuario_logado: dict, parent=None):
        super().__init__(parent)
        self.aluno_id = aluno_id
        self.usuario_logado = usuario_logado
        self.setWindowTitle("Ficha do aluno")
        self.setFixedSize(380, 480)
        self._build_ui()

    def _limpar_layout_atual(self):
        layout_antigo = self.layout()
        if layout_antigo:
            while layout_antigo.count():
                item = layout_antigo.takeAt(0)
                w = item.widget()
                if w:
                    w.deleteLater()
            from PySide6.QtWidgets import QWidget as _QWidget
            _QWidget().setLayout(layout_antigo)  # "desengata" o layout antigo desta widget

    def _build_ui(self):
        self._limpar_layout_atual()

        aluno = obter_aluno(self.aluno_id)
        if not aluno:
            self.reject()
            return

        situacao = calcular_situacao_acesso(aluno.get("data_fim"))
        cor_hex, rotulo_estado = CORES_ESTADO[situacao["estado"]]

        layout = QVBoxLayout()
        layout.setContentsMargins(30, 24, 30, 24)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignTop)

        # ---------- Foto + nome ----------
        cabecalho_row = QHBoxLayout()

        foto_label = QLabel()
        foto_label.setFixedSize(56, 56)
        foto_path = aluno.get("foto_path")
        if foto_path and Path(foto_path).exists():
            pixmap = QPixmap(foto_path).scaled(56, 56, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            foto_label.setPixmap(pixmap)
            foto_label.setStyleSheet("border-radius: 28px;")
        else:
            foto_label.setText("Sem\nfoto")
            foto_label.setAlignment(Qt.AlignCenter)
            foto_label.setStyleSheet(
                "border-radius: 28px; background-color: #F4F6FB; color: #9AA3B5; font-size: 9px;"
            )
        cabecalho_row.addWidget(foto_label)

        nome_contacto_col = QVBoxLayout()
        nome_label = QLabel(aluno["nome"])
        nome_label.setStyleSheet("font-size: 18px; font-weight: 700;")
        nome_label.setWordWrap(True)
        nome_contacto_col.addWidget(nome_label)

        contacto_partes = [p for p in [aluno.get("telefone"), aluno.get("email")] if p]
        if contacto_partes:
            contacto_label = QLabel(" · ".join(contacto_partes))
            contacto_label.setStyleSheet("color: #5B6478; font-size: 11px;")
            contacto_label.setWordWrap(True)
            nome_contacto_col.addWidget(contacto_label)

        cabecalho_row.addLayout(nome_contacto_col, stretch=1)
        layout.addLayout(cabecalho_row)

        layout.addSpacing(4)

        # ---------- Cartão de situação de acesso ----------
        cartao = QFrame()
        cartao.setObjectName("card")
        cartao_layout = QVBoxLayout()
        cartao_layout.setContentsMargins(16, 14, 16, 14)
        cartao_layout.setSpacing(4)

        estado_row = QHBoxLayout()
        bolinha = QLabel("●")
        bolinha.setStyleSheet(f"color: {cor_hex}; font-size: 14px;")
        estado_texto = QLabel(rotulo_estado)
        estado_texto.setStyleSheet(f"color: {cor_hex}; font-weight: 700; font-size: 13px;")
        estado_row.addWidget(bolinha)
        estado_row.addWidget(estado_texto)
        estado_row.addStretch()
        if not aluno["ativo"]:
            inativo_label = QLabel("(Inativo)")
            inativo_label.setStyleSheet("color: #9AA3B5; font-size: 11px;")
            estado_row.addWidget(inativo_label)
        cartao_layout.addLayout(estado_row)

        plano_label = QLabel(f"Plano: {aluno.get('plano') or '—'}")
        plano_label.setStyleSheet("color: #14213D; font-size: 12px;")
        cartao_layout.addWidget(plano_label)

        inicio_texto = aluno.get("data_inicio") or "—"
        cartao_layout.addWidget(self._linha_pequena(f"Início do acesso: {inicio_texto}"))

        if situacao["data_fim"]:
            fim_texto = situacao["data_fim"].strftime("%d/%m/%Y às %H:%M")
            cartao_layout.addWidget(self._linha_pequena(f"Termina em: {fim_texto}"))

            dias = situacao["dias_restantes"]
            if situacao["estado"] == "expirado":
                texto_dias = f"Vencido há {abs(dias)} dia(s)"
            else:
                texto_dias = f"{dias} dia(s) restante(s)"
            dias_label = QLabel(texto_dias)
            dias_label.setStyleSheet(f"color: {cor_hex}; font-weight: 600; font-size: 12px;")
            cartao_layout.addWidget(dias_label)
        else:
            cartao_layout.addWidget(self._linha_pequena(
                "Ainda sem pagamento registado — sem acesso ativo."
            ))

        cartao.setLayout(cartao_layout)
        layout.addWidget(cartao)

        # ---------- Botões de ação ----------
        acoes_row = QHBoxLayout()
        pagamento_btn = QPushButton("Atualizar plano")
        pagamento_btn.setObjectName("botaoPrimario")
        pagamento_btn.clicked.connect(self._registar_pagamento_rapido)
        acoes_row.addWidget(pagamento_btn)

        passe_btn = QPushButton("Ver Passe")
        passe_btn.setObjectName("botaoSecundario")
        passe_btn.clicked.connect(self._ver_passe)
        acoes_row.addWidget(passe_btn)
        layout.addLayout(acoes_row)

        acoes_row2 = QHBoxLayout()
        editar_btn = QPushButton("Editar")
        editar_btn.setObjectName("botaoSecundario")
        editar_btn.clicked.connect(self._editar_aluno)
        acoes_row2.addWidget(editar_btn)

        toggle_btn = QPushButton("Desativar" if aluno["ativo"] else "Ativar")
        toggle_btn.setObjectName("botaoSecundario")
        toggle_btn.clicked.connect(self._alternar_ativo)
        acoes_row2.addWidget(toggle_btn)
        layout.addLayout(acoes_row2)

        # ---------- Histórico recente ----------
        historico_label = QLabel("Últimos pagamentos")
        historico_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #5B6478; margin-top: 6px;")
        layout.addWidget(historico_label)

        tabela = QTableWidget(0, 3)
        tabela.setHorizontalHeaderLabels(["Valor", "Data", "Estado"])
        tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        tabela.verticalHeader().setVisible(False)
        for p in pagamentos_do_aluno(self.aluno_id, limite=5):
            row = tabela.rowCount()
            tabela.insertRow(row)
            tabela.setItem(row, 0, QTableWidgetItem(format_kz(p["valor"])))
            tabela.setItem(row, 1, QTableWidgetItem(p["data_pagamento"] or ""))
            estado_pg = "Pago" if p["status"] == "pago" else "Pendente"
            tabela.setItem(row, 2, QTableWidgetItem(estado_pg))
        layout.addWidget(tabela, stretch=1)

        fechar_btn = QPushButton("Fechar")
        fechar_btn.setObjectName("botaoSecundario")
        fechar_btn.clicked.connect(self.accept)
        layout.addWidget(fechar_btn)

        self.setLayout(layout)

    def _linha_pequena(self, texto: str) -> QLabel:
        label = QLabel(texto)
        label.setStyleSheet("color: #5B6478; font-size: 11px;")
        label.setWordWrap(True)
        return label

    def _ver_passe(self):
        from reports.passe import gerar_passe, nome_sugerido_ficheiro
        from ui.passe_preview_dialog import DialogoPreviewPasse

        try:
            caminho_pdf = gerar_passe(self.aluno_id)
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível gerar o passe: {e}")
            return

        nome_sugerido = nome_sugerido_ficheiro(self.aluno_id)
        dialogo = DialogoPreviewPasse(caminho_pdf, nome_sugerido, parent=self)
        dialogo.exec()

    def _registar_pagamento_rapido(self):
        # Import local evita import circular entre as páginas
        from ui.pagamentos_page import DialogoPagamento

        dialogo = DialogoPagamento(self, aluno_id_fixo=self.aluno_id, titulo_customizado="Atualizar plano")
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            registar_pagamento(
                aluno_id=dados["aluno_id"], valor=dados["valor"], plano=dados["plano"],
                forma_pagamento=dados["forma_pagamento"], status=dados["status"],
                data_pagamento=dados["data_pagamento"], registado_por=self.usuario_logado["id"],
            )
            QMessageBox.information(self, "Pagamento registado", "Pagamento registado com sucesso.")
            # Fecha a ficha em vez de ficar aberta com o botão pronto a clicar
            # de novo por engano — a lista de Alunos já se atualiza sozinha.
            self.accept()

    def _editar_aluno(self):
        from ui.alunos_page import DialogoAluno, copiar_foto_para_pasta_dados
        from database.alunos import atualizar_aluno

        aluno = obter_aluno(self.aluno_id)
        dialogo = DialogoAluno(self, aluno=aluno)
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            foto_path = copiar_foto_para_pasta_dados(dialogo.foto_selecionada) if dialogo.foto_selecionada else None
            atualizar_aluno(
                self.aluno_id, dados["nome"], dados["telefone"], dados["email"], dados["plano"],
                data_inicio=dados["data_inicio"],
                foto_path=foto_path, manter_foto_atual=(foto_path is None),
            )
            self._build_ui()  # atualiza a ficha na hora com os novos dados

    def _alternar_ativo(self):
        from database.alunos import definir_ativo

        aluno = obter_aluno(self.aluno_id)
        definir_ativo(self.aluno_id, not aluno["ativo"])
        self._build_ui()
