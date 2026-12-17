import os
try:
    from tkcalendar import DateEntry
    TEM_TKCALENDAR = True
except Exception:
    TEM_TKCALENDAR = False
try:
    from PIL import Image, ImageTk
    TEM_PIL = True
except Exception:
    TEM_PIL = False
import subprocess
import sys
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from backend_auth import (
    BancoDadosDental,
    LoginRequest,
    RoleEnum,
    UserCreate,
    UserOut,
)

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
    TEM_REPORTLAB = True
except ImportError:
    TEM_REPORTLAB = False


class GeradorPDFOdonto:
    @staticmethod
    def gerar_documento(caminho_arquivo, tipo_doc, paciente, itens_dentes, forma_pagamento="", observacoes="", moeda="MT"):
        doc = SimpleDocTemplate(
            caminho_arquivo,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
        )
        styles = getSampleStyleSheet()
        elementos = []

        if os.path.exists("logo.png"):
            try:
                elementos.append(RLImage("logo.png", width=30 * mm, height=30 * mm))
                elementos.append(Spacer(1, 6))
            except Exception:
                pass

        estilo_titulo_clinica = ParagraphStyle(
            "ClinicaTitulo",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=colors.HexColor("#1E3A5F"),
            spaceAfter=2,
        )
        estilo_sub = ParagraphStyle(
            "ClinicaSub",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#555555"),
            spaceAfter=12,
        )
        estilo_tipo = ParagraphStyle(
            "TipoDoc",
            parent=styles["Heading2"],
            fontSize=13,
            textColor=colors.white,
            backColor=colors.HexColor("#1E3A5F") if "ORÇAMENTO" in tipo_doc else colors.HexColor("#198754"),
            alignment=1,
            spaceBefore=6,
            spaceAfter=12,
            borderPadding=6,
        )

        elementos.append(Paragraph("🦷 CLÍNICA ODONTOLÓGICA SORRISO SEGURO", estilo_titulo_clinica))
        elementos.append(Paragraph("Atendimento Clínico, Estética e Reabilitação Oral • Documento Oficial", estilo_sub))
        elementos.append(Paragraph(f"<b>{tipo_doc}</b>", estilo_tipo))

        data_emissao = datetime.now().strftime("%d/%m/%Y às %H:%M")
        num_doc = f"DOC-{datetime.now().strftime('%Y%m%d%H%M')}"

        dados_cabecalho = [
            [f"Nº Documento: {num_doc}", f"Data de Emissão: {data_emissao}"],
            [f"Paciente: {paciente[2]} ({paciente[1]})", f"Telefone: {paciente[3] or 'Não informado'}"],
            [f"Data Nasc.: {paciente[4] or '-'}", f"Alergias/Obs.: {paciente[5] or 'Nenhuma relatada'}"],
        ]
        tabela_pac = Table(dados_cabecalho, colWidths=[105 * mm, 69 * mm])
        tabela_pac.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F6F9")),
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CCCCCC")),
            ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E0E0E0")),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        elementos.append(tabela_pac)
        elementos.append(Spacer(1, 14))

        linhas_tabela = [["Dente (FDI)", "Condição Clínica", "Procedimento / Descrição", f"Valor ({moeda})"]]
        total = 0.0

        for item in itens_dentes:
            val = float(item.get("valor", 0.0))
            total += val
            linhas_tabela.append([
                str(item["dente"]),
                item["status"],
                item["procedimento"] or "Avaliação / Procedimento clínico",
                f"{val:,.2f}",
            ])

        linhas_tabela.append(["", "", "TOTAL GERAL", f"{total:,.2f} {moeda}"])

        tabela_itens = Table(linhas_tabela, colWidths=[24 * mm, 42 * mm, 76 * mm, 32 * mm])
        tabela_itens.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9.5),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("ALIGN", (3, 0), (3, -1), "RIGHT"),
            ("FONTNAME", (0, 1), (-1, -2), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -2), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F9FAFB")]),
            ("GRID", (0, 0), (-1, -2), 0.4, colors.HexColor("#D0D7DE")),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E9ECEF")),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, -1), (-1, -1), 10),
            ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#1E3A5F")),
            ("BOX", (0, -1), (-1, -1), 0.6, colors.HexColor("#1E3A5F")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        elementos.append(tabela_itens)
        elementos.append(Spacer(1, 14))

        if "RECIBO" in tipo_doc:
            texto_extra = (
                f"<b>Forma de Pagamento:</b> {forma_pagamento or 'Numerário / Transferência'}<br/>"
                f"Declaramos ter recebido de <b>{paciente[2]}</b> a importância total de "
                f"<b>{total:,.2f} {moeda}</b> referente aos serviços odontológicos discriminados acima."
            )
        else:
            texto_extra = (
                f"<b>Condições / Forma de Pagamento Prevista:</b> {forma_pagamento or 'A combinar'}<br/>"
                f"<i>Este orçamento tem validade de 15 dias a contar da data de emissão.</i>"
            )

        if observacoes:
            texto_extra += f"<br/><br/><b>Observações Clínicas:</b> {observacoes}"

        elementos.append(Paragraph(texto_extra, ParagraphStyle("Extra", parent=styles["Normal"], fontSize=9.5, leading=14)))
        elementos.append(Spacer(1, 28))

        assinaturas = [
            ["_________________________________________", "_________________________________________"],
            ["Assinatura do Cirurgião-Dentista / Clínica", "Assinatura do Paciente / Responsável"],
        ]
        tabela_ass = Table(assinaturas, colWidths=[87 * mm, 87 * mm])
        tabela_ass.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#444444")),
        ]))
        elementos.append(tabela_ass)

        doc.build(elementos)


class TelaClinicaDental(tk.Frame):
    CORES_STATUS = {
        "Saudável": "#FFFFFF",
        "Cárie": "#FF6B6B",
        "Restaurado": "#4D96FF",
        "Canal (Endodontia)": "#FFD93D",
        "Extração Indicada": "#FF922B",
        "Ausente / Extraído": "#868E96",
        "Prótese / Implante": "#51CF66",
    }

    STATUS_CONSULTA = ["Agendado", "Confirmado", "Em Atendimento", "Concluído", "Faltou", "Cancelado"]

    IDIOMAS = {
        "pt": {
            "app_titulo": "Gestão Clínica Odontológica",
            "pacientes_odontograma": "Pacientes & Odontograma",
            "agenda": "Agenda de Consultas",
            "estoque": "Estoque de Materiais",
            "usuarios": "Usuários & Acessos",
            "auditoria": "Auditoria",
            "caixa": "Caixa / Pagamentos",
            "preco_lista": "Lista de Preços",
            "language": "Idioma:",
            "procedimento": "Procedimento",
            "valor": "Valor",
            "saldo_pendente": "Saldo pendente",
            "total_orcado": "Total orçado",
            "total_pago": "Total pago",
            "metodo_pagamento": "Método de pagamento",
            "observacoes": "Observações",
            "confirmar_pagamento": "Confirmar pagamento",
            "registrar_pagamento": "Registrar pagamento",
            "numero_recibo": "Nº recibo",
            "data_hora": "Data/Hora",
            "tabela_precos": "Tabela de preços",
            "preco_procedimento": "Preço do procedimento",
            "descricao": "Descrição",
            "preco": "Preço",
            "moeda": "Moeda",
            "salvar_precos": "Salvar preços",
            "recebido_por": "Recebido por",
            "filtrar": "Filtrar",
            "ver_todas": "Ver todas",
            "filtro_data": "Filtrar por data:",
        },
        "en": {
            "app_titulo": "Dental Clinic Management",
            "pacientes_odontograma": "Patients & Chart",
            "agenda": "Appointments",
            "estoque": "Materials Stock",
            "usuarios": "Users & Access",
            "auditoria": "Audit",
            "caixa": "Cash / Payments",
            "preco_lista": "Price List",
            "language": "Language:",
            "procedimento": "Procedure",
            "valor": "Value",
            "saldo_pendente": "Pending balance",
            "total_orcado": "Total estimated",
            "total_pago": "Total paid",
            "metodo_pagamento": "Payment method",
            "observacoes": "Notes",
            "confirmar_pagamento": "Confirm payment",
            "registrar_pagamento": "Register payment",
            "numero_recibo": "Receipt no.",
            "data_hora": "Date/Time",
            "tabela_precos": "Price table",
            "preco_procedimento": "Procedure price",
            "descricao": "Description",
            "preco": "Price",
            "moeda": "Currency",
            "salvar_precos": "Save prices",
            "recebido_por": "Received by",
            "filtrar": "Filter",
            "ver_todas": "Show all",
            "filtro_data": "Filter by date:",
        },
        "es": {
            "app_titulo": "Gestión Clínica Odontológica",
            "pacientes_odontograma": "Pacientes & Odontograma",
            "agenda": "Agenda de Consultas",
            "estoque": "Stock de Materiales",
            "usuarios": "Usuarios & Accesos",
            "auditoria": "Auditoría",
            "caixa": "Caja / Pagos",
            "preco_lista": "Lista de Precios",
            "language": "Idioma:",
            "procedimento": "Procedimiento",
            "valor": "Valor",
            "saldo_pendente": "Saldo pendiente",
            "total_orcado": "Total estimado",
            "total_pago": "Total pagado",
            "metodo_pagamento": "Método de pago",
            "observacoes": "Observaciones",
            "confirmar_pagamento": "Confirmar pago",
            "registrar_pagamento": "Registrar pago",
            "numero_recibo": "Nº recibo",
            "data_hora": "Fecha/Hora",
            "tabela_precos": "Tabla de precios",
            "preco_procedimento": "Precio del procedimiento",
            "descricao": "Descripción",
            "preco": "Precio",
            "moeda": "Moneda",
            "salvar_precos": "Guardar precios",
            "recebido_por": "Recibido por",
            "filtrar": "Filtrar",
            "ver_todas": "Ver todas",
            "filtro_data": "Filtrar por fecha:",
        },
    }

    def _t(self, chave: str) -> str:
        return self.IDIOMAS.get(self.idioma, self.IDIOMAS["pt"]).get(chave, chave)

    def _mudar_idioma(self, event=None):
        novo = self.cmb_idioma.get()
        if novo in self.IDIOMAS and novo != self.idioma:
            self.idioma = novo
            try:
                self.db.salvar_config(self.idioma, self.moeda)
            except Exception:
                pass
            self.montar_interface_com_abas()
            self.aplicar_permissoes_perfil()
            self.carregar_lista_pacientes()
            self.carregar_consultas()
            self.carregar_estoque()
            self.carregar_precos()
            self.carregar_caixa()

    def _construir_aba_caixa(self):
        corpo = tk.Frame(self.aba_caixa, bg="#F4F6F9")
        corpo.pack(fill="both", expand=True, padx=6, pady=8)

        esq = tk.Frame(corpo, bg="white", bd=1, relief="solid", width=380)
        esq.pack(side="left", fill="y", padx=(0, 12))
        esq.pack_propagate(False)

        tk.Label(esq, text=self._t("registrar_pagamento"), font=("Segoe UI", 11, "bold"), bg="white", fg="#1E3A5F").pack(anchor="w", padx=15, pady=(12, 6))

        form = tk.Frame(esq, bg="white")
        form.pack(fill="x", padx=15)

        tk.Label(form, text=self._t("paciente") + " *:", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.cmb_caixa_paciente = ttk.Combobox(esq, state="readonly", font=("Segoe UI", 9))
        self.cmb_caixa_paciente.pack(fill="x", pady=(0, 6))
        self.cmb_caixa_paciente.bind("<<ComboboxSelected>>", lambda e: self.atualizar_caixa_saldo())

        tk.Label(form, text=self._t("procedimento") + ":", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.cmb_caixa_procedimento = ttk.Combobox(esq, state="readonly", font=("Segoe UI", 9))
        self.cmb_caixa_procedimento.pack(fill="x", pady=(0, 2))
        self.cmb_caixa_procedimento.bind("<<ComboboxSelected>>", self.preencher_precopropedimento)

        tk.Label(form, text=self._t("preco") + " (" + self.moeda + "):", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.ent_caixa_preco = tk.Entry(esq, font=("Segoe UI", 9))
        self.ent_caixa_preco.pack(fill="x", pady=(0, 6))

        tk.Label(form, text=self._t("saldo_pendente") + ":", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.lbl_caixa_saldo = tk.Label(esq, text=f"0.00 {self.moeda}", font=("Segoe UI", 10, "bold"), bg="white", fg="#DC3545")
        self.lbl_caixa_saldo.pack(anchor="w", pady=(0, 6))

        tk.Label(form, text=self._t("metodo_pagamento") + " *:", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.cmb_caixa_metodo = ttk.Combobox(esq, values=["Numerário", "e-Mola", "M-Pesa", "POS / Cartão", "Transferência Bancária"], state="readonly")
        self.cmb_caixa_metodo.set("Numerário")
        self.cmb_caixa_metodo.pack(fill="x", pady=(0, 6))

        tk.Label(form, text=self._t("observacoes") + ":", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.ent_caixa_obs = tk.Entry(esq, font=("Segoe UI", 9))
        self.ent_caixa_obs.pack(fill="x", pady=(0, 6))

        tk.Button(
            esq,
            text=self._t("confirmar_pagamento"),
            bg="#198754",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.confirmar_pagamento_caixa,
        ).pack(fill="x", padx=15, pady=12, ipady=4)

        tk.Label(esq, text=self._t("numero_recibo") + ":", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.lbl_caixa_recibo = tk.Label(esq, text="-", font=("Segoe UI", 10, "bold"), bg="white", fg="#1E3A5F")
        self.lbl_caixa_recibo.pack(anchor="w", pady=(0, 12))

        dir_frame = tk.Frame(corpo, bg="white", bd=1, relief="solid")
        dir_frame.pack(side="right", fill="both", expand=True)

        tk.Label(dir_frame, text="Pagamentos recentes", font=("Segoe UI", 11, "bold"), bg="#E9ECEF", fg="#333333", pady=10).pack(fill="x")

        cols = ("id", "data", "recibo", "valor", "metodo", "recebido_por")
        self.tree_pagamentos = ttk.Treeview(dir_frame, columns=cols, show="headings", height=12)
        self.tree_pagamentos.heading("id", text="ID")
        self.tree_pagamentos.heading("data", text=self._t("data_hora"))
        self.tree_pagamentos.heading("recibo", text=self._t("numero_recibo"))
        self.tree_pagamentos.heading("valor", text=self._t("valor"))
        self.tree_pagamentos.heading("metodo", text=self._t("metodo_pagamento"))
        self.tree_pagamentos.heading("recebido_por", text=self._t("recebido_por"))
        self.tree_pagamentos.pack(fill="both", expand=True, padx=12, pady=10)

        tk.Button(
            dir_frame,
            command=self.carregar_pagamentos_caixa,
        ).pack(fill="x", padx=12, pady=(0, 12))

    def carregar_pagamentos_caixa(self):
        if not hasattr(self, "tree_pagamentos"):
            return
        for item in self.tree_pagamentos.get_children():
            self.tree_pagamentos.delete(item)
        try:
            for r in self.db.listar_todos_pagamentos():
                self.tree_pagamentos.insert("", "end", iid=str(r[0]), values=(r[0], r[1], r[2], f"{float(r[3]):,.2f} {self.moeda}", r[4], r[6]))
        except Exception:
            pass

    def carregar_caixa(self):
        if hasattr(self, "cmb_caixa_paciente"):
            pacientes = self.db.listar_pacientes("")
            self.cmb_caixa_paciente["values"] = [f"{p[1]} - {p[2]}" for p in pacientes]
            if pacientes:
                self.cmb_caixa_paciente.current(0)
                self.atualizar_caixa_saldo()
        self.carregar_pagamentos_caixa()
        self.carregar_procedimentos_caixa()

    def carregar_procedimentos_caixa(self):
        if not hasattr(self, "cmb_caixa_procedimento"):
            return
        try:
            precos = self.db.obter_precos()
            self.cmb_caixa_procedimento["values"] = [f"{r[1]} — {float(r[3]):,.2f} {r[4]}" for r in precos]
            self._caixa_precos_map = {str(r[1]): (float(r[3]), r[4]) for r in precos}
            if precos:
                self.cmb_caixa_procedimento.current(0)
                self.preencher_precopropedimento()
        except Exception:
            pass

    def preencher_precopropedimento(self, event=None):
        sel = self.cmb_caixa_procedimento.get() if hasattr(self, "cmb_caixa_procedimento") else ""
        if not sel:
            return
        nome = sel.split(" — ")[0].strip()
        mapa = getattr(self, "_caixa_precos_map", {})
        if nome in mapa:
            preco, moeda = mapa[nome]
            self.ent_caixa_preco.delete(0, tk.END)
            self.ent_caixa_preco.insert(0, f"{preco:.2f}")
        self.atualizar_caixa_saldo()

    def atualizar_caixa_saldo(self):
        sel = self.cmb_caixa_paciente.get()
        if not sel:
            self.lbl_caixa_saldo.config(text=f"0.00 {self.moeda}")
            return
        # obter o id pelo texto (a lista foi carregada com formato "nome - codigo")
        # procura o paciente cujo nome corresponde
        for p in self.db.listar_pacientes(""):
            nome_cod = f"{p[1]} - {p[2]}"
            if nome_cod == sel:
                fin = self.db.obter_resumo_financeiro_paciente(p[0])
                self.lbl_caixa_saldo.config(text=f"{float(fin['saldo_pendente']):,.2f} {self.moeda}")
                return
        self.lbl_caixa_saldo.config(text=f"0.00 {self.moeda}")

    def confirmar_pagamento_caixa(self):
        if not self._tem_permissao(RoleEnum.ADMIN, RoleEnum.RECEPCAO):
            messagebox.showwarning("Acesso Restrito", "Apenas Admin ou Recepção podem registrar pagamentos.")
            return
        sel = self.cmb_caixa_paciente.get() if hasattr(self, "cmb_caixa_paciente") else ""
        if not sel:
            messagebox.showwarning("Atenção", "Selecione um paciente.")
            return
        paciente_id = None
        for p in self.db.listar_pacientes(""):
            if f"{p[1]} - {p[2]}" == sel:
                paciente_id = p[0]
                break
        if not paciente_id:
            messagebox.showwarning("Atenção", "Paciente não encontrado.")
            return
        fin = self.db.obter_resumo_financeiro_paciente(paciente_id)
        preco_txt = self.ent_caixa_preco.get().strip() if hasattr(self, "ent_caixa_preco") else ""
        try:
            preco_val = float(preco_txt.replace(",", ".").strip()) if preco_txt else None
        except ValueError:
            preco_val = None
        if preco_val is not None and preco_val < 0:
            messagebox.showwarning("Atenção", "O preço não pode ser negativo.")
            return
        valor_inicial = preco_val if preco_val is not None else float(fin["saldo_pendente"])
        try:
            val_txt = messagebox.askstring(
                self._t("registrar_pagamento"),
                f"{self._t('saldo_pendente')}: {float(fin['saldo_pendente']):,.2f} {self.moeda}\n"
                f"{self._t('preco_procedimento')}: {valor_inicial:,.2f} {self.moeda}\n\nValor a receber (Admin pode alterar o preço):",
                parent=self.winfo_toplevel(),
            )
            if val_txt is None:
                return
            val = float(val_txt.replace(",", ".").strip())
        except Exception:
            messagebox.showwarning("Atenção", "Valor inválido.")
            return
        try:
            num = self.db.registrar_pagamento(
                paciente_id,
                val,
                self.cmb_caixa_metodo.get(),
                self.ent_caixa_obs.get().strip(),
                ator=self.usuario,
            )
        except ValueError as exc:
            messagebox.showerror("Erro", str(exc))
            return
        self.lbl_caixa_recibo.config(text=num)
        self.carregar_caixa()
        messagebox.showinfo(self._t("registrar_pagamento"), f"Pagamento registado ({num})!")

    def _construir_aba_precos(self):
        corpo = tk.Frame(self.aba_precos, bg="#F4F6F9")
        corpo.pack(fill="both", expand=True, padx=6, pady=8)

        tk.Label(corpo, text=self._t("tabela_precos"), font=("Segoe UI", 11, "bold"), bg="white", fg="#1E3A5F", pady=10).pack(fill="x", padx=12)

        cols = ("id", "procedimento", "descricao", "preco", "moeda", "ativo")
        self.tree_precos = ttk.Treeview(corpo, columns=cols, show="headings", height=18)
        self.tree_precos.heading("id", text="ID")
        self.tree_precos.heading("procedimento", text=self._t("procedimento"))
        self.tree_precos.heading("descricao", text=self._t("descricao"))
        self.tree_precos.heading("preco", text=self._t("preco"))
        self.tree_precos.heading("moeda", text=self._t("moeda"))
        self.tree_precos.heading("ativo", text=self._t("moeda"))
        self.tree_precos.column("id", width=40, anchor="center")
        self.tree_precos.column("procedimento", width=220)
        self.tree_precos.column("descricao", width=280)
        self.tree_precos.column("preco", width=100, anchor="center")
        self.tree_precos.column("moeda", width=60, anchor="center")
        self.tree_precos.column("ativo", width=70, anchor="center")
        self.tree_precos.pack(fill="both", expand=True, padx=12, pady=10)

        frame_form = tk.Frame(corpo, bg="white")
        frame_form.pack(fill="x", padx=12, pady=12)
        for label, attr in [(self._t("procedimento"), "procedimento"), (self._t("descricao"), "descricao"), (self._t("preco"), "preco")]:
            tk.Label(frame_form, text=label + ":", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(4, 1))
            ent = tk.Entry(frame_form, font=("Segoe UI", 9))
            ent.pack(fill="x", pady=(0, 4))
            setattr(self, f"ent_pre_{attr}", ent)
        tk.Button(
            frame_form,
            text=self._t("salvar_precos"),
            bg="#0D6EFD",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.salvar_precos,
        ).pack(fill="x", pady=8)

    def carregar_precos(self):
        if not hasattr(self, "tree_precos"):
            return
        for item in self.tree_precos.get_children():
            self.tree_precos.delete(item)
        for r in self.db.obter_precos():
            self.tree_precos.insert("", "end", iid=str(r[0]), values=(r[0], r[1], r[2], f"{float(r[3]):,.2f}", r[4], "Sim" if r[5] else "Não"))

    def salvar_precos(self):
        if not self._tem_permissao(RoleEnum.ADMIN):
            messagebox.showwarning("Acesso Restrito", "Apenas o administrador pode editar preços.")
            return
        proc = getattr(self, "ent_pre_procedimento", None)
        desc = getattr(self, "ent_pre_descricao", None)
        preco = getattr(self, "ent_pre_preco", None)
        if not proc or not desc or not preco:
            return
        nome = proc.get().strip()
        if not nome:
            messagebox.showwarning("Atenção", "Informe o nome do procedimento.")
            return
        try:
            val = float(preco.get().replace(",", ".").strip() or 0)
            self.db.salvar_preco_procedimento(nome, desc.get(), val, self.moeda)
        except ValueError as exc:
            messagebox.showerror("Erro", str(exc))
            return
        proc.delete(0, tk.END)
        desc.delete(0, tk.END)
        preco.delete(0, tk.END)
        self.carregar_precos()
        messagebox.showinfo("Pronto", "Preço guardado.")

    ARCADA_SUPERIOR = [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28]
    ARCADA_INFERIOR = [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38]

    def __init__(self, master, db=None, usuario_logado=None, on_logout=None):
        super().__init__(master, bg="#F4F6F9")
        self.db = db or BancoDadosDental()
        cfg = self.db.obter_config()
        self.idioma = cfg.get("idioma", "pt")
        self.moeda = cfg.get("moeda", "MT")
        self.usuario = usuario_logado
        self.on_logout = on_logout
        self.paciente_atual_id = None
        self.botoes_dentes = {}
        self.montar_interface_com_abas()
        self.aplicar_permissoes_perfil()
        self.carregar_lista_pacientes()
        self.carregar_consultas()
        self.carregar_estoque()
        self.carregar_caixa()
        self.carregar_precos()
        if self.usuario and self.usuario.role == RoleEnum.ADMIN:
            self.carregar_usuarios()

    def _tem_permissao(self, *roles):
        if not self.usuario:
            return True
        return self.usuario.role in roles

    def montar_interface_com_abas(self):
        header = tk.Frame(self, bg="#6C7A89", height=54)
        self.header = header
        header.pack(fill="x")

        nome_user = self.usuario.nome if self.usuario else "Convidado"
        role_user = self.usuario.role.value.upper() if self.usuario else "ADMIN"
        self.lbl_logo_header = tk.Label(header, bg="#6C7A89")
        self.lbl_logo_header.pack(side="left", padx=(20, 6), pady=6)
        logo_path = "logo.png"
        if os.path.exists(logo_path):
            try:
                if TEM_PIL:
                    img = Image.open(logo_path).convert("RGBA")
                    img.thumbnail((64, 64))
                    self._img_logo_tk = ImageTk.PhotoImage(img)
                else:
                    self._img_logo_tk = tk.PhotoImage(file=logo_path)
                self.lbl_logo_header.config(image=self._img_logo_tk)
            except Exception:
                self.lbl_logo_header.config(text="🦷", font=("Segoe UI Emoji", 20), fg="white")
        else:
            self.lbl_logo_header.config(text="🦷", font=("Segoe UI Emoji", 20), fg="white")
        tk.Label(
            header,
            text=f"Gestão Clínica Odontológica  •  {nome_user} [{role_user}]",
            font=("Segoe UI", 12, "bold"),
            bg="#1E3A5F",
            fg="white",
        ).pack(side="left", padx=6, pady=12)

        tk.Label(header, text=self._t("language"), bg="#1E3A5F", fg="white", font=("Segoe UI", 9, "bold")).pack(side="right", padx=(0, 6), pady=12)
        self.cmb_idioma = ttk.Combobox(
            header,
            values=["pt", "en", "es"],
            state="readonly",
            width=3,
            font=("Segoe UI", 9, "bold"),
        )
        self.cmb_idioma.bind("<<ComboboxSelected>>", self._mudar_idioma)
        self.cmb_idioma.set(self.idioma)
        self.cmb_idioma.pack(side="right", padx=(0, 16), pady=12)

        if self.on_logout:
            tk.Button(
                header,
                text="Sair",
                bg="#DC3545",
                fg="white",
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                cursor="hand2",
                padx=10,
                pady=4,
                command=self.on_logout,
            ).pack(side="right", padx=(6, 20), pady=10)

        self.btn_pdf = tk.Button(
            header,
            text="📄 PDF",
            bg="#0D6EFD",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
            command=self.abrir_modal_pdf,
        )
        self.btn_pdf.pack(side="right", padx=6, pady=10)

        self.btn_backup = tk.Button(
            header,
            text="💾 Backup BD",
            bg="#6C757D",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
            command=self.executar_backup_bd,
        )
        self.btn_backup.pack(side="right", padx=6, pady=10)

        style = ttk.Style()
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=[14, 6])

        if hasattr(self, "notebook"):
            for w in list(self.notebook.winfo_children()):
                w.destroy()
            self.notebook.destroy()
        if hasattr(self, "header"):
            self.header.destroy()

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=10)

        self.aba_odonto = tk.Frame(self.notebook, bg="#F4F6F9")
        self.aba_agenda = tk.Frame(self.notebook, bg="#F4F6F9")
        self.aba_estoque = tk.Frame(self.notebook, bg="#F4F6F9")
        self.aba_caixa = tk.Frame(self.notebook, bg="#F4F6F9")
        self.aba_precos = tk.Frame(self.notebook, bg="#F4F6F9")
        self.aba_usuarios = tk.Frame(self.notebook, bg="#F4F6F9")

        self.notebook.add(self.aba_odonto, text="🦷 " + self._t("pacientes_odontograma"))
        self.notebook.add(self.aba_agenda, text="📅 " + self._t("agenda"))
        self.notebook.add(self.aba_estoque, text="📦 " + self._t("estoque"))
        self.notebook.add(self.aba_caixa, text="💳 " + self._t("caixa"))
        self.notebook.add(self.aba_precos, text="💰 " + self._t("preco_lista"))
        self.notebook.add(self.aba_usuarios, text="🔐 " + self._t("usuarios"))

        self._construir_aba_odonto()
        self._construir_aba_agenda()
        self._construir_aba_estoque()
        self._construir_aba_caixa()
        self._construir_aba_precos()
        self._construir_aba_usuarios()

    def aplicar_permissoes_perfil(self):
        if not self.usuario:
            return
        role = self.usuario.role
        if role != RoleEnum.ADMIN:
            self.btn_backup.config(state="disabled")
            self.notebook.tab(self.aba_usuarios, state="disabled")

        if role not in (RoleEnum.ADMIN, RoleEnum.DENTISTA, RoleEnum.RECEPCAO):
            self.btn_pdf.config(state="disabled")

        if role == RoleEnum.ESTOQUE:
            self.notebook.select(self.aba_estoque)
        elif role == RoleEnum.RECEPCAO:
            self.notebook.select(self.aba_agenda)

    def _construir_aba_odonto(self):
        corpo = tk.Frame(self.aba_odonto, bg="#F4F6F9")
        corpo.pack(fill="both", expand=True, padx=6, pady=8)

        painel_esq = tk.Frame(corpo, bg="white", bd=1, relief="solid", width=365)
        painel_esq.pack(side="left", fill="y", padx=(0, 12))
        painel_esq.pack_propagate(False)

        self.lbl_form_paciente = tk.Label(
            painel_esq, text="Cadastro / Edição de Paciente", font=("Segoe UI", 11, "bold"), bg="white", fg="#1E3A5F"
        )
        self.lbl_form_paciente.pack(anchor="w", padx=15, pady=(10, 2))

        form = tk.Frame(painel_esq, bg="white")
        form.pack(fill="x", padx=15)

        self.ent_nome = self._criar_campo(form, "Nome Completo *:")
        self.ent_tel = self._criar_campo(form, "Telefone / WhatsApp:")
        self.ent_nasc = DateEntry(form, date_pattern="dd/mm/yyyy") if TEM_TKCALENDAR else self._criar_campo(form, "Data de Nascimento (DD/MM/AAAA):")
        self.ent_alergias = self._criar_campo(form, "Alergias / Anamnese Rápida:")

        botoes_pac = tk.Frame(painel_esq, bg="white")
        botoes_pac.pack(fill="x", padx=15, pady=(8, 6))

        tk.Button(
            botoes_pac,
            text="+ Novo",
            bg="#198754",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.salvar_novo_paciente,
        ).pack(side="left", fill="x", expand=True, padx=(0, 3), ipady=3)

        self.btn_salvar_edicao = tk.Button(
            botoes_pac,
            text="✎ Salvar Edição",
            bg="#0D6EFD",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.salvar_edicao_paciente,
            state="disabled",
        )
        self.btn_salvar_edicao.pack(side="left", fill="x", expand=True, padx=3, ipady=3)

        tk.Button(
            botoes_pac,
            text="Limpar",
            bg="#6C757D",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.limpar_campos_paciente,
        ).pack(side="left", padx=(3, 0), ipady=3)

        ttk.Separator(painel_esq, orient="horizontal").pack(fill="x", padx=15, pady=4)

        tk.Label(
            painel_esq, text="Buscar Paciente (Nome, Cód. ou Tel.):", font=("Segoe UI", 9, "bold"), bg="white"
        ).pack(anchor="w", padx=15, pady=(2, 2))

        frame_busca = tk.Frame(painel_esq, bg="white")
        frame_busca.pack(fill="x", padx=15, pady=(0, 6))

        self.var_busca_pac = tk.StringVar()
        self.var_busca_pac.trace_add("write", lambda *args: self.carregar_lista_pacientes())
        ent_busca = tk.Entry(frame_busca, textvariable=self.var_busca_pac, font=("Segoe UI", 9), bd=1, relief="solid")
        ent_busca.pack(side="left", fill="x", expand=True, ipady=2)

        tk.Button(
            frame_busca,
            text="✕",
            bg="#E9ECEF",
            fg="#333333",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=6,
            command=lambda: self.var_busca_pac.set(""),
        ).pack(side="left", padx=(4, 0))

        colunas = ("cod", "nome", "tel")
        self.tree_pacientes = ttk.Treeview(painel_esq, columns=colunas, show="headings", height=10)
        self.tree_pacientes.heading("cod", text="Cód.")
        self.tree_pacientes.heading("nome", text="Nome")
        self.tree_pacientes.heading("tel", text="Telefone")
        self.tree_pacientes.column("cod", width=65, anchor="center")
        self.tree_pacientes.column("nome", width=170)
        self.tree_pacientes.column("tel", width=95)
        self.tree_pacientes.pack(fill="both", expand=True, padx=15, pady=(0, 12))
        self.tree_pacientes.bind("<<TreeviewSelect>>", self.ao_selecionar_paciente)

        painel_dir = tk.Frame(corpo, bg="white", bd=1, relief="solid")
        painel_dir.pack(side="right", fill="both", expand=True)

        self.lbl_paciente_ativo = tk.Label(
            painel_dir,
            text="Selecione ou cadastre um paciente ao lado para abrir o odontograma",
            font=("Segoe UI", 11, "bold"),
            bg="#E9ECEF",
            fg="#333333",
            pady=10,
        )
        self.lbl_paciente_ativo.pack(fill="x")

        area_dentes = tk.Frame(painel_dir, bg="white")
        area_dentes.pack(pady=15, padx=15)

        tk.Label(area_dentes, text="ARCADA SUPERIOR (Direita ← | → Esquerda)", font=("Segoe UI", 9, "bold"), bg="white", fg="#666").pack(pady=(0, 4))
        frame_sup = tk.Frame(area_dentes, bg="white")
        frame_sup.pack(pady=(0, 14))
        self._desenhar_arcada(frame_sup, self.ARCADA_SUPERIOR)

        tk.Label(area_dentes, text="ARCADA INFERIOR (Direita ← | → Esquerda)", font=("Segoe UI", 9, "bold"), bg="white", fg="#666").pack(pady=(0, 4))
        frame_inf = tk.Frame(area_dentes, bg="white")
        frame_inf.pack()
        self._desenhar_arcada(frame_inf, self.ARCADA_INFERIOR)

        frame_legenda = tk.Frame(painel_dir, bg="#F8F9FA", bd=1, relief="groove")
        frame_legenda.pack(fill="x", padx=20, pady=6)
        for i, (status, cor) in enumerate(self.CORES_STATUS.items()):
            item = tk.Frame(frame_legenda, bg="#F8F9FA")
            item.grid(row=i // 4, column=i % 4, padx=6, pady=4, sticky="w")
            tk.Label(item, bg=cor, width=2, relief="solid", bd=1).pack(side="left", padx=(0, 3))
            tk.Label(item, text=status, bg="#F8F9FA", font=("Segoe UI", 8)).pack(side="left")

        barra_resumo = tk.Frame(painel_dir, bg="white")
        barra_resumo.pack(fill="x", padx=20, pady=(8, 4))

        tk.Label(
            barra_resumo, text="Resumo Clínico & Valores Registrados:", font=("Segoe UI", 10, "bold"), bg="white"
        ).pack(side="left")

        self.lbl_total_geral = tk.Label(
            barra_resumo, text="Total: 0.00 MT", font=("Segoe UI", 10, "bold"), bg="white", fg="#198754"
        )
        self.lbl_total_geral.pack(side="right")

        self.txt_resumo = tk.Text(painel_dir, height=7, font=("Segoe UI", 9), bg="#FDFDFE", state="disabled")
        self.txt_resumo.pack(fill="both", expand=True, padx=20, pady=(0, 12))

    def _construir_aba_agenda(self):
        corpo = tk.Frame(self.aba_agenda, bg="#F4F6F9")
        corpo.pack(fill="both", expand=True, padx=6, pady=8)

        esq = tk.Frame(corpo, bg="white", bd=1, relief="solid", width=340)
        esq.pack(side="left", fill="y", padx=(0, 12))
        esq.pack_propagate(False)

        tk.Label(esq, text="Nova Consulta", font=("Segoe UI", 11, "bold"), bg="white", fg="#1E3A5F").pack(
            anchor="w", padx=15, pady=(12, 6)
        )

        form = tk.Frame(esq, bg="white")
        form.pack(fill="x", padx=15)

        hoje_str = datetime.now().strftime("%d/%m/%Y")
        self.ent_ag_data = DateEntry(form, date_pattern="dd/mm/yyyy") if TEM_TKCALENDAR else self._criar_campo(form, "Data (DD/MM/AAAA) *:")
        if not TEM_TKCALENDAR:
            self.ent_ag_data.insert(0, hoje_str)

        self.ent_ag_hora = self._criar_campo(form, "Hora (ex: 09:30) *:")
        self.ent_ag_hora.insert(0, "09:00")

        self.ent_ag_paciente = self._criar_campo(form, "Nome do Paciente *:")
        self.ent_ag_tel = self._criar_campo(form, "Telefone / WhatsApp:")
        self.ent_ag_prof = self._criar_campo(form, "Dentista / Cadeira:")
        self.ent_ag_proc = self._criar_campo(form, "Procedimento Previsto:")

        tk.Label(form, text="Status Inicial:", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(4, 1))
        self.cmb_ag_status = ttk.Combobox(form, values=self.STATUS_CONSULTA, state="readonly")
        self.cmb_ag_status.set("Agendado")
        self.cmb_ag_status.pack(fill="x", pady=(0, 6))

        self.ent_ag_obs = self._criar_campo(form, "Observações:")

        tk.Button(
            esq,
            text="+ Agendar Consulta",
            bg="#0D6EFD",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.salvar_consulta,
        ).pack(fill="x", padx=15, pady=12, ipady=4)

        dir_frame = tk.Frame(corpo, bg="white", bd=1, relief="solid")
        dir_frame.pack(side="right", fill="both", expand=True)

        barra_filtro = tk.Frame(dir_frame, bg="#E9ECEF", pady=8, padx=12)
        barra_filtro.pack(fill="x")

        tk.Label(barra_filtro, text="Filtrar por Data:", font=("Segoe UI", 9, "bold"), bg="#E9ECEF").pack(side="left")
        self.ent_filtro_data = tk.Entry(barra_filtro, width=14, font=("Segoe UI", 9))
        self.ent_filtro_data.pack(side="left", padx=6)

        tk.Button(
            barra_filtro, text="Filtrar", bg="#1E3A5F", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, command=self.carregar_consultas
        ).pack(side="left", padx=2)

        tk.Button(
            barra_filtro, text="Ver Todas", bg="#6C757D", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, command=self.limpar_filtro_agenda
        ).pack(side="left", padx=4)

        cols = ("id", "data", "hora", "paciente", "prof", "proc", "status")
        self.tree_agenda = ttk.Treeview(dir_frame, columns=cols, show="headings", height=16)
        self.tree_agenda.heading("id", text="ID")
        self.tree_agenda.heading("data", text="Data")
        self.tree_agenda.heading("hora", text="Hora")
        self.tree_agenda.heading("paciente", text="Paciente")
        self.tree_agenda.heading("prof", text="Dentista")
        self.tree_agenda.heading("proc", text="Procedimento")
        self.tree_agenda.heading("status", text="Status")

        self.tree_agenda.column("id", width=45, anchor="center")
        self.tree_agenda.column("data", width=90, anchor="center")
        self.tree_agenda.column("hora", width=65, anchor="center")
        self.tree_agenda.column("paciente", width=165)
        self.tree_agenda.column("prof", width=115)
        self.tree_agenda.column("proc", width=165)
        self.tree_agenda.column("status", width=110, anchor="center")
        self.tree_agenda.pack(fill="both", expand=True, padx=12, pady=10)

        barra_acoes = tk.Frame(dir_frame, bg="white", padx=12, pady=8)
        barra_acoes.pack(fill="x")

        tk.Label(barra_acoes, text="Alterar Status da Consulta Selecionada:", font=("Segoe UI", 9, "bold"), bg="white").pack(side="left")
        self.cmb_novo_status = ttk.Combobox(barra_acoes, values=self.STATUS_CONSULTA, state="readonly", width=16)
        self.cmb_novo_status.set("Confirmado")
        self.cmb_novo_status.pack(side="left", padx=8)

        tk.Button(
            barra_acoes, text="Atualizar Status", bg="#198754", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, command=self.alterar_status_selecionado
        ).pack(side="left", padx=4)

        tk.Button(
            barra_acoes, text="Excluir Consulta", bg="#DC3545", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, command=self.excluir_consulta_selecionada
        ).pack(side="right")

    def _construir_aba_estoque(self):
        corpo = tk.Frame(self.aba_estoque, bg="#F4F6F9")
        corpo.pack(fill="both", expand=True, padx=6, pady=8)

        esq = tk.Frame(corpo, bg="white", bd=1, relief="solid", width=340)
        esq.pack(side="left", fill="y", padx=(0, 12))
        esq.pack_propagate(False)

        tk.Label(esq, text="Cadastrar Material Odontológico", font=("Segoe UI", 11, "bold"), bg="white", fg="#1E3A5F").pack(
            anchor="w", padx=15, pady=(12, 6)
        )

        form = tk.Frame(esq, bg="white")
        form.pack(fill="x", padx=15)

        self.ent_mat_nome = self._criar_campo(form, "Nome do Material *:")
        self.ent_mat_cat = self._criar_campo(form, "Categoria (ex: Biossegurança, Resina):")
        self.ent_mat_uni = self._criar_campo(form, "Unidade (cx, un, pct, ml):")
        self.ent_mat_uni.insert(0, "cx")

        self.ent_mat_qtd = self._criar_campo(form, "Quantidade Inicial:")
        self.ent_mat_qtd.insert(0, "10")

        self.ent_mat_min = self._criar_campo(form, "Estoque Mínimo (Alerta):")
        self.ent_mat_min.insert(0, "5")

        tk.Button(
            esq,
            text="+ Adicionar ao Estoque",
            bg="#198754",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.salvar_material,
        ).pack(fill="x", padx=15, pady=14, ipady=4)

        dir_frame = tk.Frame(corpo, bg="white", bd=1, relief="solid")
        dir_frame.pack(side="right", fill="both", expand=True)

        barra_topo = tk.Frame(dir_frame, bg="#E9ECEF", pady=8, padx=12)
        barra_topo.pack(fill="x")

        self.var_apenas_baixo = tk.BooleanVar(value=False)
        tk.Checkbutton(
            barra_topo,
            text="Mostrar apenas itens com estoque baixo / crítico",
            variable=self.var_apenas_baixo,
            bg="#E9ECEF",
            font=("Segoe UI", 9, "bold"),
            command=self.carregar_estoque,
        ).pack(side="left")

        self.lbl_alerta_estoque = tk.Label(
            barra_topo, text="", font=("Segoe UI", 9, "bold"), bg="#E9ECEF", fg="#DC3545"
        )
        self.lbl_alerta_estoque.pack(side="right")

        cols = ("id", "cod", "material", "cat", "qtd", "min", "alerta", "atualizado")
        self.tree_estoque = ttk.Treeview(dir_frame, columns=cols, show="headings", height=16)
        self.tree_estoque.heading("id", text="ID")
        self.tree_estoque.heading("cod", text="Cód.")
        self.tree_estoque.heading("material", text="Material")
        self.tree_estoque.heading("cat", text="Categoria")
        self.tree_estoque.heading("qtd", text="Qtd. Atual")
        self.tree_estoque.heading("min", text="Mínimo")
        self.tree_estoque.heading("alerta", text="Situação")
        self.tree_estoque.heading("atualizado", text="Última Atualização")

        self.tree_estoque.column("id", width=40, anchor="center")
        self.tree_estoque.column("cod", width=65, anchor="center")
        self.tree_estoque.column("material", width=210)
        self.tree_estoque.column("cat", width=110)
        self.tree_estoque.column("qtd", width=75, anchor="center")
        self.tree_estoque.column("min", width=65, anchor="center")
        self.tree_estoque.column("alerta", width=110, anchor="center")
        self.tree_estoque.column("atualizado", width=125, anchor="center")
        self.tree_estoque.pack(fill="both", expand=True, padx=12, pady=10)

        barra_mov = tk.Frame(dir_frame, bg="white", padx=12, pady=8)
        barra_mov.pack(fill="x")

        tk.Label(barra_mov, text="Ajustar Quantidade Selecionada:", font=("Segoe UI", 9, "bold"), bg="white").pack(side="left")
        self.ent_delta_qtd = tk.Entry(barra_mov, width=7, font=("Segoe UI", 10))
        self.ent_delta_qtd.insert(0, "1")
        self.ent_delta_qtd.pack(side="left", padx=8)

        tk.Button(
            barra_mov, text="+ Entrada", bg="#198754", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=12, command=lambda: self.movimentar_estoque(1)
        ).pack(side="left", padx=3)

        tk.Button(
            barra_mov, text="- Saída / Consumo", bg="#FD7E14", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=12, command=lambda: self.movimentar_estoque(-1)
        ).pack(side="left", padx=3)

    def _construir_aba_usuarios(self):
        corpo = tk.Frame(self.aba_usuarios, bg="#F4F6F9")
        corpo.pack(fill="both", expand=True, padx=6, pady=8)

        esq = tk.Frame(corpo, bg="white", bd=1, relief="solid", width=350)
        esq.pack(side="left", fill="y", padx=(0, 12))
        esq.pack_propagate(False)

        tk.Label(esq, text="Novo Usuário da Clínica", font=("Segoe UI", 11, "bold"), bg="white", fg="#1E3A5F").pack(
            anchor="w", padx=15, pady=(12, 6)
        )

        form = tk.Frame(esq, bg="white")
        form.pack(fill="x", padx=15)

        self.ent_usr_nome = self._criar_campo(form, "Nome Completo *:")
        self.ent_usr_email = self._criar_campo(form, "E-mail *:")
        self.ent_usr_tel = self._criar_campo(form, "Telefone:")
        self.ent_usr_cro = self._criar_campo(form, "CRO / Registro Profissional:")

        tk.Label(form, text="Perfil de Acesso (Role):", font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        self.cmb_usr_role = ttk.Combobox(form, values=[r.value for r in RoleEnum], state="readonly")
        self.cmb_usr_role.set(RoleEnum.RECEPCAO.value)
        self.cmb_usr_role.pack(fill="x", pady=(0, 4))

        self.ent_usr_senha = self._criar_campo(form, "Senha (mín. 8 chars, letra + número) *:")
        self.ent_usr_senha.config(show="*")

        tk.Button(
            esq,
            text="+ Criar Usuário",
            bg="#1E3A5F",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.salvar_novo_usuario,
        ).pack(fill="x", padx=15, pady=12, ipady=4)

        dir_frame = tk.Frame(corpo, bg="white", bd=1, relief="solid")
        dir_frame.pack(side="right", fill="both", expand=True)

        tk.Label(
            dir_frame, text="Colaboradores Cadastrados", font=("Segoe UI", 11, "bold"), bg="#E9ECEF", fg="#333333", pady=10
        ).pack(fill="x")

        cols = ("id", "nome", "email", "role", "registro", "ativo")
        self.tree_usuarios = ttk.Treeview(dir_frame, columns=cols, show="headings", height=16)
        self.tree_usuarios.heading("id", text="ID")
        self.tree_usuarios.heading("nome", text="Nome")
        self.tree_usuarios.heading("email", text="E-mail")
        self.tree_usuarios.heading("role", text="Perfil")
        self.tree_usuarios.heading("registro", text="CRO / Registro")
        self.tree_usuarios.heading("ativo", text="Ativo")

        self.tree_usuarios.column("id", width=45, anchor="center")
        self.tree_usuarios.column("nome", width=180)
        self.tree_usuarios.column("email", width=190)
        self.tree_usuarios.column("role", width=95, anchor="center")
        self.tree_usuarios.column("registro", width=110, anchor="center")
        self.tree_usuarios.column("ativo", width=65, anchor="center")
        self.tree_usuarios.pack(fill="both", expand=True, padx=12, pady=12)
        tk.Button(
            dir_frame,
            text="🗑️ Excluir Usuário Selecionado",
            bg="#C0392B",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.excluir_usuario_selecionado,
        ).pack(fill="x", padx=12, pady=(0, 12), ipady=4)

    def _criar_campo(self, parent, label_text):
        tk.Label(parent, text=label_text, font=("Segoe UI", 9), bg="white").pack(anchor="w", pady=(3, 1))
        entry = tk.Entry(parent, font=("Segoe UI", 9), bd=1, relief="solid")
        entry.pack(fill="x", ipady=2)
        return entry

    def _desenhar_arcada(self, parent, lista_dentes):
        for idx, num_dente in enumerate(lista_dentes):
            padx = (0, 14) if idx == 7 else (2, 2)
            btn = tk.Button(
                parent,
                text=str(num_dente),
                width=4,
                height=2,
                font=("Segoe UI", 9, "bold"),
                bg="#FFFFFF",
                relief="solid",
                bd=1,
                cursor="hand2",
                command=lambda d=num_dente: self.abrir_modal_dente(d),
            )
            btn.pack(side="left", padx=padx)
            self.botoes_dentes[num_dente] = btn

    def limpar_campos_paciente(self):
        self.paciente_atual_id = None
        for ent in (self.ent_nome, self.ent_tel, self.ent_nasc, self.ent_alergias):
            ent.delete(0, tk.END)
        self.lbl_form_paciente.config(text="Novo Paciente", fg="#1E3A5F")
        self.btn_salvar_edicao.config(state="disabled")
        self.lbl_paciente_ativo.config(
            text="Selecione ou cadastre um paciente ao lado para abrir o odontograma"
        )
        self.tree_pacientes.selection_remove(self.tree_pacientes.selection())

    def salvar_novo_paciente(self):
        nome = self.ent_nome.get().strip()
        if not nome:
            messagebox.showwarning("Atenção", "O nome do paciente é obrigatório.")
            return

        pac_id, codigo = self.db.adicionar_paciente(
            nome,
            self.ent_tel.get().strip(),
            self.ent_nasc.get().strip(),
            self.ent_alergias.get().strip(),
        )
        self.limpar_campos_paciente()
        self.carregar_lista_pacientes()
        messagebox.showinfo("Sucesso", f"Paciente {nome} ({codigo}) cadastrado!")

    def salvar_edicao_paciente(self):
        if not self.paciente_atual_id:
            messagebox.showwarning("Aviso", "Selecione um paciente na lista para editar.")
            return

        nome = self.ent_nome.get().strip()
        if not nome:
            messagebox.showwarning("Atenção", "O nome do paciente é obrigatório.")
            return

        self.db.atualizar_paciente(
            self.paciente_atual_id,
            nome,
            self.ent_tel.get().strip(),
            self.ent_nasc.get().strip(),
            self.ent_alergias.get().strip(),
        )
        pac_atual = self.db.obter_paciente_por_id(self.paciente_atual_id)
        self.carregar_lista_pacientes()
        if pac_atual:
            self.tree_pacientes.selection_set(str(self.paciente_atual_id))
            self.lbl_paciente_ativo.config(
                text=f"Paciente Ativo: {pac_atual[1]} - {pac_atual[2]} | Tel: {pac_atual[3] or '-'}"
            )
        messagebox.showinfo("Atualizado", "Dados cadastrais do paciente salvos com sucesso!")

    def carregar_lista_pacientes(self):
        for item in self.tree_pacientes.get_children():
            self.tree_pacientes.delete(item)
        termo = self.var_busca_pac.get() if hasattr(self, "var_busca_pac") else ""
        for pac in self.db.listar_pacientes(termo):
            self.tree_pacientes.insert("", "end", iid=str(pac[0]), values=(pac[1], pac[2], pac[3]))

    def ao_selecionar_paciente(self, event):
        selecionado = self.tree_pacientes.selection()
        if not selecionado:
            return
        self.paciente_atual_id = int(selecionado[0])
        pac = self.db.obter_paciente_por_id(self.paciente_atual_id)
        if not pac:
            return

        self.ent_nome.delete(0, tk.END)
        self.ent_nome.insert(0, pac[2] or "")

        self.ent_tel.delete(0, tk.END)
        self.ent_tel.insert(0, pac[3] or "")

        self.ent_nasc.delete(0, tk.END)
        self.ent_nasc.insert(0, pac[4] or "")

        self.ent_alergias.delete(0, tk.END)
        self.ent_alergias.insert(0, pac[5] or "")

        self.lbl_form_paciente.config(text=f"Editando Paciente ({pac[1]})", fg="#0D6EFD")
        self.btn_salvar_edicao.config(state="normal")
        self.lbl_paciente_ativo.config(
            text=f"Paciente Ativo: {pac[1]} - {pac[2]} | Tel: {pac[3] or '-'} | Alergias: {pac[5] or 'Nenhuma'}"
        )
        self.atualizar_odontograma_visual()

    def atualizar_odontograma_visual(self):
        if not self.paciente_atual_id:
            return
        dados = self.db.obter_odontograma(self.paciente_atual_id)

        self.txt_resumo.config(state="normal")
        self.txt_resumo.delete("1.0", tk.END)
        total = 0.0

        for num_dente, btn in self.botoes_dentes.items():
            info = dados.get(num_dente)
            if info:
                cor = self.CORES_STATUS.get(info["status"], "#FFFFFF")
                btn.config(bg=cor)
                val = float(info.get("valor", 0.0))
                total += val
                if info["status"] != "Saudável" or info["procedimento"] or val > 0:
                    self.txt_resumo.insert(
                        tk.END,
                        f"• Dente {num_dente} [{info['status']}]: {info['procedimento'] or '-'}  —  Valor: {val:,.2f} MT\n",
                    )
            else:
                btn.config(bg="#FFFFFF")

        self.lbl_total_geral.config(text=f"Total: {total:,.2f} MT")

        if not self.txt_resumo.get("1.0", tk.END).strip():
            self.txt_resumo.insert(tk.END, "Nenhum registro clínico alterado para este paciente.")
        self.txt_resumo.config(state="disabled")

    def abrir_modal_dente(self, num_dente):
        if not self._tem_permissao(RoleEnum.ADMIN, RoleEnum.DENTISTA):
            messagebox.showwarning("Acesso Restrito", "Apenas perfis Admin ou Dentista podem alterar o odontograma.")
            return

        if not self.paciente_atual_id:
            messagebox.showinfo("Aviso", "Selecione um paciente na lista à esquerda primeiro.")
            return

        dados_atuais = self.db.obter_odontograma(self.paciente_atual_id).get(num_dente, {})

        modal = tk.Toplevel(self)
        modal.title(f"Dente {num_dente}")
        modal.geometry("360x295")
        modal.resizable(False, False)
        modal.grab_set()

        tk.Label(modal, text=f"Registro Clínico — Dente {num_dente}", font=("Segoe UI", 11, "bold")).pack(pady=10)

        tk.Label(modal, text="Condição / Status:").pack(anchor="w", padx=20)
        cmb_status = ttk.Combobox(modal, values=list(self.CORES_STATUS.keys()), state="readonly")
        cmb_status.set(dados_atuais.get("status", "Saudável"))
        cmb_status.pack(fill="x", padx=20, pady=(2, 8))

        tk.Label(modal, text="Procedimento / Descrição:").pack(anchor="w", padx=20)
        ent_proc = tk.Entry(modal)
        ent_proc.insert(0, dados_atuais.get("procedimento", ""))
        ent_proc.pack(fill="x", padx=20, pady=(2, 8), ipady=3)

        tk.Label(modal, text="Valor do Procedimento (MT):").pack(anchor="w", padx=20)
        ent_valor = tk.Entry(modal)
        ent_valor.insert(0, f"{dados_atuais.get('valor', 0.0):.2f}")
        ent_valor.pack(fill="x", padx=20, pady=(2, 14), ipady=3)

        def confirmar():
            try:
                val_float = float(ent_valor.get().replace(",", ".").strip() or 0.0)
            except ValueError:
                messagebox.showerror("Erro", "Informe um valor numérico válido.")
                return

            self.db.salvar_dente(self.paciente_atual_id, num_dente, cmb_status.get(), ent_proc.get().strip(), val_float)
            self.atualizar_odontograma_visual()
            modal.destroy()

        tk.Button(
            modal, text="Salvar Alteração", bg="#0D6EFD", fg="white", font=("Segoe UI", 10, "bold"), command=confirmar
        ).pack(fill="x", padx=20, ipady=4)

    def executar_backup_bd(self):
        if not self._tem_permissao(RoleEnum.ADMIN):
            messagebox.showwarning("Acesso Restrito", "Apenas o administrador pode realizar backup do banco.")
            return
        if not os.path.exists(self.db.db_name):
            messagebox.showwarning("Aviso", f"Arquivo de banco '{self.db.db_name}' não encontrado.")
            return

        nome_padrao = f"backup_clinica_dental_{datetime.now().strftime('%Y-%m-%d_%H%M')}.db"
        caminho_destino = filedialog.asksaveasfilename(
            title="Salvar Backup do Banco de Dados",
            initialfile=nome_padrao,
            defaultextension=".db",
            filetypes=[("Banco SQLite", "*.db"), ("Todos os arquivos", "*.*")],
        )
        if not caminho_destino:
            return

        try:
            self.db.fazer_backup(caminho_destino)
            messagebox.showinfo("Backup Concluído", f"Cópia de segurança salva com sucesso em:\n{caminho_destino}")
        except Exception as exc:
            self.db.reconectar()
            messagebox.showerror("Erro no Backup", f"Não foi possível concluir o backup:\n{exc}")

    def salvar_consulta(self):
        data_c = self.ent_ag_data.get().strip()
        hora_c = self.ent_ag_hora.get().strip()
        pac_nome = self.ent_ag_paciente.get().strip()
        if not data_c or not hora_c or not pac_nome:
            messagebox.showwarning("Atenção", "Preencha Data, Hora e Nome do Paciente.")
            return

        self.db.adicionar_consulta(
            data_c,
            hora_c,
            pac_nome,
            self.ent_ag_tel.get().strip(),
            self.ent_ag_prof.get().strip(),
            self.ent_ag_proc.get().strip(),
            self.cmb_ag_status.get(),
            self.ent_ag_obs.get().strip(),
        )
        for ent in (self.ent_ag_paciente, self.ent_ag_tel, self.ent_ag_prof, self.ent_ag_proc, self.ent_ag_obs):
            ent.delete(0, tk.END)

        self.carregar_consultas()
        messagebox.showinfo("Agendado", f"Consulta marcada para {pac_nome} em {data_c} às {hora_c}.")

    def carregar_consultas(self):
        for item in self.tree_agenda.get_children():
            self.tree_agenda.delete(item)
        filtro = self.ent_filtro_data.get().strip() if hasattr(self, "ent_filtro_data") else ""
        for row in self.db.listar_consultas(filtro):
            self.tree_agenda.insert("", "end", iid=str(row[0]), values=(row[0], row[1], row[2], row[3], row[5], row[6], row[7]))

    def limpar_filtro_agenda(self):
        self.ent_filtro_data.delete(0, tk.END)
        self.carregar_consultas()

    def alterar_status_selecionado(self):
        sel = self.tree_agenda.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecione uma consulta na tabela.")
            return
        self.db.atualizar_status_consulta(int(sel[0]), self.cmb_novo_status.get())
        self.carregar_consultas()

    def excluir_consulta_selecionada(self):
        sel = self.tree_agenda.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecione uma consulta para excluir.")
            return
        if not self._tem_permissao(RoleEnum.ADMIN):
            messagebox.showwarning("Acesso Restrito", "Apenas Admin pode excluir consultas.")
            return
        if messagebox.askyesno("Confirmar", "Deseja excluir a consulta selecionada?"):
            self.db.excluir_consulta(int(sel[0]))
            self.carregar_consultas()

    def salvar_material(self):
        if not self._tem_permissao(RoleEnum.ADMIN, RoleEnum.ESTOQUE, RoleEnum.DENTISTA):
            messagebox.showwarning("Acesso Restrito", "Apenas perfis Admin, Estoque ou Dentista podem cadastrar materiais.")
            return
        nome_mat = self.ent_mat_nome.get().strip()
        if not nome_mat:
            messagebox.showwarning("Atenção", "Informe o nome do material.")
            return
        try:
            qtd = int(self.ent_mat_qtd.get().strip() or 0)
            min_qtd = int(self.ent_mat_min.get().strip() or 0)
        except ValueError:
            messagebox.showerror("Erro", "Quantidade e estoque mínimo devem ser números inteiros.")
            return

        cod = self.db.adicionar_material(
            nome_mat,
            self.ent_mat_cat.get().strip() or "Geral",
            self.ent_mat_uni.get().strip() or "un",
            qtd,
            min_qtd,
        )
        for ent in (self.ent_mat_nome, self.ent_mat_cat):
            ent.delete(0, tk.END)
        self.carregar_estoque()
        messagebox.showinfo("Estoque", f"Material '{nome_mat}' ({cod}) cadastrado.")

    def carregar_estoque(self):
        for item in self.tree_estoque.get_children():
            self.tree_estoque.delete(item)

        apenas_baixo = self.var_apenas_baixo.get() if hasattr(self, "var_apenas_baixo") else False
        itens = self.db.listar_estoque(apenas_baixo=apenas_baixo)

        todos = self.db.listar_estoque(apenas_baixo=False)
        criticos = sum(1 for r in todos if int(r[5]) <= int(r[6]))
        self.lbl_alerta_estoque.config(
            text=f"⚠ {criticos} item(ns) no limite/abaixo do mínimo" if criticos > 0 else "✓ Estoque regular"
        )

        for row in itens:
            qtd_fmt = f"{row[5]} {row[4]}"
            situacao = "BAIXO / REPOR" if int(row[5]) <= int(row[6]) else "OK"
            self.tree_estoque.insert(
                "", "end", iid=str(row[0]), values=(row[0], row[1], row[2], row[3], qtd_fmt, row[6], situacao, row[7])
            )

    def movimentar_estoque(self, direcao):
        if not self._tem_permissao(RoleEnum.ADMIN, RoleEnum.ESTOQUE, RoleEnum.DENTISTA):
            messagebox.showwarning("Acesso Restrito", "Seu perfil não tem permissão para movimentar o estoque.")
            return
        sel = self.tree_estoque.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecione um material na tabela.")
            return
        try:
            qtd_mov = int(self.ent_delta_qtd.get().strip())
            if qtd_mov <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Erro", "Informe uma quantidade positiva (ex: 1, 2, 5).")
            return

        self.db.ajustar_quantidade_estoque(int(sel[0]), direcao * qtd_mov)
        self.carregar_estoque()

    def salvar_novo_usuario(self):
        if not self._tem_permissao(RoleEnum.ADMIN):
            messagebox.showwarning("Acesso Restrito", "Apenas o administrador pode criar usuários.")
            return
        try:
            dados = UserCreate(
                nome=self.ent_usr_nome.get().strip(),
                email=self.ent_usr_email.get().strip(),
                telefone=self.ent_usr_tel.get().strip() or None,
                cro_ou_registro=self.ent_usr_cro.get().strip() or None,
                role=RoleEnum(self.cmb_usr_role.get()),
                password=self.ent_usr_senha.get(),
                ativo=True,
            )
            criado = self.db.criar_usuario(dados)
        except Exception as exc:
            messagebox.showerror("Erro de Validação", str(exc))
            return

        for ent in (self.ent_usr_nome, self.ent_usr_email, self.ent_usr_tel, self.ent_usr_cro, self.ent_usr_senha):
            ent.delete(0, tk.END)
        self.carregar_usuarios()
        messagebox.showinfo("Usuário Criado", f"Usuário {criado.nome} ({criado.role.value}) cadastrado.")

    def carregar_usuarios(self):
        if not hasattr(self, "tree_usuarios"):
            return
        for item in self.tree_usuarios.get_children():
            self.tree_usuarios.delete(item)
        for u in self.db.listar_usuarios():
            self.tree_usuarios.insert(
                "",
                "end",
                iid=str(u.id),
                values=(u.id, u.nome, str(u.email), u.role.value, u.cro_ou_registro or "-", "Sim" if u.ativo else "Não"),
            )

    def excluir_usuario_selecionado(self):
        sel = self.tree_usuarios.selection()
        if not sel:
            messagebox.showwarning("Seleção", "Selecione um usuário para excluir.")
            return
        uid = int(sel[0])
        if not messagebox.askyesno("Confirmar", "Deseja realmente excluir este usuário?"):
            return
        self.db.excluir_usuario(uid)
        self.carregar_usuarios()
        messagebox.showinfo("Excluído", "Usuário excluído com sucesso.")

    def abrir_modal_pdf(self):
        if not self._tem_permissao(RoleEnum.ADMIN, RoleEnum.DENTISTA, RoleEnum.RECEPCAO):
            messagebox.showwarning("Acesso Restrito", "Seu perfil não pode gerar orçamentos ou recibos.")
            return

        if not self.paciente_atual_id:
            messagebox.showwarning("Aviso", "Selecione um paciente na aba Odontograma primeiro.")
            return

        if not TEM_REPORTLAB:
            messagebox.showerror(
                "Biblioteca Ausente",
                "A biblioteca 'reportlab' não está instalada.\nInstale rodando no terminal:\npip install reportlab",
            )
            return

        dados_odonto = self.db.obter_odontograma(self.paciente_atual_id)
        dentes_disponiveis = [
            {"dente": d, **info}
            for d, info in sorted(dados_odonto.items())
            if info["status"] != "Saudável" or info["procedimento"] or info["valor"] > 0
        ]

        if not dentes_disponiveis:
            messagebox.showinfo(
                "Odontograma Vazio",
                "Registre pelo menos um procedimento ou valor no odontograma antes de gerar o PDF.",
            )
            return

        modal = tk.Toplevel(self)
        modal.title("Gerar Orçamento / Recibo PDF")
        modal.geometry("500x470")
        modal.resizable(False, False)
        modal.grab_set()

        tk.Label(modal, text="Emissão de Documento Odontológico (PDF)", font=("Segoe UI", 12, "bold"), fg="#1E3A5F").pack(pady=(12, 6))

        frame_tipo = tk.Frame(modal)
        frame_tipo.pack(fill="x", padx=20, pady=4)
        tk.Label(frame_tipo, text="Tipo de Documento:", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        var_tipo = tk.StringVar(value="ORÇAMENTO ODONTOLÓGICO")
        ttk.Radiobutton(frame_tipo, text="Orçamento Odontológico", variable=var_tipo, value="ORÇAMENTO ODONTOLÓGICO").pack(side="left", padx=(0, 15))
        ttk.Radiobutton(frame_tipo, text="Recibo de Pagamento", variable=var_tipo, value="RECIBO DE PAGAMENTO").pack(side="left")

        tk.Label(modal, text="Selecione os dentes que entrarão no documento:", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 4))

        frame_lista = tk.Frame(modal, bd=1, relief="solid", bg="white")
        frame_lista.pack(fill="both", expand=True, padx=20, pady=2)

        canvas = tk.Canvas(frame_lista, bg="white", highlightthickness=0)
        scrollbar = ttk.Scrollbar(frame_lista, orient="vertical", command=canvas.yview)
        scroll_inner = tk.Frame(canvas, bg="white")

        scroll_inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        vars_selecao = []
        for item in dentes_disponiveis:
            var_chk = tk.BooleanVar(value=True)
            texto = f"Dente {item['dente']} | {item['status']} | {item['procedimento'] or 'Sem descrição'} — {item['valor']:,.2f} MT"
            chk = tk.Checkbutton(scroll_inner, text=texto, variable=var_chk, bg="white", anchor="w", font=("Segoe UI", 9))
            chk.pack(fill="x", padx=6, pady=2)
            vars_selecao.append((var_chk, item))

        tk.Label(modal, text="Forma de Pagamento (ex: Numerário, e-Mola, M-Pesa, POS):").pack(anchor="w", padx=20, pady=(8, 1))
        ent_pag = tk.Entry(modal)
        ent_pag.pack(fill="x", padx=20, ipady=3)

        tk.Label(modal, text="Observações Adicionais (opcional):").pack(anchor="w", padx=20, pady=(6, 1))
        ent_obs = tk.Entry(modal)
        ent_obs.pack(fill="x", padx=20, ipady=3)

        def executar_geracao():
            itens_escolhidos = [item for var_chk, item in vars_selecao if var_chk.get()]
            if not itens_escolhidos:
                messagebox.showwarning("Atenção", "Marque pelo menos um dente para gerar o PDF.")
                return

            paciente = self.db.obter_paciente_por_id(self.paciente_atual_id)
            prefixo = "Orcamento" if "ORÇAMENTO" in var_tipo.get() else "Recibo"
            nome_sugerido = f"{prefixo}_{paciente[1]}_{paciente[2].replace(' ', '_')}.pdf"

            caminho = filedialog.asksaveasfilename(
                parent=modal,
                title="Salvar PDF",
                initialfile=nome_sugerido,
                defaultextension=".pdf",
                filetypes=[("Arquivos PDF", "*.pdf")],
            )
            if not caminho:
                return

            GeradorPDFOdonto.gerar_documento(
                caminho_arquivo=caminho,
                tipo_doc=var_tipo.get(),
                paciente=paciente,
                itens_dentes=itens_escolhidos,
                forma_pagamento=ent_pag.get().strip(),
                observacoes=ent_obs.get().strip(),
                moeda="MT",
            )
            modal.destroy()
            messagebox.showinfo("PDF Gerado", f"Documento salvo com sucesso em:\n{caminho}")
            self._abrir_arquivo(caminho)

        tk.Button(
            modal,
            text="Gerar e Abrir PDF",
            bg="#198754",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            command=executar_geracao,
        ).pack(fill="x", padx=20, pady=14, ipady=5)

    @staticmethod
    def _abrir_arquivo(caminho):
        try:
            if sys.platform.startswith("win"):
                os.startfile(caminho)
            elif sys.platform == "darwin":
                subprocess.call(["open", caminho])
            else:
                subprocess.call(["xdg-open", caminho])
        except Exception:
            pass


class AplicacaoClinica:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Clínica Odontológica — Acesso e Gestão")
        self.root.geometry("1220x720")
        self.db = BancoDadosDental()
        self.container_atual = None
        self.mostrar_tela_login()

    def _limpar_container(self):
        if self.container_atual is not None:
            self.container_atual.destroy()
            self.container_atual = None

    def mostrar_tela_login(self):
        self._limpar_container()
        frame = tk.Frame(self.root, bg="#F4F6F9")
        frame.pack(fill="both", expand=True)
        self.container_atual = frame

        card = tk.Frame(frame, bg="white", bd=1, relief="solid", padx=28, pady=24)
        card.place(relx=0.5, rely=0.5, anchor="center", width=390)

        tk.Label(card, text="Acesso à Clínica Dental", font=("Segoe UI", 14, "bold"), bg="white", fg="#1E3A5F").pack(pady=(0, 4))
        tk.Label(card, text="Padrão inicial: admin@clinica.com / Admin123", font=("Segoe UI", 8), bg="white", fg="#666").pack(pady=(0, 14))

        tk.Label(card, text="E-mail:", font=("Segoe UI", 9, "bold"), bg="white").pack(anchor="w")
        ent_email = tk.Entry(card, font=("Segoe UI", 10), bd=1, relief="solid")
        ent_email.insert(0, "admin@clinica.com")
        ent_email.pack(fill="x", pady=(2, 10), ipady=3)

        tk.Label(card, text="Senha:", font=("Segoe UI", 9, "bold"), bg="white").pack(anchor="w")
        ent_senha = tk.Entry(card, font=("Segoe UI", 10), bd=1, relief="solid", show="*")
        ent_senha.insert(0, "Admin123")
        ent_senha.pack(fill="x", pady=(2, 16), ipady=3)

        def tentar_login(event=None):
            try:
                req = LoginRequest(email=ent_email.get().strip(), password=ent_senha.get())
            except Exception as exc:
                messagebox.showerror("Dados Inválidos", str(exc))
                return

            user = self.db.autenticar_usuario(str(req.email), req.password)
            if not user:
                messagebox.showerror("Falha no Login", "E-mail ou senha incorretos, ou usuário inativo.")
                return
            self.abrir_sistema_principal(user)

        ent_senha.bind("<Return>", tentar_login)

        tk.Button(
            card,
            text="Entrar",
            bg="#1E3A5F",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=tentar_login,
        ).pack(fill="x", ipady=5)

    def abrir_sistema_principal(self, usuario):
        self._limpar_container()
        app_tela = TelaClinicaDental(
            self.root,
            db=self.db,
            usuario_logado=usuario,
            on_logout=self.mostrar_tela_login,
        )
        app_tela.pack(fill="both", expand=True)
        self.container_atual = app_tela


if __name__ == "__main__":
    root = tk.Tk()
    AplicacaoClinica(root)
    root.mainloop()
