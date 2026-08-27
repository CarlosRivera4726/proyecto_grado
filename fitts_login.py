from datetime import datetime
import re
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QSpinBox, QComboBox, QDateEdit, QFormLayout, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, QDate, QSize
from PyQt6.QtGui import QFont, QCursor

import fitts_toast
from fitts_icono import icono_volver, icono_avanzar
from config.theme import (
    ESTILO_DIALOGO, PRIMARIO, FONDO, ERROR, EXITO, TEXTO,
    qss_titulo, qss_subtitulo, qss_mensaje_card,
)

_ESTILO = ESTILO_DIALOGO


class BotonVolver(QPushButton):
    """Botón de retroceso estándar: icono lineal centrado, 40x40,
    transparente con hover claro e icono primario al pasar el cursor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("btn_back")
        self.setToolTip("Volver")
        self.setFixedSize(40, 40)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._ico = icono_volver("#111827")
        self._ico_h = icono_volver(PRIMARIO)
        self.setIcon(self._ico)
        self.setIconSize(QSize(24, 24))

    def enterEvent(self, e):
        self.setIcon(self._ico_h)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.setIcon(self._ico)
        super().leaveEvent(e)


def _fila_back(lay, on_click):
    """Fila superior con botón volver estándar (izquierda, 40x40)."""
    top = QHBoxLayout()
    top.setContentsMargins(0, 0, 0, 0)
    btn = BotonVolver()
    btn.clicked.connect(on_click)
    top.addWidget(btn, alignment=Qt.AlignmentFlag.AlignLeft)
    top.addStretch()
    lay.addLayout(top)
    return btn


def _icono_avanzar():
    """Icono de avance (suffix) a color de texto, 16x16."""
    return icono_avanzar(TEXTO, 40)


def _suffix_avanzar(btn):
    """Añade flecha de avance como sufijo (texto izq, icono der)."""
    btn.setIcon(_icono_avanzar())
    btn.setIconSize(QSize(18, 18))
    btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)



class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fitts Lab — Iniciar Sesión")
        self.setFixedSize(450, 480)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.datos_usuario = {}
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 20, 32, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_t = QLabel("Iniciar Sesión")
        lbl_t.setStyleSheet(qss_titulo())
        lay.addWidget(lbl_t)

        # ── Botones ──
        btn_cancelar = QPushButton("Atrás")
        lbl_s.setWordWrap(True)
        lay.addWidget(lbl_s)

        form_lay = QFormLayout()
        form_lay.setSpacing(10)
        form_lay.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # Configurar campos
        self.inp_nombre = QLineEdit()
        self.inp_apellido = QLineEdit()
        self.inp_edad = QSpinBox()
        self.inp_edad.setRange(0, 120)
        self.inp_edad.setValue(20)
        self.inp_edad.setStyleSheet(self.inp_nombre.styleSheet())
        
        self.cmb_escolaridad = QComboBox()
        self.cmb_escolaridad.addItems(["Primaria", "Secundaria", "Pregrado", "Posgrado", "Otro"])

        self.inp_correo = QLineEdit()
        self.inp_sitioweb = QLineEdit()

        self.cmb_navegador = QComboBox()
        self.cmb_navegador.addItems(["Chrome", "Firefox", "Edge", "Safari", "Opera", "Otro"])
        
        self.inp_fecha = QDateEdit()
        self.inp_fecha.setDate(QDate.currentDate())
        self.inp_fecha.setDisplayFormat("dd/MM/yyyy")
        self.inp_fecha.setCalendarPopup(True)

        form_lay.addRow("Nombre:", self.inp_nombre)
        form_lay.addRow("Apellido:", self.inp_apellido)
        form_lay.addRow("Edad:", self.inp_edad)
        form_lay.addRow("Escolaridad:", self.cmb_escolaridad)
        form_lay.addRow("Correo:", self.inp_correo)
        form_lay.addRow("Sitio web:", self.inp_sitioweb)
        form_lay.addRow("Navegador:", self.cmb_navegador)
        form_lay.addRow("Fecha:", self.inp_fecha)
        
        lay.addLayout(form_lay)

        lbl_s = QLabel("Ingresa tus datos para continuar.")
        lbl_s.setStyleSheet(qss_subtitulo())
        lay.addWidget(lbl_s)

        fila = QHBoxLayout()
        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)
        btn_entrar = QPushButton("Entrar")
        _suffix_avanzar(btn_entrar)
        btn_entrar.clicked.connect(self._aceptar)
        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_entrar)
        lay.addLayout(fila)

    def _aceptar(self):
        nombre = self.inp_nombre.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self.parent() or self, "DEBE INGRESAR EL NOMBRE DEL USUARIO PARA CONTINUAR", exito=False)
            self.inp_nombre.setStyleSheet(self.inp_nombre.styleSheet() + f"border-color:{ERROR};")
            return
        
        self.datos_usuario = {
            "nombre": nombre,
            "apellido": self.inp_apellido.text().strip(),
            "edad": self.inp_edad.value(),
            "escolaridad": self.cmb_escolaridad.currentText(),
            "correo": self.inp_correo.text().strip(),
            "sitio_web": self.inp_sitioweb.text().strip(),
            "navegador": self.cmb_navegador.currentText(),
            "fecha_evaluacion": self.inp_fecha.date().toString(Qt.DateFormat.ISODate)
        }
        self.accept()


class SelectorConjuntoDialog(QDialog):
    def __init__(self, conjuntos: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleccionar Conjunto de Prueba")
        self.setMinimumSize(540, 440)
        self.setStyleSheet(_ESTILO)
        self.conjuntos = conjuntos
        self.conjunto_id_seleccionado = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 20)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("Selecciona el conjunto de tareas a ejecutar:")
        lbl.setStyleSheet(qss_titulo())
        lay.addWidget(lbl)

        self.lista = QListWidget()
        self.lista.itemDoubleClicked.connect(self._aceptar)
        for c in self.conjuntos:
            fecha = c.get("creado_en")
            fecha_str = (
                fecha.strftime("%d/%m/%Y %H:%M")
                if isinstance(fecha, datetime)
                else str(fecha)[:16]
            )
            item = QListWidgetItem(
                f"  {c.get('nombre', 'Sin nombre')}\n"
                f"  Creado por: {c.get('creado_por', '?')}  |  {fecha_str}"
            )
            item.setData(Qt.ItemDataRole.UserRole, str(c["_id"]))
            item.setFont(QFont("Inter", 11))
            self.lista.addItem(item)
        if self.conjuntos:
            self.lista.setCurrentRow(0)
        lay.addWidget(self.lista, 1)

        fila = QHBoxLayout()
        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)
        btn_sel = QPushButton("Cargar conjunto")
        _suffix_avanzar(btn_sel)
        btn_sel.clicked.connect(self._aceptar)
        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_sel)
        lay.addLayout(fila)

    def _aceptar(self):
        item = self.lista.currentItem()
        if not item:
            fitts_toast.mostrar_toast(
                self.parent() or self, "SELECCIONA UN CONJUNTO PARA CONTINUAR", exito=False)
            return
        self.conjunto_id_seleccionado = item.data(Qt.ItemDataRole.UserRole)
        self.accept()


class DialogoInfoTiempo(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Información")
        self.setFixedSize(500, 300)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_nom = QLabel("Información de tiempo")
        lbl_nom.setStyleSheet(qss_titulo())
        lay.addWidget(lbl_nom)

        lbl_msg = QLabel(
            "Cuando inicies una tarea, habrá un contador de 3 segundos antes de iniciar, si te demoras más de 1 minuto realizando la tarea la aplicación detendrá la prueba automáticamente, si esto pasa puedes repetir la tarea o ir a la siguiente"
        )
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(qss_mensaje_card())
        lay.addWidget(lbl_msg)

        lay.addStretch()
        fila = QHBoxLayout()
        fila.addStretch()
        btn_aceptar = QPushButton("Aceptar")
        _suffix_avanzar(btn_aceptar)
        btn_aceptar.clicked.connect(self.accept)
        fila.addWidget(btn_aceptar)
        lay.addLayout(fila)


class DialogoTiempoAgotado(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tiempo agotado")
        self.setFixedSize(460, 260)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_nom = QLabel("Tiempo máximo")
        lbl_nom.setStyleSheet(qss_titulo())
        lay.addWidget(lbl_nom)

        lbl_msg = QLabel("Se ha terminado el tiempo máximo para completar la tarea")
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(qss_mensaje_card())
        lay.addWidget(lbl_msg)

        lay.addStretch()
        fila = QHBoxLayout()
        fila.addStretch()
        btn_ok = QPushButton("Aceptar")
        btn_ok.clicked.connect(self.accept)
        fila.addWidget(btn_ok)
        lay.addLayout(fila)


class DialogoFinalizado(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Finalizado")
        self.setFixedSize(500, 300)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_main = QLabel("¡Has finalizado con éxito todas las tareas!")
        lbl_main.setStyleSheet("font-size:18px; font-weight:800; color:#111827;")
        lbl_main.setWordWrap(True)
        lay.addWidget(lbl_main)

        lbl_sub = QLabel("Por favor indícale a la persona encargada que has finalizado.")
        lbl_sub.setStyleSheet(qss_subtitulo())
        lbl_sub.setWordWrap(True)
        lay.addWidget(lbl_sub)

        lay.addStretch()
        fila = QHBoxLayout()
        fila.addStretch()
        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.clicked.connect(self.accept)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)


class DescripcionCountdownDialog(QDialog):
    def __init__(self, tarea_nombre: str, descripcion: str, segundos: int = 5, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Instrucciones de la Tarea")
        self.setFixedSize(500, 320)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._segundos_total = segundos
        self._restantes = segundos
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._build(tarea_nombre, descripcion)

    def showEvent(self, e):
        super().showEvent(e)
        # Auto-iniciar cuenta regresiva al mostrar
        QTimer.singleShot(0, self._iniciar_cuenta)

    def _build(self, nombre, descripcion):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.lbl_countdown = QLabel("")
        self.lbl_countdown.setStyleSheet(
            f"font-size:120px;font-weight:800;color:{PRIMARIO};background:{FONDO};"
        )
        self.lbl_countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.lbl_countdown)

    def _iniciar_cuenta(self):
        self._restantes = self._segundos_total
        self.lbl_countdown.setText(str(self._restantes))
        self.lbl_countdown.show()
        self._timer.start(1000)

    def _tick(self):
        self._restantes -= 1
        if self._restantes <= 0:
            self._timer.stop()
            self.accept()
        else:
            self.lbl_countdown.setText(str(self._restantes))


class DialogoRegistrarPrueba(QDialog):
    """
    Ventana "REGISTRAR PRUEBA": pide el nombre de la prueba al tester
    antes de usar el dashboard. Resultado via self.nombre ("" si canceló).
    """

    _ESTILO_MODAL = ESTILO_DIALOGO

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tester — Registrar prueba")
        self.setFixedSize(440, 265)
        self.setStyleSheet(self._ESTILO_MODAL)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.nombre = ""
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("Registrar prueba")
        lbl.setStyleSheet(qss_titulo())
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        sub = QLabel("Ingresa el nombre de la prueba: este nombre identificará\nlas métricas guardadas en MongoDB.")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        self.inp = QLineEdit()
        self.inp.setPlaceholderText("Ej: Prueba página principal v1")
        self.inp.returnPressed.connect(self._siguiente)
        lay.addWidget(self.inp)

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.setFixedWidth(170)
        btn_cancelar.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.setFixedWidth(170)
        btn_sig.clicked.connect(self._siguiente)

        fila.addWidget(btn_cancelar)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

        self.inp.setFocus()

    def _siguiente(self):
        nombre = self.inp.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self.parent() or self, "DEBE INGRESAR UN NOMBRE PRUEBA PARA PODER CONTINUAR", exito=False)
            return
        self.nombre = nombre
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO CARGAR DATOS — INICIO DEL FLUJO USUARIO
# ─────────────────────────────────────────────────────────────────────────────
class DialogoCargarDatos(QDialog):
    """Primera pantalla del flujo usuario: CARGAR DATOS desde JSON o MongoDB.
    ← → reject (volver al inicio). SIGUIENTE → accept (exige datos cargados)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cargar Datos")
        self.setFixedSize(560, 340)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(14)
        _fila_back(lay, self.reject)

        lbl = QLabel("Cargar datos")
        lbl.setStyleSheet(qss_titulo())
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        cent = QVBoxLayout()
        cent.setSpacing(14)
        cent.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_json = QPushButton("Cargar conjunto desde JSON")
        btn_json.setFixedWidth(340)
        btn_json.clicked.connect(self._cargar_json)
        cent.addWidget(btn_json)

        btn_mongo = QPushButton("Seleccionar conjunto desde MongoDB")
        btn_mongo.setFixedWidth(340)
        btn_mongo.clicked.connect(self._cargar_mongo)
        cent.addWidget(btn_mongo)

        lay.addLayout(cent, 1)

        fila = QHBoxLayout()
        fila.addStretch()
        self.btn_siguiente = QPushButton("Siguiente")
        _suffix_avanzar(self.btn_siguiente)
        self.btn_siguiente.clicked.connect(self._siguiente)
        fila.addWidget(self.btn_siguiente)
        lay.addLayout(fila)

    def _cargar_json(self):
        parent = self.parent()
        if not hasattr(parent, "_cargar_json"):
            return
        destino = parent or self
        resultado = parent._cargar_json()
        if resultado is True:
            fitts_toast.mostrar_toast(
                destino, "DATOS CARGADOS CON ÉXITO DESDE JSON")
        elif resultado is None and not parent.tareas:
            fitts_toast.mostrar_toast(
                destino, "NO SE CARGARON DATOS", exito=False)

    def _cargar_mongo(self):
        parent = self.parent()
        if not hasattr(parent, "_cargar_mongodb"):
            return
        destino = parent or self
        resultado = parent._cargar_mongodb()
        if resultado is True:
            fitts_toast.mostrar_toast(
                destino, "DATOS CARGADOS CON ÉXITO DESDE MONGODB")
        elif resultado is None and not parent.tareas:
            fitts_toast.mostrar_toast(
                destino, "NO SE CARGARON DATOS", exito=False)

    def _siguiente(self):
        parent = self.parent()
        destino = parent or self
        if not parent or not parent.tareas:
            fitts_toast.mostrar_toast(
                destino,
                "PRIMERO DEBES CARGAR UN CONJUNTO DESDE JSON O MONGODB",
                exito=False)
            return
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO DE INICIO DEL TESTER: ¿Registrar o Importar conjunto?
# ─────────────────────────────────────────────────────────────────────────────
class DialogInicioTester(QDialog):
    """
    Aparece al abrir el módulo Tester.
    Resultado via self.eleccion:
      'importar'  → el usuario quiere cargar un JSON existente
      'registrar' → el usuario quiere empezar desde cero
      None        → cerró sin elegir (volver al inicio)
    """

    # Estilo propio del diálogo (usa el tema centralizado)
    _ESTILO_MODAL = ESTILO_DIALOGO

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tester — Inicio")
        self.setFixedSize(460, 200)
        self.setStyleSheet(self._ESTILO_MODAL)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.eleccion = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(16)

        # Fila superior: botón volver + (vacío)
        _fila_back(lay, self.reject)

        # Pregunta central
        lbl = QLabel("¿Deseas registrar o\nimportar un conjunto ya existente?")
        lbl.setStyleSheet(qss_titulo())
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

        # Fila de botones de acción
        fila_btn = QHBoxLayout()
        fila_btn.setSpacing(20)
        fila_btn.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_importar = QPushButton("Importar")
        btn_importar.setObjectName("sec")
        btn_importar.setFixedWidth(170)
        btn_importar.clicked.connect(self._elegir_importar)

        btn_registrar = QPushButton("Registrar")
        btn_registrar.setObjectName("sec")
        btn_registrar.setFixedWidth(170)
        btn_registrar.clicked.connect(self._elegir_registrar)

        fila_btn.addWidget(btn_importar)
        fila_btn.addWidget(btn_registrar)
        lay.addLayout(fila_btn)

    def _elegir_importar(self):
        self.eleccion = "importar"
        self.accept()

    def _elegir_registrar(self):
        self.eleccion = "registrar"
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO ELIMINAR TAREA — "¿ESTÁS SEGURO DE ELIMINAR LA TAREA - X?"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoConfirmarEliminar(QDialog):
    """Confirmación con botones VOLVER (reject) y ELIMINAR (accept)."""

    def __init__(self, nombre_tarea: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Eliminar tarea")
        self.setFixedSize(440, 210)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build(nombre_tarea)

    def _build(self, nombre_tarea):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel(f"¿Estás seguro de eliminar la tarea - {nombre_tarea}?")
        lbl.setStyleSheet(qss_titulo())
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("Volver")
        btn_volver.setObjectName("sec")
        btn_volver.clicked.connect(self.reject)
        btn_eliminar = QPushButton("Eliminar")
        btn_eliminar.setObjectName("btn_eliminar")
        btn_eliminar.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        fila.addSpacing(10)
        fila.addWidget(btn_eliminar)
        lay.addLayout(fila)


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO EXPORTAR + MONGODB — "¿GUARDAR TAMBIEN CONJUNTO EN MongoDB?"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoExportarMongo(QDialog):
    """Pregunta si además del JSON se guarda el conjunto en MongoDB.
    Botones VOLVER (reject) y SI (accept)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Guardar en MongoDB")
        self.setFixedSize(440, 200)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("¿Guardar también conjunto en MongoDB?")
        lbl.setStyleSheet(qss_titulo())
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("Volver")
        btn_volver.setObjectName("sec")
        btn_volver.clicked.connect(self.reject)
        btn_si = QPushButton("Sí")
        btn_si.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        fila.addSpacing(10)
        fila.addWidget(btn_si)
        lay.addLayout(fila)


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO REGISTRO EXITOSO — "REGISTRO DE CONJUNTO EXITOSO"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoRegistroExitoso(QDialog):
    """Confirma el guardado en MongoDB y ofrece VOLVER AL INICIO.
    Cualquier forma de cerrar (←, botón, X) → el tester vuelve al inicio."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MongoDB")
        self.setFixedSize(440, 220)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.accept)

        lbl = QLabel("Registro de conjunto exitoso")
        lbl.setStyleSheet("font-size:15px;font-weight:800;color:#0F7B3F;letter-spacing:0.5px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        sub = QLabel("¿Deseas volver al inicio?")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_volver = QPushButton("Volver al inicio")
        btn_volver.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        lay.addLayout(fila)


class DialogoDatosAdicionales(QDialog):
    """Formulario de datos de prueba: SITIO WEB, NAVEGADOR, FECHA.
    - ATRÁS vuelve al Formulario de Registro
    - SIGUIENTE acepta y devuelve datos"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro - Datos Prueba")
        self.setFixedSize(500, 380)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.datos = {}
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("Datos prueba")
        titulo.setStyleSheet("font-size:18px;font-weight:800; color:#111827;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("Información de la prueba")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_sitio = QLineEdit()
        self.inp_sitio.setPlaceholderText("https://ejemplo.com")

        self.cmb_navegador = QComboBox()
        self.cmb_navegador.addItems(["Chrome","Firefox","Edge","Safari","Opera","Brave"])

        self.date_eval = QDateEdit()
        self.date_eval.setCalendarPopup(True)
        self.date_eval.setDate(QDate.currentDate())

        form.addRow("SITIO WEB A MEDIR", self.inp_sitio)
        form.addRow("NAVEGADOR USADO", self.cmb_navegador)
        form.addRow("FECHA DE EVALUACIÓN", self.date_eval)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("Atrás")
        btn_atras.setObjectName("sec")
        btn_atras.setFixedWidth(170)
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.setFixedWidth(170)
        btn_sig.clicked.connect(self._validar)

        fila.addWidget(btn_atras)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

    def _validar(self):
        ventana_modulo = self.parent() or self
        sitio = self.inp_sitio.text().strip()
        if not sitio:
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO SITIO WEB A MEDIR", exito=False)
            return
        if " " in sitio:
            fitts_toast.mostrar_toast(ventana_modulo, "FORMATO DE SITIO WEB INVÁLIDO, NO DEBE CONTENER ESPACIOS", exito=False)
            return
        patron = r'^https://.+\.com$'
        if not re.match(patron, sitio):
            fitts_toast.mostrar_toast(ventana_modulo, "FORMATO DE SITIO WEB INVALIDO, DEBE INICIAR CON https:// Y TERMINAR CON .com", exito=False)
            return
        navegador = self.cmb_navegador.currentText()
        self.datos = {
            "sitio_web": sitio,
            "navegador": navegador,
            "fecha_evaluacion": self.date_eval.date().toString("yyyy-MM-dd"),
        }
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO ESCOLARIDAD Y CORREO — paso intermedio del registro
# ─────────────────────────────────────────────────────────────────────────────
class DialogoEscolaridadCorreo(QDialog):
    """Formulario intermedio: NIVEL DE ESCOLARIDAD, CORREO ELECTRÓNICO.
    - ATRÁS vuelve al DialogoFormularioRegistro
    - SIGUIENTE abre DialogoDatosAdicionales"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro - Nivel de Escolaridad")
        self.setFixedSize(460, 300)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos = {}
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("Nivel de escolaridad")
        titulo.setStyleSheet("font-size:18px;font-weight:800; color:#111827;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("Datos académicos")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.cmb_escolaridad = QComboBox()
        self.cmb_escolaridad.addItems(["Primaria", "Secundaria", "Pregrado", "Posgrado", "Otro"])

        self.inp_correo = QLineEdit()
        self.inp_correo.setPlaceholderText("correo@ejemplo.com")

        form.addRow("NIVEL DE ESCOLARIDAD", self.cmb_escolaridad)
        form.addRow("CORREO ELECTRÓNICO", self.inp_correo)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("Atrás")
        btn_atras.setObjectName("sec")
        btn_atras.setFixedWidth(170)
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.setFixedWidth(170)
        btn_sig.clicked.connect(self._validar)

        fila.addWidget(btn_atras)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

    def _validar(self):
        ventana_modulo = self.parent() or self
        if not self.inp_correo.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO CORREO ELECTRÓNICO", exito=False)
            return
        correo = self.inp_correo.text().strip()
        if " " in correo:
            fitts_toast.mostrar_toast(ventana_modulo, "EL CORREO ELECTRÓNICO NO DEBE CONTENER ESPACIOS", exito=False)
            return
        patron_correo = r'^[\w\.-]+@(gmail\.com|unimayor\.edu\.co)$'
        if not re.match(patron_correo, correo):
            fitts_toast.mostrar_toast(ventana_modulo, "FORMATO DE CORREO ELECTRÓNICO INVÁLIDO, DEBE TERMINAR EN @gmail.com O @unimayor.edu.co", exito=False)
            return
        self.datos = {
            "escolaridad": self.cmb_escolaridad.currentText(),
            "correo": correo,
        }
        dlg = DialogoDatosAdicionales(self.parent() or self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos.update(dlg.datos)
            self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO FORMULARIO DE REGISTRO — "FORMULARIO DE REGISTRO"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoFormularioRegistro(QDialog):
    """Formulario de registro con NOMBRES, APELLIDOS, EDAD.
    - ATRÁS vuelve al DialogoRegistroUsuario
    - SIGUIENTE acepta y devuelve datos"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro")
        self.setFixedSize(460, 360)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos = {}
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("Formulario de registro")
        titulo.setStyleSheet("font-size:18px;font-weight:800; color:#111827;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("Datos personales")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_nombres = QLineEdit()
        self.inp_apellidos = QLineEdit()
        self.inp_edad = QSpinBox()
        self.inp_edad.setRange(0, 120)
        self.inp_edad.setValue(20)

        form.addRow("NOMBRES", self.inp_nombres)
        form.addRow("APELLIDOS", self.inp_apellidos)
        form.addRow("EDAD", self.inp_edad)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("Atrás")
        btn_atras.setObjectName("sec")
        btn_atras.setFixedWidth(170)
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.setFixedWidth(170)
        btn_sig.clicked.connect(self._validar)

        fila.addWidget(btn_atras)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

    def _validar(self):
        ventana_modulo = self.parent() or self
        if not self.inp_nombres.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO NOMBRES", exito=False)
            return
        if not self.inp_apellidos.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO APELLIDOS", exito=False)
            return

        self.datos = {
            "nombres": self.inp_nombres.text().strip(),
            "apellidos": self.inp_apellidos.text().strip(),
            "edad": self.inp_edad.value(),
        }

        dlg = DialogoEscolaridadCorreo(self.parent() or self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos.update(dlg.datos)
            self.accept()





# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO REGISTRO DE USUARIO — "REGISTRE UN USUARIO"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoRegistroUsuario(QDialog):
    """Ventana que aparece tras pulsar SIGUIENTE en CARGAR DATOS.
    Muestra el texto 'REGISTRE UN USUARIO' y un botón 'REGISTRAR USUARIO'
    que abre el formulario de registro."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Registrar Usuario")
        self.setFixedSize(420, 240)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos_usuario = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("Registre un usuario")
        lbl.setStyleSheet("font-size:16px;font-weight:800; color:#111827; letter-spacing:0.5px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn = QPushButton("Registrar usuario")
        btn.setFixedWidth(200)
        btn.clicked.connect(self._abrir_formulario)
        fila.addWidget(btn)
        lay.addLayout(fila)

    def _abrir_formulario(self):
        # pasar la ventana del módulo como padre del formulario para que los toast aparezcan ahí
        dlg = DialogoFormularioRegistro(self.parent())
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos_usuario = dlg.datos
            self.accept()
