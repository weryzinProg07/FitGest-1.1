import shutil
import uuid
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QDialog,
    QFormLayout, QComboBox, QDateEdit, QFileDialog, QDoubleSpinBox, QCheckBox,
    QFrame
)
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor, QPixmap

from database import alunos as db_alunos
from database import pagamentos as db_pagamentos
from database.planos import listar_planos
from config.caminhos import pasta_dados
from config.permissoes import pode_excluir_registros
from ui.aluno_detalhe_dialog import AlunoDetalheDialog

CORES_ESTADO_LINHA = {
    "ativo": None,  # cor normal, sem destaque
    "a_expirar": "#F39C12",
    "expirado": "#E74C3C",
    "sem_info": None,
}

PASTA_FOTOS = pasta_dados() / "assets" / "fotos_alunos"


def copiar_foto_para_pasta_dados(caminho_original: str) -> str:
    """Copia a foto escolhida para a pasta de dados com um nome único."""
    PASTA_FOTOS.mkdir(parents=True, exist_ok=True)
    extensao = Path(caminho_original).suffix
    destino = PASTA_FOTOS / f"{uuid.uuid4().hex}{extensao}"
    shutil.copy(caminho_original, destino)
    return str(destino)


class DialogoAluno(QDialog):
    """Formulário para criar ou editar um aluno."""

    def __init__(self, parent=None, aluno: dict = None):
        super().__init__(parent)
        self.aluno = aluno
        self.foto_selecionada = None  # caminho original escolhido, ainda não copiado
        self.setWindowTitle("Editar aluno" if aluno else "Novo aluno")
        self.setMinimumWidth(340)
        self._build_ui()

    def _build_ui(self):
        layout = QFormLayout()

        self._planos = listar_planos(apenas_ativos=True)

        # ---------- Foto (opcional) ----------
        foto_row = QHBoxLayout()
        self.foto_preview = QLabel()
        self.foto_preview.setFixedSize(56, 56)
        self.foto_preview.setStyleSheet("border-radius: 28px; background-color: #F4F6FB;")
        self.foto_preview.setAlignment(Qt.AlignCenter)
        self._atualizar_preview_foto(self.aluno.get("foto_path") if self.aluno else None)
        foto_row.addWidget(self.foto_preview)

        foto_btn = QPushButton("Escolher foto (opcional)")
        foto_btn.setObjectName("botaoSecundario")
        foto_btn.clicked.connect(self._escolher_foto)
        foto_row.addWidget(foto_btn)
        foto_row.addStretch()
        layout.addRow(foto_row)

        self.nome_input = QLineEdit(self.aluno["nome"] if self.aluno else "")
        layout.addRow("Nome", self.nome_input)

        self.telefone_input = QLineEdit(self.aluno["telefone"] if self.aluno else "")
        layout.addRow("Telefone", self.telefone_input)

        self.email_input = QLineEdit(self.aluno["email"] if self.aluno else "")
        layout.addRow("Email", self.email_input)

        # Lista de seleção normal — antes estava "editável" e virava uma
        # caixa de texto em vez de abrir a lista de planos existentes.
        self.plano_combo = QComboBox()
        for p in self._planos:
            self.plano_combo.addItem(p["nome"], p)  # guarda o plano inteiro (preço, duração)
        if self.aluno and self.aluno.get("plano"):
            indice = self.plano_combo.findText(self.aluno["plano"])
            if indice == -1:
                # Plano antigo/renomeado que já não existe no catálogo —
                # mantemos o texto para não perder a informação do aluno.
                self.plano_combo.addItem(self.aluno["plano"], None)
                indice = self.plano_combo.count() - 1
            self.plano_combo.setCurrentIndex(indice)
        layout.addRow("Plano", self.plano_combo)

        if self.aluno:
            aviso_plano = QLabel(
                "Se mudares o plano aqui, o prazo de acesso é recalculado com a "
                "duração do novo plano (a partir da data de início abaixo). Para "
                "registar um pagamento novo, usa 'Atualizar plano' na ficha do aluno."
            )
            aviso_plano.setWordWrap(True)
            aviso_plano.setStyleSheet("color: #9AA3B5; font-size: 10px;")
            layout.addRow(aviso_plano)

        self.data_inicio_input = QDateEdit()
        self.data_inicio_input.setCalendarPopup(True)
        if self.aluno and self.aluno.get("data_inicio"):
            # data_inicio é guardada como "yyyy-MM-dd HH:mm"; usamos só a parte da data aqui.
            parte_data = self.aluno["data_inicio"].split(" ")[0]
            self.data_inicio_input.setDate(QDate.fromString(parte_data, "yyyy-MM-dd"))
        else:
            self.data_inicio_input.setDate(QDate.currentDate())
        layout.addRow("Início", self.data_inicio_input)

        # ---------- Pagamento inicial (só ao criar um aluno novo) ----------
        # Antes, cadastrar o aluno nunca dava acesso — só o pagamento dava,
        # o que obrigava a ir depois à aba Pagamentos e deixava o aluno
        # "sem acesso" logo após criado, mesmo escolhendo um plano de verdade.
        # Agora dá para já registar esse primeiro pagamento aqui mesmo.
        self.pago_checkbox = None
        if not self.aluno:
            separador = QFrame()
            separador.setFrameShape(QFrame.HLine)
            separador.setStyleSheet("color: #E4E7EF;")
            layout.addRow(separador)

            self.pago_checkbox = QCheckBox("Já pagou — registar pagamento e ativar acesso agora")
            self.pago_checkbox.setChecked(True)
            self.pago_checkbox.toggled.connect(self._alternar_campos_pagamento)
            layout.addRow(self.pago_checkbox)

            self.valor_input = QDoubleSpinBox()
            self.valor_input.setRange(0, 10_000_000)
            self.valor_input.setSuffix(" Kz")
            self.valor_input.setDecimals(2)
            layout.addRow("Valor pago", self.valor_input)

            self.forma_combo = QComboBox()
            self.forma_combo.addItems(["Numerário", "Transferência", "Multicaixa", "TPA"])
            layout.addRow("Forma de pagamento", self.forma_combo)

            self.plano_combo.currentIndexChanged.connect(self._preencher_valor_do_plano)
            self._preencher_valor_do_plano()

            aviso = QLabel(
                "Se desmarcares, o aluno fica cadastrado sem acesso até "
                "registares o pagamento depois (aba Pagamentos ou na ficha dele). "
                "Planos de 0 dias (só inscrição) nunca dão acesso, mesmo pagos."
            )
            aviso.setWordWrap(True)
            aviso.setStyleSheet("color: #9AA3B5; font-size: 10px;")
            layout.addRow(aviso)

        botoes = QHBoxLayout()
        salvar_btn = QPushButton("Salvar")
        salvar_btn.setObjectName("botaoPrimario")
        salvar_btn.clicked.connect(self.accept)
        cancelar_btn = QPushButton("Cancelar")
        cancelar_btn.setObjectName("botaoSecundario")
        cancelar_btn.clicked.connect(self.reject)
        botoes.addWidget(cancelar_btn)
        botoes.addWidget(salvar_btn)
        layout.addRow(botoes)

        self.setLayout(layout)

    def _atualizar_preview_foto(self, caminho):
        if caminho and Path(caminho).exists():
            pixmap = QPixmap(caminho).scaled(56, 56, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            self.foto_preview.setPixmap(pixmap)
        else:
            self.foto_preview.setText("Sem\nfoto")
            self.foto_preview.setStyleSheet(
                "border-radius: 28px; background-color: #F4F6FB; color: #9AA3B5; font-size: 9px;"
            )

    def _escolher_foto(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Escolher foto do aluno", "", "Imagens (*.png *.jpg *.jpeg)"
        )
        if caminho:
            self.foto_selecionada = caminho
            self._atualizar_preview_foto(caminho)

    def _alternar_campos_pagamento(self, marcado: bool):
        self.valor_input.setEnabled(marcado)
        self.forma_combo.setEnabled(marcado)

    def _preencher_valor_do_plano(self):
        plano_info = self.plano_combo.currentData()
        if plano_info:
            self.valor_input.setValue(plano_info["preco"])

    def dados(self) -> dict:
        dados = {
            "nome": self.nome_input.text().strip(),
            "telefone": self.telefone_input.text().strip(),
            "email": self.email_input.text().strip(),
            "plano": self.plano_combo.currentText().strip(),
            "data_inicio": self.data_inicio_input.date().toString("yyyy-MM-dd"),
        }
        if self.pago_checkbox is not None:
            dados["registar_pagamento"] = self.pago_checkbox.isChecked()
            dados["valor"] = self.valor_input.value()
            dados["forma_pagamento"] = self.forma_combo.currentText()
        return dados


class AlunosPage(QWidget):
    def __init__(self, usuario_logado: dict = None):
        super().__init__()
        self.usuario_logado = usuario_logado or {"id": None, "nome": "Sistema", "role": "funcionario"}
        self._build_ui()
        self._recarregar()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(14)

        topo = QHBoxLayout()
        titulo = QLabel("Alunos")
        titulo.setObjectName("tituloPagina")
        topo.addWidget(titulo)
        topo.addStretch()

        self.busca_input = QLineEdit()
        self.busca_input.setPlaceholderText("Pesquisar por nome, telefone ou email...")
        self.busca_input.setFixedWidth(260)
        self.busca_input.textChanged.connect(self._recarregar)
        topo.addWidget(self.busca_input)

        novo_btn = QPushButton("+ Novo aluno")
        novo_btn.setObjectName("botaoPrimario")
        novo_btn.clicked.connect(self._novo_aluno)
        topo.addWidget(novo_btn)

        layout.addLayout(topo)

        dica = QLabel("Clica num aluno para abrir a ficha completa (prazo, histórico, pagamento rápido).")
        dica.setStyleSheet("color: #9AA3B5; font-size: 11px;")
        layout.addWidget(dica)

        self.tabela = QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(
            ["Nome", "Telefone", "Plano", "Termina em", "Dias", "Estado"]
        )
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabela.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabela.cellClicked.connect(self._abrir_ficha)
        layout.addWidget(self.tabela)

        rodape = QHBoxLayout()
        rodape.addStretch()
        self.editar_btn = QPushButton("Editar")
        self.editar_btn.setObjectName("botaoSecundario")
        self.editar_btn.clicked.connect(self._editar_selecionado)
        self.toggle_btn = QPushButton("Ativar/Desativar")
        self.toggle_btn.setObjectName("botaoSecundario")
        self.toggle_btn.clicked.connect(self._alternar_ativo)
        rodape.addWidget(self.editar_btn)
        rodape.addWidget(self.toggle_btn)

        if pode_excluir_registros(self.usuario_logado.get("role")):
            self.excluir_btn = QPushButton("Excluir")
            self.excluir_btn.setObjectName("botaoSecundario")
            self.excluir_btn.setStyleSheet("color: #E74C3C;")
            self.excluir_btn.clicked.connect(self._excluir_selecionado)
            rodape.addWidget(self.excluir_btn)

        layout.addLayout(rodape)

        self.setLayout(layout)

    def _recarregar(self):
        lista = db_alunos.listar_alunos(termo_busca=self.busca_input.text().strip())
        self.tabela.setRowCount(0)
        for aluno in lista:
            situacao = db_alunos.calcular_situacao_acesso(aluno.get("data_fim"))

            row = self.tabela.rowCount()
            self.tabela.insertRow(row)
            self.tabela.setItem(row, 0, QTableWidgetItem(aluno["nome"]))
            self.tabela.setItem(row, 1, QTableWidgetItem(aluno["telefone"] or ""))
            self.tabela.setItem(row, 2, QTableWidgetItem(aluno["plano"] or ""))

            if situacao["data_fim"]:
                texto_fim = situacao["data_fim"].strftime("%d/%m/%Y %H:%M")
                dias = situacao["dias_restantes"]
                texto_dias = f"{dias}" if situacao["estado"] != "expirado" else f"-{abs(dias)}"
            else:
                texto_fim, texto_dias = "—", "—"

            self.tabela.setItem(row, 3, QTableWidgetItem(texto_fim))
            item_dias = QTableWidgetItem(texto_dias)
            self.tabela.setItem(row, 4, item_dias)

            estado = "Ativo" if aluno["ativo"] else "Inativo"
            self.tabela.setItem(row, 5, QTableWidgetItem(estado))
            self.tabela.item(row, 0).setData(Qt.UserRole, aluno["id"])

            # Destaque visual discreto quando o prazo está a acabar ou já passou
            cor_hex = CORES_ESTADO_LINHA.get(situacao["estado"])
            if cor_hex:
                cor = QColor(cor_hex)
                for col in (3, 4):
                    self.tabela.item(row, col).setForeground(cor)

    def atualizar_dados(self):
        """Chamado automaticamente sempre que esta aba volta a ficar visível."""
        self._recarregar()

    def _linha_selecionada_id(self):
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas:
            QMessageBox.information(self, "Seleciona um aluno", "Clica numa linha da tabela primeiro.")
            return None
        return self.tabela.item(linhas[0].row(), 0).data(Qt.UserRole)

    def _novo_aluno(self):
        dialogo = DialogoAluno(self)
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            if not dados["nome"]:
                QMessageBox.warning(self, "Atenção", "O nome é obrigatório.")
                return

            registar_pagamento = dados.pop("registar_pagamento", False)
            valor = dados.pop("valor", 0)
            forma_pagamento = dados.pop("forma_pagamento", "")

            foto_path = copiar_foto_para_pasta_dados(dialogo.foto_selecionada) if dialogo.foto_selecionada else None
            aluno_id = db_alunos.criar_aluno(**dados, foto_path=foto_path)

            # O pagamento (se marcado) é quem realmente concede o acesso —
            # usa a duração do plano escolhido (0 dias para planos de
            # inscrição, que continuam sem dar acesso mesmo pagos).
            if registar_pagamento:
                db_pagamentos.registar_pagamento(
                    aluno_id=aluno_id, valor=valor, plano=dados["plano"],
                    forma_pagamento=forma_pagamento, status="pago",
                    data_pagamento=dados["data_inicio"],
                    registado_por=self.usuario_logado.get("id"),
                )

            self._recarregar()

    def _editar_selecionado(self, *_):
        aluno_id = self._linha_selecionada_id()
        if aluno_id is None:
            return
        self._abrir_edicao(aluno_id)

    def _abrir_edicao(self, aluno_id: int):
        aluno = db_alunos.obter_aluno(aluno_id)
        dialogo = DialogoAluno(self, aluno=aluno)
        if dialogo.exec() == QDialog.Accepted:
            dados = dialogo.dados()
            foto_path = copiar_foto_para_pasta_dados(dialogo.foto_selecionada) if dialogo.foto_selecionada else None
            db_alunos.atualizar_aluno(
                aluno_id, dados["nome"], dados["telefone"], dados["email"], dados["plano"],
                data_inicio=dados["data_inicio"],
                foto_path=foto_path, manter_foto_atual=(foto_path is None),
            )
            self._recarregar()

    def _alternar_ativo(self):
        aluno_id = self._linha_selecionada_id()
        if aluno_id is None:
            return
        self._alternar_ativo_id(aluno_id)
        self._recarregar()

    def _alternar_ativo_id(self, aluno_id: int):
        aluno = db_alunos.obter_aluno(aluno_id)
        db_alunos.definir_ativo(aluno_id, not aluno["ativo"])

    def _excluir_selecionado(self):
        aluno_id = self._linha_selecionada_id()
        if aluno_id is None:
            return
        aluno = db_alunos.obter_aluno(aluno_id)
        resposta = QMessageBox.question(
            self, "Confirmar exclusão",
            f"Apagar {aluno['nome']} definitivamente? Isto também apaga o histórico "
            "de pagamentos dele. Esta ação não pode ser desfeita.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resposta == QMessageBox.Yes:
            db_alunos.excluir_aluno(aluno_id)
            self._recarregar()

    def _abrir_ficha(self, row: int, _coluna: int):
        aluno_id = self.tabela.item(row, 0).data(Qt.UserRole)
        dialogo = AlunoDetalheDialog(aluno_id, usuario_logado=self.usuario_logado, parent=self)
        dialogo.exec()
        self._recarregar()  # o pagamento rápido/edição feitos na ficha podem ter mudado algo
