"""
view/fitts_super_tester_view.py — Panel de Administración para el Super Tester
=============================================================================
Provee el panel centralizado para:
- Visualizar todos los testers registrados en MongoDB.
- Crear nuevos testers y asignarles rol de 'tester' o 'super_tester'.
- Promover testers a Super Tester o revertir su rol.
- Eliminar testers.
- Supervisar los conjuntos de prueba y los resultados de evaluaciones en MongoDB.
"""

import threading
from datetime import datetime
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget, QWidget,
    QFrame, QMessageBox, QComboBox, QFormLayout, QSplitter
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QCursor
import qtawesome as qta

import db.fitts_db as fitts_db
import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts
from model.fitts_validadores import (
    primer_termino, validar_correo, mensaje_error_correo, fecha_local_str,
    validar_sin_caracteres_especiales,
)
from config.theme import (
    C, ESTILO_DIALOGO, PRIMARIO, PRIMARIO_HOVER, FONDO, CARD, BORDE,
    BORDE_FUERTE, TEXTO, TEXTO_SEC, TEXTO_TER, EXITO, ERROR, ADVERTENCIA,
    qss_card, qss_btn_primario, qss_btn_secundario, qss_btn_mini,
    qss_titulo, qss_subtitulo
)


class DialogoConfirmarEliminarConjunto(QDialog):
    """Confirmación propia (NO QMessageBox) para eliminar un conjunto de
    pruebas: patrón tarjeta con botón volver (←), VOLVER (reject) y
    ELIMINAR (accept)."""

    def __init__(self, nombre_conjunto: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Eliminar conjunto")
        self.setFixedSize(460, 250)
        self.setStyleSheet(ESTILO_DIALOGO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)

        # Fila superior con botón volver (cancelar)
        fila_top = QHBoxLayout()
        fila_top.setContentsMargins(0, 0, 0, 0)
        btn_back = QPushButton()
        btn_back.setIcon(qta.icon("fa5s.arrow-left", color=TEXTO))
        btn_back.setIconSize(QSize(16, 16))
        btn_back.setToolTip("Volver")
        btn_back.setObjectName("sec")
        btn_back.setFixedSize(40, 40)
        btn_back.setAutoDefault(False)
        btn_back.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_back.clicked.connect(self.reject)
        fila_top.addWidget(btn_back, alignment=Qt.AlignmentFlag.AlignLeft)
        fila_top.addStretch()
        lay.addLayout(fila_top)

        lbl = QLabel(f"¿Estás seguro de eliminar el conjunto «{nombre_conjunto}»?\n\n"
                     f"También se eliminarán las pruebas realizadas con este conjunto y no se podrán recuperar.")
        lbl.setStyleSheet(qss_titulo())
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lbl_adv = QLabel("Esta acción no se puede deshacer.")
        lbl_adv.setStyleSheet(qss_subtitulo())
        lbl_adv.setWordWrap(True)
        lbl_adv.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_adv)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("Volver")
        btn_volver.setObjectName("sec")
        btn_volver.setAutoDefault(False)
        btn_volver.clicked.connect(self.reject)
        btn_eliminar = QPushButton("Eliminar")
        btn_eliminar.setObjectName("btn_eliminar")
        btn_eliminar.setAutoDefault(False)
        btn_eliminar.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        fila.addSpacing(10)
        fila.addWidget(btn_eliminar)
        lay.addLayout(fila)


class DialogoCrearTesterModal(QDialog):
    """
    Formulario modal que permite al Super Tester dar de alta a un nuevo tester
    eligiendo si será tester regular o un nuevo super_tester.
    """
    def __init__(self, super_tester_actual: str, parent=None):
        super().__init__(parent)
        self.super_tester_actual = super_tester_actual
        self.setWindowTitle("Registrar Nuevo Tester")
        self.setFixedSize(460, 420)
        self.setStyleSheet(ESTILO_DIALOGO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.tester_creado = None
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 24)
        lay.setSpacing(14)

        lbl_t = QLabel("Nuevo Tester")
        lbl_t.setStyleSheet(qss_titulo())
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_t)

        lbl_s = QLabel("Ingresa los datos para registrar un evaluador en el sistema:")
        lbl_s.setStyleSheet(qss_subtitulo())
        lbl_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_s.setWordWrap(True)
        lay.addWidget(lbl_s)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.inp_nombre = QLineEdit()
        self.inp_nombre.setPlaceholderText("Ej: Juan Pérez")

        self.inp_usuario = QLineEdit()
        self.inp_usuario.setPlaceholderText("Ej: juan_tester")

        self.inp_correo = QLineEdit()
        self.inp_correo.setPlaceholderText("Ej: juan@unimayor.edu.co")

        self.inp_password = QLineEdit()
        self.inp_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_password.setPlaceholderText("Mínimo 4 caracteres")

        self.cmb_rol = QComboBox()
        self.cmb_rol.addItem("Tester Normal", "tester")
        self.cmb_rol.addItem("Super Tester (Super Admin)", "super_tester")

        form.addRow("Nombre:", self.inp_nombre)
        form.addRow("Usuario:", self.inp_usuario)
        form.addRow("Correo:", self.inp_correo)
        form.addRow("Contraseña:", self.inp_password)
        form.addRow("Rol asignado:", self.cmb_rol)

        lay.addLayout(form)
        lay.addStretch()

        fila_botones = QHBoxLayout()
        fila_botones.setSpacing(12)

        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.setAutoDefault(False)
        btn_cancelar.clicked.connect(self.reject)

        btn_guardar = QPushButton("Crear Tester")
        btn_guardar.setStyleSheet(qss_btn_primario())
        btn_guardar.setDefault(True)
        btn_guardar.setAutoDefault(True)
        btn_guardar.clicked.connect(self._guardar)

        fila_botones.addWidget(btn_cancelar)
        fila_botones.addStretch()
        fila_botones.addWidget(btn_guardar)
        lay.addLayout(fila_botones)

        # Enter en cualquier campo ejecuta la acción primaria (Crear Tester)
        for inp in (self.inp_nombre, self.inp_usuario, self.inp_correo, self.inp_password):
            inp.returnPressed.connect(self._guardar)

    def _guardar(self):
        nombre = self.inp_nombre.text().strip()
        usuario = self.inp_usuario.text().strip()
        correo = self.inp_correo.text().strip()
        password = self.inp_password.text().strip()
        rol = self.cmb_rol.currentData()

        if not nombre:
            fitts_toast.mostrar_toast(self, "DEBES INGRESAR EL NOMBRE DEL TESTER", exito=False)
            return
        if not validar_sin_caracteres_especiales(nombre, permitir_numeros=False):
            fitts_toast.mostrar_toast(self, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL NOMBRE", exito=False)
            return
        if len(nombre) > 255:
            fitts_toast.mostrar_toast(self, "EL NOMBRE NO DEBE SUPERAR LOS 255 CARACTERES", exito=False)
            return
        if not correo:
            fitts_toast.mostrar_toast(self, "DEBES INGRESAR EL CORREO ELECTRÓNICO DEL TESTER", exito=False)
            return
        if not validar_correo(correo):
            fitts_toast.mostrar_toast(self, mensaje_error_correo(), exito=False)
            return
        if not usuario:
            fitts_toast.mostrar_toast(self, "DEBES INGRESAR UN NOMBRE DE USUARIO", exito=False)
            return
        if not validar_sin_caracteres_especiales(usuario, permitir_numeros=True):
            fitts_toast.mostrar_toast(self, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL USUARIO", exito=False)
            return
        if len(usuario) < 3:
            fitts_toast.mostrar_toast(self, "EL USUARIO DEBE TENER AL MENOS 3 CARACTERES", exito=False)
            return
        if not password or len(password) < 4:
            fitts_toast.mostrar_toast(self, "LA CONTRASEÑA DEBE TENER AL MENOS 4 CARACTERES", exito=False)
            return

        try:
            nuevo_doc = fitts_db.registrar_tester(
                usuario=usuario,
                contrasena=password,
                nombre=nombre,
                correo=correo,
                rol=rol,
                creado_por=self.super_tester_actual
            )
            self.tester_creado = nuevo_doc
            fitts_toast.mostrar_toast(self, f"TESTER '{usuario}' CREADO CORRECTAMENTE")
            self.accept()
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR AL CREAR TESTER:\n{exc}", exito=False)


class DialogoPanelSuperTester(QDialog):
    """
    Panel centralizado de administración para el Super Tester.
    """
    # Entrega los datos consultados en MongoDB desde el hilo de fondo:
    # (testers, conjuntos, sesiones) o la excepción capturada.
    datos_cargados = pyqtSignal(object)

    def __init__(self, datos_super_tester: dict, parent=None):
        super().__init__(parent)
        self.super_tester = datos_super_tester or {}
        self.usuario_actual = self.super_tester.get("usuario", "super_tester")
        self.setWindowTitle("Fitts Lab — Panel de Super Administrador")
        self.resize(1080, 680)
        self.setMinimumSize(920, 580)
        self.setStyleSheet(ESTILO_DIALOGO)

        self.testers_lista = []
        self.conjuntos_lista = []
        self.sesiones_lista = []

        self.datos_cargados.connect(self._aplicar_datos)
        self._build_ui()
        self._recargar_todo()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 20)
        lay.setSpacing(14)

        # 1. Cabecera
        header = QHBoxLayout()
        lbl_logo = QLabel()
        lbl_logo.setPixmap(icono_fitts().pixmap(36, 36))
        header.addWidget(lbl_logo)

        titulos_box = QVBoxLayout()
        titulos_box.setSpacing(2)
        lbl_tit = QLabel("Panel de Super Administrador")
        lbl_tit.setStyleSheet(qss_titulo())
        titulos_box.addWidget(lbl_tit)

        nombre_sup = primer_termino(self.super_tester.get("nombre") or self.usuario_actual)
        lbl_sub = QLabel(f"Usuario actual: {nombre_sup}")
        lbl_sub.setStyleSheet(f"color:{PRIMARIO}; font-size:12px; font-weight:700;")
        titulos_box.addWidget(lbl_sub)
        header.addLayout(titulos_box)

        header.addStretch()

        btn_cerrar = QPushButton(" Volver")
        btn_cerrar.setIcon(qta.icon("fa5s.arrow-left", color=TEXTO))
        btn_cerrar.setIconSize(QSize(16, 16))
        btn_cerrar.setObjectName("sec")
        btn_cerrar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_cerrar.clicked.connect(self.accept)
        header.addWidget(btn_cerrar)

        lay.addLayout(header)

        # 2. Tarjetas resumen (KPIs)
        kpis_layout = QHBoxLayout()
        kpis_layout.setSpacing(12)

        self.card_testers = self._crear_kpi_card("TESTERS REGISTRADOS", "—", C['azul'])
        self.card_conjuntos = self._crear_kpi_card("CONJUNTOS DE PRUEBA", "—", C['naranja'])
        self.card_sesiones = self._crear_kpi_card("SESIONES EVALUADAS", "—", C['verde'])

        kpis_layout.addWidget(self.card_testers)
        kpis_layout.addWidget(self.card_conjuntos)
        kpis_layout.addWidget(self.card_sesiones)
        lay.addLayout(kpis_layout)

        # 3. Pestañas principales
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{
                border: 1px solid {BORDE};
                border-radius: 8px;
                background-color: {CARD};
                top: -1px;
            }}
            QTabBar::tab {{
                background-color: {FONDO};
                color: {TEXTO_SEC};
                font-family: 'Inter';
                font-size: 13px;
                font-weight: 700;
                padding: 10px 24px;
                margin-right: 4px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                border: 1px solid {BORDE};
                border-bottom: none;
            }}
            QTabBar::tab:selected {{
                background-color: {CARD};
                color: {PRIMARIO};
                border-color: {BORDE};
            }}
            QTabBar::tab:hover:!selected {{
                background-color: #EBF2FA;
            }}
        """)

        # Pestaña 1: Testers
        tab_testers = self._crear_tab_testers()
        self.tabs.addTab(
            tab_testers,
            qta.icon("fa5s.users", color=TEXTO_SEC),
            "Gestión de Testers",
        )

        # Pestaña 2: Pruebas y Resultados
        tab_pruebas = self._crear_tab_pruebas()
        self.tabs.addTab(
            tab_pruebas,
            qta.icon("fa5s.chart-bar", color=TEXTO_SEC),
            "Monitoreo de Pruebas",
        )

        lay.addWidget(self.tabs, 1)

    def _crear_kpi_card(self, titulo: str, valor_ini: str, color_acento: str) -> QFrame:
        card = QFrame()
        card.setFixedHeight(52)
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border: none;
                border-radius: 8px;
            }}
        """)
        c_lay = QHBoxLayout(card)
        c_lay.setContentsMargins(14, 8, 14, 8)
        c_lay.setSpacing(10)

        lbl_t = QLabel(titulo)
        lbl_t.setStyleSheet(f"color:{TEXTO_SEC}; font-size:11px; font-weight:700; letter-spacing:1px; border:none;")
        c_lay.addWidget(lbl_t)

        lbl_v = QLabel(valor_ini)
        lbl_v.setObjectName("lbl_valor")
        lbl_v.setStyleSheet(f"color:{TEXTO}; font-size:15px; font-weight:800; border:none;")
        c_lay.addWidget(lbl_v)
        c_lay.addStretch()
        return card

    def _actualizar_kpi(self, card: QFrame, valor: str):
        lbl = card.findChild(QLabel, "lbl_valor")
        if lbl:
            lbl.setText(str(valor))

    def _crear_tab_testers(self) -> QWidget:
        widget = QWidget()
        lay = QVBoxLayout(widget)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        # Barra de acciones de testers
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.inp_buscar_tester = QLineEdit()
        self.inp_buscar_tester.setPlaceholderText("Buscar por usuario, nombre o correo...")
        self.inp_buscar_tester.setFixedWidth(280)
        self.inp_buscar_tester.textChanged.connect(self._filtrar_tabla_testers)
        toolbar.addWidget(self.inp_buscar_tester)

        toolbar.addStretch()

        btn_crear = QPushButton(" Crear Nuevo Tester")
        btn_crear.setIcon(qta.icon("fa5s.user-plus", color="#FFFFFF"))
        btn_crear.setIconSize(QSize(14, 14))
        btn_crear.setStyleSheet(qss_btn_primario())
        btn_crear.clicked.connect(self._abrir_crear_tester)
        toolbar.addWidget(btn_crear)

        btn_cambiar_rol = QPushButton(" Cambiar Rol (Promover / Degradar)")
        btn_cambiar_rol.setIcon(qta.icon("fa5s.user-shield", color=TEXTO))
        btn_cambiar_rol.setIconSize(QSize(14, 14))
        btn_cambiar_rol.setObjectName("sec")
        btn_cambiar_rol.clicked.connect(self._cambiar_rol_seleccionado)
        toolbar.addWidget(btn_cambiar_rol)

        btn_eliminar = QPushButton(" Eliminar")
        btn_eliminar.setIcon(qta.icon("fa5s.trash-alt", color=ERROR))
        btn_eliminar.setIconSize(QSize(14, 14))
        btn_eliminar.setObjectName("btn_eliminar")
        btn_eliminar.setStyleSheet(f"""
            QPushButton#btn_eliminar {{
                background-color: {CARD};
                color: {ERROR};
                border: 3px solid #EDB4B4;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 13px;
                font-weight: 700;
            }}
            QPushButton#btn_eliminar:hover {{
                background-color: {CARD};
                border-color: {ERROR};
                color: {ERROR};
            }}
        """)
        btn_eliminar.clicked.connect(self._eliminar_tester_seleccionado)
        toolbar.addWidget(btn_eliminar)

        btn_refrescar = QPushButton()
        btn_refrescar.setIcon(qta.icon("fa5s.sync-alt", color=TEXTO))
        btn_refrescar.setIconSize(QSize(14, 14))
        btn_refrescar.setToolTip("Actualizar listado")
        btn_refrescar.setObjectName("sec")
        btn_refrescar.setFixedWidth(46)
        btn_refrescar.clicked.connect(self._recargar_todo)
        toolbar.addWidget(btn_refrescar)

        lay.addLayout(toolbar)

        # Tabla de testers
        self.tabla_testers = QTableWidget()
        self.tabla_testers.setColumnCount(7)
        self.tabla_testers.setHorizontalHeaderLabels([
            "Usuario", "Nombre", "Correo", "Rol", "Creado Por", "Fecha de Registro", "Último Acceso"
        ])
        header = self.tabla_testers.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_testers.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla_testers.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        lay.addWidget(self.tabla_testers, 1)

        return widget

    def _crear_tab_pruebas(self) -> QWidget:
        widget = QWidget()
        lay = QVBoxLayout(widget)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        splitter = QSplitter(Qt.Orientation.Vertical)

        # Panel 1: Conjuntos de tareas creados
        panel_conjuntos = QWidget()
        pc_lay = QVBoxLayout(panel_conjuntos)
        pc_lay.setContentsMargins(0, 0, 0, 0)
        pc_lay.setSpacing(6)

        lbl_c = QLabel("Conjuntos de Pruebas Creados en MongoDB")
        lbl_c.setStyleSheet(qss_subtitulo())
        pc_lay.addWidget(lbl_c)

        self.tabla_conjuntos = QTableWidget()
        self.tabla_conjuntos.setColumnCount(5)
        self.tabla_conjuntos.setHorizontalHeaderLabels([
            "Nombre del Conjunto", "Creado Por", "N° de Tareas", "Fecha de Creación", "Opciones"
        ])
        header_conj = self.tabla_conjuntos.horizontalHeader()
        header_conj.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header_conj.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_conjuntos.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla_conjuntos.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabla_conjuntos.itemSelectionChanged.connect(self._al_seleccionar_conjunto)
        # Filas 5 px más altas para que el botón de opciones se vea completo
        header_v = self.tabla_conjuntos.verticalHeader()
        header_v.setDefaultSectionSize(header_v.defaultSectionSize() + 5)
        pc_lay.addWidget(self.tabla_conjuntos)
        splitter.addWidget(panel_conjuntos)

        # Panel 2: Sesiones ejecutadas por usuarios
        panel_sesiones = QWidget()
        ps_lay = QVBoxLayout(panel_sesiones)
        ps_lay.setContentsMargins(0, 8, 0, 0)
        ps_lay.setSpacing(6)

        lbl_s = QLabel("Pruebas Realizadas por Usuarios")
        lbl_s.setStyleSheet(qss_subtitulo())
        ps_lay.addWidget(lbl_s)

        self.tabla_sesiones = QTableWidget()
        self.tabla_sesiones.setColumnCount(6)
        self.tabla_sesiones.setHorizontalHeaderLabels([
            "Fecha", "Usuario Evaluado", "Correo", "Conjunto Evaluado", "Tareas", "MT Real Promedio"
        ])
        self.tabla_sesiones.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla_sesiones.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        ps_lay.addWidget(self.tabla_sesiones)
        splitter.addWidget(panel_sesiones)

        splitter.setSizes([220, 220])
        lay.addWidget(splitter, 1)

        return widget

    def _recargar_todo(self):
        """Consulta MongoDB en un hilo de fondo para no congelar la UI."""
        self._actualizar_kpi(self.card_testers, "…")
        self._actualizar_kpi(self.card_conjuntos, "…")
        self._actualizar_kpi(self.card_sesiones, "…")

        def _work():
            try:
                datos = (
                    fitts_db.listar_testers(),
                    fitts_db.listar_conjuntos_resumen(),
                    fitts_db.listar_sesiones_resultados(),
                )
            except Exception as exc:
                datos = exc
            self.datos_cargados.emit(datos)

        threading.Thread(target=_work, daemon=True).start()

    def _aplicar_datos(self, datos):
        if isinstance(datos, Exception):
            fitts_toast.mostrar_toast(self, f"ERROR AL CARGAR DATOS:\n{datos}", exito=False)
            return

        self.testers_lista, self.conjuntos_lista, self.sesiones_lista = datos
        try:
            total_testers = len(self.testers_lista)
            total_supers = sum(1 for t in self.testers_lista if t.get("rol") == "super_tester")
            self._actualizar_kpi(
                self.card_testers,
                f"{total_testers}  ({total_supers} super)"
            )
            self._actualizar_kpi(self.card_conjuntos, str(len(self.conjuntos_lista)))
            self._actualizar_kpi(self.card_sesiones, str(len(self.sesiones_lista)))

            self._poblar_tabla_testers(self.testers_lista)
            self._poblar_tablas_pruebas()
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR AL CARGAR DATOS:\n{exc}", exito=False)

    def _poblar_tabla_testers(self, testers):
        self.tabla_testers.setRowCount(0)
        for row, t in enumerate(testers):
            self.tabla_testers.insertRow(row)

            fecha_c = t.get("creado_en")
            f_creado = fecha_local_str(fecha_c)

            fecha_a = t.get("ultimo_acceso")
            f_acceso = fecha_local_str(fecha_a)

            rol = t.get("rol", "tester")
            es_super = (rol == "super_tester")

            valores = [
                t.get("usuario", ""),
                t.get("nombre", ""),
                t.get("correo", "") or "—",
                "Super Tester" if es_super else "Tester",
                t.get("creado_por", "—"),
                f_creado,
                f_acceso or "—"
            ]

            for col, val in enumerate(valores):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if col in (0, 3, 4, 5, 6):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 3:
                    if es_super:
                        item.setForeground(QColor(PRIMARIO))
                        f = item.font()
                        f.setBold(True)
                        item.setFont(f)
                    else:
                        item.setForeground(QColor(TEXTO_SEC))
                self.tabla_testers.setItem(row, col, item)

    def _filtrar_tabla_testers(self, texto: str):
        q = texto.strip().lower()
        if not q:
            self._poblar_tabla_testers(self.testers_lista)
            return

        filtrados = [
            t for t in self.testers_lista
            if q in str(t.get("usuario", "")).lower()
            or q in str(t.get("nombre", "")).lower()
            or q in str(t.get("correo", "")).lower()
            or q in str(t.get("rol", "")).lower()
        ]
        self._poblar_tabla_testers(filtrados)

    def _poblar_tablas_pruebas(self):
        self._poblar_tabla_conjuntos()
        self._poblar_tabla_sesiones()

    def _poblar_tabla_conjuntos(self):
        self.tabla_conjuntos.blockSignals(True)
        self.tabla_conjuntos.setRowCount(0)
        for row, c in enumerate(self.conjuntos_lista):
            self.tabla_conjuntos.insertRow(row)
            fecha = c.get("creado_en")
            f_str = fecha_local_str(fecha)

            valores = [
                c.get("nombre", "Sin nombre"),
                c.get("creado_por", "—"),
                f"{c.get('num_tareas', 0)} tareas",
                f_str
            ]
            for col, val in enumerate(valores):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if col in (1, 2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla_conjuntos.setItem(row, col, item)

            # Columna Opciones: eliminar el conjunto (botón centrado en la celda)
            btn_del = QPushButton()
            btn_del.setIcon(qta.icon("fa5s.trash-alt", color="#FFFFFF"))
            btn_del.setIconSize(QSize(12, 12))
            btn_del.setToolTip("Eliminar conjunto")
            btn_del.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_del.setStyleSheet(qss_btn_mini(C['rojo'], C['rojo']))
            btn_del.clicked.connect(lambda _=False, conj=c: self._eliminar_conjunto_click(conj))
            celda = QWidget()
            celda.setStyleSheet("background: transparent;")
            celda_lay = QHBoxLayout(celda)
            celda_lay.setContentsMargins(0, 0, 0, 0)
            celda_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            celda_lay.addWidget(btn_del)
            self.tabla_conjuntos.setCellWidget(row, 4, celda)
        self.tabla_conjuntos.blockSignals(False)

    def _al_seleccionar_conjunto(self):
        """Filtra la tabla de sesiones según el conjunto seleccionado.
        Sin selección, muestra todas las sesiones."""
        nombre = None
        filas = self.tabla_conjuntos.selectionModel().selectedRows()
        if filas:
            item_nombre = self.tabla_conjuntos.item(filas[0].row(), 0)
            if item_nombre:
                nombre = item_nombre.text()
        self._poblar_tabla_sesiones(nombre)

    def _poblar_tabla_sesiones(self, filtro_conjunto: str = None):
        sesiones = self.sesiones_lista
        if filtro_conjunto:
            sesiones = [
                s for s in self.sesiones_lista
                if str(s.get("conjunto_nombre", "—")) == filtro_conjunto
            ]
        self.tabla_sesiones.setRowCount(0)
        for row, s in enumerate(sesiones):
            self.tabla_sesiones.insertRow(row)
            fecha = s.get("fecha")
            f_str = fecha_local_str(fecha)
            resumen = s.get("resumen", {})
            total_t = resumen.get("total_tareas", len(s.get("resultados", [])))

            mt_prom = float(resumen.get('mt_real_promedio') or 0.0)
            valores = [
                f_str,
                s.get("usuario", "Anónimo"),
                s.get("correo", "—") or "—",
                s.get("conjunto_nombre", "—"),
                str(total_t),
                f"{mt_prom:.1f} ms"
            ]
            for col, val in enumerate(valores):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if col in (0, 4, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla_sesiones.setItem(row, col, item)

    def _eliminar_conjunto_click(self, conjunto: dict):
        """Elimina un conjunto de pruebas de MongoDB previa confirmación."""
        nombre = conjunto.get("nombre", "Sin nombre")
        dlg = DialogoConfirmarEliminarConjunto(nombre, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            fitts_db.eliminar_conjunto(str(conjunto.get("_id")))
            fitts_toast.mostrar_toast(self, f"CONJUNTO '{nombre}' Y SUS PRUEBAS ELIMINADOS CON ÉXITO")
            self._recargar_todo()
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR AL ELIMINAR CONJUNTO:\n{exc}", exito=False)

    def _abrir_crear_tester(self):
        dlg = DialogoCrearTesterModal(super_tester_actual=self.usuario_actual, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._recargar_todo()

    def _get_tester_seleccionado(self) -> dict | None:
        filas = self.tabla_testers.selectionModel().selectedRows()
        if not filas:
            fitts_toast.mostrar_toast(self, "SELECCIONA UN TESTER DE LA TABLA", exito=False)
            return None
        row = filas[0].row()
        item_usuario = self.tabla_testers.item(row, 0)
        if not item_usuario:
            return None
        usr = item_usuario.text()
        for t in self.testers_lista:
            if t.get("usuario") == usr:
                return t
        return None

    def _cambiar_rol_seleccionado(self):
        t = self._get_tester_seleccionado()
        if not t:
            return

        usuario = t.get("usuario")
        rol_actual = t.get("rol", "tester")
        nuevo_rol = "tester" if rol_actual == "super_tester" else "super_tester"
        nuevo_rol_txt = "Tester Normal" if nuevo_rol == "tester" else "Super Tester (Admin)"

        resp = QMessageBox.question(
            self,
            "Confirmar Cambio de Rol",
            f"¿Deseas cambiar el rol del usuario '{usuario}' a '{nuevo_rol_txt}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            fitts_db.actualizar_rol_tester(usuario, nuevo_rol)
            fitts_toast.mostrar_toast(self, f"ROL DE '{usuario}' CAMBIADO A {nuevo_rol.upper()}")
            self._recargar_todo()
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR AL CAMBIAR ROL:\n{exc}", exito=False)

    def _eliminar_tester_seleccionado(self):
        t = self._get_tester_seleccionado()
        if not t:
            return

        usuario = t.get("usuario")
        if usuario == self.usuario_actual:
            fitts_toast.mostrar_toast(self, "NO PUEDES ELIMINAR TU PROPIA CUENTA ACTIVA", exito=False)
            return

        resp = QMessageBox.question(
            self,
            "Confirmar Eliminación",
            f"¿Estás seguro de eliminar permanentemente al tester '{usuario}'?\nEsta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            fitts_db.eliminar_tester(usuario)
            fitts_toast.mostrar_toast(self, f"TESTER '{usuario}' ELIMINADO CON ÉXITO")
            self._recargar_todo()
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR AL ELIMINAR TESTER:\n{exc}", exito=False)
