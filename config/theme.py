"""
Fitts Lab — Tema centralizado de la interfaz
=============================================
Única fuente de verdad visual para toda la aplicación.
Tokens de color, tipografía, hojas de estilo QSS completas
y helpers de estilo en línea para widgets puntuales.

Paleta pensada para laboratorio con paredes blancas:
fondo claro, tarjetas blancas, bordes suaves y un primario
azul institucional con contraste WCAG AA.

Uso:
    from config.theme import C, ESTILO_APP, ESTILO_DIALOGO
    from config.theme import qss_btn_primario, qss_btn_secundario, qss_btn_activo
"""

# ─────────────────────────────────────────────────────────────
#  TOKENS — COLOR
# ─────────────────────────────────────────────────────────────
FONDO          = "#F7F7F8"   # fondo general de ventanas
CARD           = "#FFFFFF"   # tarjetas / paneles elevados
BORDE          = "#E5E7EB"   # borde suave (cards, inputs, divisores)
BORDE_FUERTE   = "#1F2937"   # borde fuerte / destacados oscuros
TEXTO          = "#111827"   # texto principal
TEXTO_SEC      = "#4B5563"   # texto secundario
TEXTO_TER      = "#6B7280"   # texto terciario / guías
PRIMARIO       = "#0A66C2"   # azul institucional
PRIMARIO_HOVER = "#084A8F"   # hover del primario
EXITO          = "#0F7B3F"   # verde éxito
EXITO_HOVER    = "#0B5C30"   # hover del verde
ADVERTENCIA    = "#C98B00"   # ámbar advertencia
ERROR          = "#B91C1C"   # rojo error / destructivo
ERROR_HOVER    = "#991B1B"   # hover del destructivo
OSCURO         = "#111827"   # exterior de la bienvenida

# Tintes suaves (banners informativos)
AZUL_TINTE   = "#EAF3FC"
VERDE_TINTE  = "#E7F4EC"
ROJO_TINTE   = "#FBEAEA"
AMBAR_TINTE  = "#FBF3DD"

# Estados de inputs / botones
INPUT_DESHAB_BG = "#F3F4F6"
TEXTO_DESHAB    = "#9CA3AF"

# ─────────────────────────────────────────────────────────────
#  TOKENS — COLOR DEL CANVAS (anotaciones sobre la captura)
# ─────────────────────────────────────────────────────────────
OBJETIVO       = "#DC2626"   # rectángulo del objetivo (rojo visible)
INICIO_PUNTO   = PRIMARIO    # punto de inicio del mouse
LINEA_A        = BORDE_FUERTE  # línea de distancia A

# ─────────────────────────────────────────────────────────────
#  TOKENS — TIPOGRAFÍA
# ─────────────────────────────────────────────────────────────
FUENTE = "'Inter', 'Segoe UI', system-ui"

FS_DISPLAY = "22px"  # titulares grandes (900)
FS_H1      = "20px"  # 700
FS_H2      = "16px"  # 700
FS_BODY    = "13px"  # 400
FS_SMALL   = "12px"  # 600
FS_LABEL   = "11px"  # 600-700, tracking amplio

# ─────────────────────────────────────────────────────────────
#  DICT COMPARTIDO (reemplaza los dicts C locales por módulo)
# ─────────────────────────────────────────────────────────────
C = dict(
    # Fondos
    fondo        = FONDO,
    fondo_panel  = FONDO,
    fondo_card   = CARD,
    fondo_input  = CARD,
    panel        = FONDO,
    card         = CARD,
    # Bordes
    borde        = BORDE,
    borde_fuerte = BORDE_FUERTE,
    # Marca / acciones
    azul         = PRIMARIO,
    azul_h       = PRIMARIO_HOVER,
    azul_claro   = AZUL_TINTE,
    azul_header  = TEXTO,
    verde        = EXITO,
    verde_h      = EXITO_HOVER,
    naranja      = ADVERTENCIA,
    ambar        = ADVERTENCIA,
    amarillo     = ADVERTENCIA,
    rojo         = ERROR,
    exito        = EXITO,
    # Texto
    texto        = TEXTO,
    texto_sec    = TEXTO_SEC,
    texto_ter    = TEXTO_TER,
    # Canvas
    objetivo     = OBJETIVO,
    inicio_pt    = INICIO_PUNTO,
    inicio       = INICIO_PUNTO,
    linea_A      = LINEA_A,
    tray_inicio  = BORDE_FUERTE,
    tray_fin     = EXITO,
    tray_fallo   = ERROR,
)

# ─────────────────────────────────────────────────────────────
#  QSS — BLOQUES REUTILIZABLES
# ─────────────────────────────────────────────────────────────
_QSS_BOTONES = f"""
/* Botón primario (por defecto): sólido, ~40px de alto, radius 8 */
QPushButton {{
    background: {PRIMARIO};
    color: #FFFFFF;
    border: 3px solid {PRIMARIO};
    border-radius: 8px;
    padding: 10px 20px;
    font-family: {FUENTE};
    font-size: 13px;
    font-weight: 700;
}}
QPushButton:hover {{ background: {PRIMARIO_HOVER}; border-color: {PRIMARIO_HOVER}; }}
QPushButton:disabled {{
    background: {INPUT_DESHAB_BG};
    color: {TEXTO_DESHAB};
    border-color: {BORDE};
}}

/* Secundario: blanco con borde suave */
QPushButton#sec, QPushButton#gris, QPushButton#btn_cancelar {{
    background: {CARD};
    color: {TEXTO};
    border: 3px solid {BORDE};
}}
QPushButton#sec:hover, QPushButton#gris:hover, QPushButton#btn_cancelar:hover {{
    background: {FONDO};
    border-color: {BORDE_FUERTE};
}}

/* Primario explícito (alias semántico) */
QPushButton#azul {{ background: {PRIMARIO}; color: #FFFFFF; border-color: {PRIMARIO}; }}
QPushButton#azul:hover {{ background: {PRIMARIO_HOVER}; border-color: {PRIMARIO_HOVER}; }}

/* Éxito */
QPushButton#verde {{ background: {EXITO}; color: #FFFFFF; border-color: {EXITO}; }}
QPushButton#verde:hover {{ background: {EXITO_HOVER}; border-color: {EXITO_HOVER}; }}

/* Destructivo */
QPushButton#rojo, QPushButton#btn_eliminar, QPushButton#danger {{
    background: {ERROR};
    color: #FFFFFF;
    border-color: {ERROR};
}}
QPushButton#rojo:hover, QPushButton#btn_eliminar:hover, QPushButton#danger:hover {{
    background: {ERROR_HOVER};
    border-color: {ERROR_HOVER};
}}

/* Botón volver (cabecera de modales): transparente, icono centrado */
QPushButton#btn_back {{
    background: transparent;
    color: {TEXTO};
    border: 3px solid {BORDE};
    border-radius: 8px;
    padding: 0px;
    min-width: 40px;
    min-height: 40px;
}}
QPushButton#btn_back:hover {{
    background: {INPUT_DESHAB_BG};
    border-color: {PRIMARIO};
}}
QPushButton#btn_back:pressed {{ background: {BORDE}; }}
"""

_QSS_INPUTS = f"""
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit {{
    background: {CARD};
    border: none;
    border-radius: 8px;
    color: {TEXTO};
    padding: 10px 14px;
    font-size: 13px;
    font-weight: 600;
    selection-background-color: {PRIMARIO};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QComboBox:focus, QDateEdit:focus {{
    border: none;
}}
QComboBox::drop-down {{
    border: none;
    width: 32px;
    subcontrol-origin: padding;
    subcontrol-position: center right;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid {TEXTO_SEC};
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background: {CARD};
    border: none;
    color: {TEXTO};
    selection-background-color: {AZUL_TINTE};
    selection-color: {TEXTO};
}}
QDateEdit::drop-down {{
    border: none;
    width: 32px;
    subcontrol-origin: padding;
    subcontrol-position: center right;
}}
QDateEdit::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid {TEXTO_SEC};
    margin-right: 8px;
}}
QCalendarWidget {{
    background: {CARD};
    border: none;
    border-radius: 8px;
}}
QCalendarWidget QToolButton {{
    color: {TEXTO};
    background: transparent;
    font-weight: 700;
}}
QCalendarWidget QToolButton:hover {{
    background: {AZUL_TINTE};
    border-radius: 4px;
}}
QCalendarWidget QToolButton#qt_calendar_prevmonth {{
    qproperty-icon: none;
    qproperty-text: "<";
}}
QCalendarWidget QToolButton#qt_calendar_nextmonth {{
    qproperty-icon: none;
    qproperty-text: ">";
}}
QCalendarWidget QAbstractItemView {{
    selection-background-color: {PRIMARIO};
    selection-color: #FFFFFF;
    border: none;
}}
QCheckBox, QRadioButton {{ color: {TEXTO}; background: transparent; }}
"""

_QSS_SCROLL = f"""
QScrollBar:vertical {{
    background: transparent; width: 10px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDE}; border-radius: 5px; min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {TEXTO_TER}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: transparent; height: 10px; margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {BORDE}; border-radius: 5px; min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{ background: {TEXTO_TER}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
"""

_QSS_TABLAS_LISTAS = f"""
QTableWidget {{
    background: {CARD};
    border: none;
    border-radius: 8px;
    gridline-color: {BORDE};
    color: {TEXTO};
}}
QTableWidget::item {{ padding: 10px 12px; border: none; }}
QTableWidget::item:selected {{ background: {AZUL_TINTE}; color: {TEXTO}; }}
QHeaderView::section {{
    background: {FONDO};
    color: {TEXTO_SEC};
    padding: 10px 14px;
    border: none;
    font-weight: 700;
    font-size: 11px;
}}
QListWidget {{
    background: {CARD};
    border: none;
    border-radius: 8px;
    color: {TEXTO};
}}
QListWidget::item {{ padding: 12px 16px; border: none; }}
QListWidget::item:selected {{ background: {AZUL_TINTE}; color: {TEXTO}; }}
QListWidget::item:hover {{ background: {FONDO}; }}
QGroupBox {{
    border: none;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 8px;
    color: {TEXTO_SEC};
    font-weight: 700;
    font-size: 11px;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; }}
"""

# ─────────────────────────────────────────────────────────────
#  QSS — VENTANAS PRINCIPALES (tester / usuario)
# ─────────────────────────────────────────────────────────────
ESTILO_APP = f"""
QMainWindow, QWidget {{
    background-color: {FONDO};
    color: {TEXTO};
    font-family: {FUENTE};
    font-size: 13px;
}}
QLabel {{ color: {TEXTO}; background: transparent; }}
QLabel#header {{
    color: {TEXTO};
    font-size: 16px;
    font-weight: 700;
}}
QToolTip {{
    background: {BORDE_FUERTE};
    color: #FFFFFF;
    border: none;
    padding: 6px 8px;
    border-radius: 4px;
}}
QMessageBox {{ background: {CARD}; }}
QMessageBox QLabel {{ color: {TEXTO}; }}
QSplitter::handle {{ background: {BORDE}; }}
{_QSS_BOTONES}
{_QSS_INPUTS}
{_QSS_TABLAS_LISTAS}
{_QSS_SCROLL}
"""

# ─────────────────────────────────────────────────────────────
#  QSS — DIÁLOGOS Y MODALES
# ─────────────────────────────────────────────────────────────
ESTILO_DIALOGO = f"""
QDialog {{
    background: {FONDO};
    color: {TEXTO};
    font-family: {FUENTE};
    font-size: 13px;
}}
QLabel {{ color: {TEXTO}; background: transparent; }}
QToolTip {{
    background: {BORDE_FUERTE};
    color: #FFFFFF;
    border: none;
    padding: 6px 8px;
    border-radius: 4px;
}}
{_QSS_BOTONES}
{_QSS_INPUTS}
{_QSS_TABLAS_LISTAS}
{_QSS_SCROLL}
"""

# ─────────────────────────────────────────────────────────────
#  HELPERS — estilos en línea (widgets con setStyleSheet propio)
# ─────────────────────────────────────────────────────────────
def qss_btn_primario() -> str:
    """Botón primario sólido (inline, para botones creados al vuelo)."""
    return (
        f"QPushButton{{background:{PRIMARIO};color:#FFFFFF;"
        f"border:3px solid {PRIMARIO};border-radius:8px;"
        f"padding:10px 20px;font-size:13px;font-weight:700;font-family:{FUENTE};}}"
        f"QPushButton:hover{{background:{PRIMARIO_HOVER};border-color:{PRIMARIO_HOVER};}}"
        f"QPushButton:disabled{{background:{INPUT_DESHAB_BG};color:{TEXTO_DESHAB};"
        f"border-color:{BORDE};}}"
    )


def qss_btn_secundario() -> str:
    """Botón secundario blanco con borde suave (inline)."""
    return (
        f"QPushButton{{background:{CARD};color:{TEXTO};"
        f"border:3px solid {BORDE};border-radius:8px;"
        f"padding:10px 20px;font-size:13px;font-weight:700;font-family:{FUENTE};}}"
        f"QPushButton:hover{{background:{FONDO};border-color:{BORDE_FUERTE};}}"
        f"QPushButton:disabled{{background:{INPUT_DESHAB_BG};color:{TEXTO_DESHAB};"
        f"border-color:{BORDE};}}"
    )


def qss_btn_activo(activo: bool) -> str:
    """Botón de modo del canvas: activo = primario sólido, inactivo = secundario."""
    return qss_btn_primario() if activo else qss_btn_secundario()


def qss_btn_mini(color_bg: str, color_hover: str) -> str:
    """Botón pequeño de tarjeta (editar/eliminar tarea)."""
    return (
        f"background:{color_bg};color:#FFFFFF;border:none;border-radius:6px;"
        f"padding:6px 10px;font-size:13px;font-weight:700;font-family:{FUENTE};"
    )


def qss_card(radio: int = 8) -> str:
    """Tarjeta blanca con borde suave (inline para QFrame)."""
    return (
        f"background:{CARD};border:none;border-radius:{radio}px;"
    )


def qss_mensaje_card() -> str:
    """Caja de mensaje dentro de modales (padding 16, sin borde negro)."""
    return (
        f"font-size:13px;color:{TEXTO_SEC};padding:16px;background:{CARD};"
        f"border:none;border-radius:8px;font-family:{FUENTE};"
    )


def qss_titulo() -> str:
    """Título de diálogo: 16-18px 700, texto principal."""
    return f"font-size:17px;font-weight:700;color:{TEXTO};font-family:{FUENTE};"


def qss_subtitulo() -> str:
    """Subtítulo de diálogo: 12-13px 600, texto secundario."""
    return f"font-size:12px;font-weight:600;color:{TEXTO_SEC};font-family:{FUENTE};"
