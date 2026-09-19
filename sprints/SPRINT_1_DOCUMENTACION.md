# Documentación funcional y técnica — Sprint 1: Pila de Producto (Autenticación, Capturas, Fórmulas de Fitts y Conjuntos JSON)

Este documento describe, con evidencia de código fuente, diseño arquitectónico y referencias exactas en el proyecto, la implementación completa de los ítems del **Sprint 1**:

| Código | Prioridad | Elemento del Backlog | Responsable |
|:---:|:---:|:---|:---:|
| **SB01** | Alta | Implementar flujo de tester y usuario para inicio de sesión | Equipo de Desarrollo |
| **SB02** | Alta | Implementar botón para captura de pantalla | Equipo de Desarrollo |
| **SB03** | Alta | Implementar botón para abrir una imagen del explorador de archivos | Equipo de Desarrollo |
| **SB04** | Alta | Configurar la fórmula para calcular la métrica de Fitts de cada tarea | Equipo de Desarrollo |
| **SB05** | Alta | Implementar la obtención de ancho, alto, punto de inicio y distancia del punto de inicio al objetivo | Equipo de Desarrollo |
| **SB06** | Alta | Configurar el valor de las constantes a y b de la ecuación de la ley de Fitts | Equipo de Desarrollo |
| **SB07** | Alta | Configurar los datos que se exportarán en el conjunto JSON, métricas de cada tarea y nombre de la prueba | Equipo de Desarrollo |
| **SB08** | Alta | Exportar el conjunto en formato JSON | Equipo de Desarrollo |
| **SB09** | Alta | Implementar la carga del JSON mediante el explorador de archivos | Equipo de Desarrollo |

---

## 1. SB01 — Flujo de tester y usuario para inicio de sesión

**Archivos:** `view/fitts_login_view.py` (líneas 825-886), `viewmodel/fitts_login_vm.py`, `viewmodel/fitts_navigation.py`

```python
class FittsLoginView(QWidget):
    tester_solicitado = pyqtSignal()
    usuario_solicitado = pyqtSignal()
    ...
    self.card_tester = RoleCard("TESTER")
    self.card_tester.clicked.connect(self.tester_solicitado.emit)
    fila.addWidget(self.card_tester)

    self.card_usuario = RoleCard("USUARIO")
    self.card_usuario.clicked.connect(self.usuario_solicitado.emit)
    fila.addWidget(self.card_usuario)
```

```python
class FittsLoginViewModel(QObject):
    solicitar_tester = pyqtSignal()
    solicitar_usuario = pyqtSignal()
    login_exitoso = pyqtSignal()

    def __init__(self, view, model=None):
        ...
        self.view.tester_solicitado.connect(self._on_solicitar_tester)
        self.view.usuario_solicitado.connect(self._on_solicitar_usuario)
```

La pantalla de bienvenida (`FittsLoginView`) es una tarjeta con dos opciones seleccionables, "TESTER" y "USUARIO", cada una implementada como un widget `RoleCard` que emite una señal propia de PyQt (`tester_solicitado` / `usuario_solicitado`) al hacer clic. Esta vista no contiene ninguna lógica de decisión: solo traduce un clic del mouse en un evento.

El `FittsLoginViewModel` se suscribe a esas señales de la vista y las retransmite hacia arriba como `solicitar_tester` / `solicitar_usuario`. Es una capa intermedia deliberadamente delgada dentro del patrón MVVM del proyecto: desacopla la vista del controlador de navegación.

Quien realmente decide el flujo es `FittsNavigationController` (en `fitts_navigation.py`), un `QStackedWidget` que contiene las pantallas indexadas. Al recibir `solicitar_tester` o `solicitar_usuario` cambia de índice con `setCurrentIndex` y dispara el método `arrancar()` del ViewModel correspondiente, que a su vez abre el diálogo de registro real o login.

---

## 2. SB02 — Botón para captura de pantalla

**Archivos:** `viewmodel/fitts_tester_vm.py` (líneas 107-122) y `view/fitts_tester_view.py` (líneas 467-469)

```python
self.btn_captura = QPushButton("Captura de pantalla")
self.btn_captura.setStyleSheet(qss_btn_primario())
```

```python
def _capturar_pantalla(self):
    v = self.view.window() if hasattr(self.view, "window") else self.view
    v.showMinimized()
    QTimer.singleShot(500, self._tomar_captura)

def _tomar_captura(self):
    px = QApplication.primaryScreen().grabWindow(0)
    px.setDevicePixelRatio(1.0)
    v = self.view.window() if hasattr(self.view, "window") else self.view
    v.showMaximized()
    v.activateWindow()
    if px.isNull():
        fitts_toast.mostrar_toast(
            self.view, "NO SE PUDO TOMAR LA CAPTURA DE PANTALLA", exito=False)
        return
    self._cargar_pixmap(px)
```

El botón `btn_captura` está conectado en `_conectar_vista()` a `_capturar_pantalla`. Como la propia ventana de la aplicación taparía lo que se quiere capturar, primero se minimiza (`showMinimized()`) y se programa la captura real 500 ms después con `QTimer.singleShot`, dando tiempo al sistema operativo a redibujar el escritorio sin la ventana de Fitts Lab encima.

La captura en sí se hace con `QApplication.primaryScreen().grabWindow(0)`, que toma una imagen de toda la pantalla primaria. Después de capturar, la ventana se vuelve a maximizar y a activar para devolver el foco al usuario. Si la captura falla (`px.isNull()`), se notifica con un toast de error; si tuvo éxito, la imagen se entrega a `_cargar_pixmap`, alimentando el flujo de anotación de tareas.

---

## 3. SB03 — Botón para abrir una imagen del explorador de archivos

**Archivo:** `viewmodel/fitts_tester_vm.py` (líneas 124-145)

```python
def _cargar_imagen(self):
    ruta, _ = QFileDialog.getOpenFileName(
        self.view, "Cargar imagen", "",
        "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)"
    )
    if ruta:
        px = QPixmap(ruta)
        if not px.isNull():
            self._cargar_pixmap(px)

def _cargar_pixmap(self, pixmap):
    self._restaurar_tarea_editando()
    self._pixmap_activo = pixmap
    self._editando_idx = None
    self.view.canvas.cargar_imagen(pixmap)
    self.view.btn_obj.setEnabled(True)
    self.view.btn_ini.setEnabled(True)
    self.config_actual = {}
    self._resetear_metricas()
    self.view.btn_guardar.setText("＋  Agregar Tarea")
```

El botón "Subir imagen" (`btn_cargar`) invoca `_cargar_imagen`, que abre el diálogo nativo del sistema operativo mediante `QFileDialog.getOpenFileName`, restringido a extensiones de imagen (`png`, `jpg`, `jpeg`, `bmp`, `webp`).

Cuando el pixmap se carga correctamente (`not px.isNull()`), se delega a `_cargar_pixmap`, el mismo método que usa la captura de pantalla. Este método resetea el estado de anotación de la tarea anterior (`_restaurar_tarea_editando`), fija la nueva imagen como imagen activa, la carga en el lienzo (`canvas.cargar_imagen`), habilita los botones de marcar objetivo e inicio, y limpia las métricas mostradas para que el evaluador empiece a anotar sobre un lienzo limpio.

---

## 4. SB04 — Fórmula para calcular la métrica de Fitts de cada tarea

**Archivo:** `model/fitts_model.py` (líneas 24-41)

```python
def dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

def w_menor(ow: float, oh: float) -> float:
    """W como el menor entre ancho y alto del objetivo (SMALLER OF)."""
    return min(ow, oh)

def calc_ID(A: float, W: float) -> float:
    if W <= 0:
        return 0.0
    v = A / W + 1
    return math.log2(v) if v > 0 else 0.0

def calc_MT(A: float, W: float) -> float:
    return A_CONST + B_CONST * calc_ID(A, W)
```

Este módulo (`model/fitts_model.py`) es la "fuente única de verdad" matemática del proyecto, compartida entre el módulo tester y el módulo usuario. Implementa la formulación de Shannon de la ley de Fitts (MacKenzie, 1992).

`calc_ID` calcula el Índice de Dificultad (ID) en bits, según $ID = \log_2(A/W + 1)$, donde $A$ es la distancia (amplitud) al objetivo y $W$ es el ancho efectivo del objetivo. Si $W$ es cero o negativo se devuelve `0.0` para evitar una división por cero o un logaritmo indefinido.

`calc_MT` calcula el Tiempo de Movimiento teórico ($MT$) con la ecuación lineal $MT = a + b \cdot ID$, usando las constantes globales `A_CONST` y `B_CONST`.

---

## 5. SB05 — Obtención de ancho, alto, punto de inicio y distancia del punto de inicio al objetivo

**Archivo:** `view/fitts_tester_view.py` (líneas 178-228, clase `CanvasConfig`)

```python
def mousePressEvent(self, e):
    if not self.pixmap_original:
        return
    p = e.position().toPoint()
    if self.modo == self.MODO_OBJETIVO:
        self.arrastrando = True
        self.drag_ini = self.drag_act = p
    elif self.modo == self.MODO_INICIO:
        self.punto_inicio = self._a_orig(p)
        self._desactivar()
        self._emitir_si_lista()
    self.update()

def mouseReleaseEvent(self, e):
    if self.arrastrando and self.modo == self.MODO_OBJETIVO:
        self.arrastrando = False
        p1 = self._a_orig(self.drag_ini)
        p2 = self._a_orig(e.position().toPoint())
        x, y = min(p1.x(), p2.x()), min(p1.y(), p2.y())
        w, h = abs(p2.x() - p1.x()), abs(p2.y() - p1.y())
        if w > 5 and h > 5:
            self.rect_objetivo = QRect(x, y, w, h)
        self._desactivar()
        self._emitir_si_lista()
    self.update()

def _emitir_si_lista(self):
    if not (self.rect_objetivo and self.punto_inicio):
        return
    ro = self.rect_objetivo
    cx = ro.x() + ro.width() / 2
    cy = ro.y() + ro.height() / 2
    ix = self.punto_inicio.x()
    iy = self.punto_inicio.y()
    A  = dist(ix, iy, cx, cy)
    W  = w_menor(ro.width(), ro.height())
    self.configuracion_lista.emit({
        "obj_x": ro.x(), "obj_y": ro.y(),
        "obj_w": ro.width(), "obj_h": ro.height(),
        "obj_cx": cx, "obj_cy": cy,
        "ini_x": ix, "ini_y": iy,
        "A": A, "W": W, "W_rect": ro.width(),
        "ID": calc_ID(A, W), "mt_teorico": calc_MT(A, W),
    })
```

Esta lógica vive dentro de `CanvasConfig`, el widget de lienzo donde el tester anota la imagen capturada o cargada. El evaluador arrastra un rectángulo para marcar el objetivo (`MODO_OBJETIVO`) y hace un clic simple para marcar el punto de inicio (`MODO_INICIO`).

El ancho y alto del objetivo se obtienen en `mouseReleaseEvent` restando las coordenadas iniciales y finales tras convertir las coordenadas de pantalla a coordenadas de la imagen original mediante `_a_orig`. La distancia se calcula en `_emitir_si_lista` llamando a `dist(ix, iy, cx, cy)` para obtener $A$. Con $A$ y $W$ calculados, se invocan `calc_ID` y `calc_MT` y se emiten por la señal `configuracion_lista`.

---

## 6. SB06 — Constantes a y b de la ecuación de la ley de Fitts

**Archivo:** `model/fitts_model.py` (líneas 11-14)

```python
##Teóricamente el valor para a debería ser idealmente 0 bits/s o también se puede tomar como ms/bit
## según en que unidad se quiere el tiempo de movimiento. Es idealmente 0 ya que una tarea sin dificultad
## no debería requerir tiempo. El rendimiento para un ratón convencional esta entre 3.7 bits/s y 4.9 bits/s
## por lo que si b es igual a 1 sobre el rendimiento podemos decir que el rango valido para b en ms/bit
## está entre 204 ms/bit y 270ms/bit [28].
#R. W. Soukoreff y I. S. MacKenzie, «Towards a standard for pointing device evaluation,
# perspectives on 27 years of Fitts' law research in HCI», International Journal of
# Human-Computer Studies. [En línea]. Avaible: https://doi.org/10.1016/j.ijhcs.2004.09.001
A_CONST: float = 0      # intercepto (ms)
B_CONST: float = 237    # pendiente   (ms/bit)
```

Estas dos constantes son los parámetros empíricos de la ecuación lineal de la ley de Fitts ($MT = a + b \cdot ID$). `A_CONST` (el intercepto $a$) está fijado en `0`, teóricamente justificado en que una tarea sin dificultad no debería requerir tiempo.

`B_CONST` (la pendiente $b$) está fijada en `237` ms/bit, respaldada por la investigación de Soukoreff y MacKenzie donde se establece que el rendimiento de un mouse convencional oscila entre 3.7 y 4.9 bits/s, dando un rango de 204 a 270 ms/bit.

---

## 7. SB07 — Configurar los datos que se exportarán en el conjunto JSON (métricas de cada tarea y nombre de la prueba)

**Archivo:** `viewmodel/fitts_tester_vm.py` (líneas 198-244 y 318-361)

```python
c = self.config_actual
tarea = {
    "nombre":      nombre,
    "descripcion": "",
    "obj_x":      c["obj_x"], "obj_y":    c["obj_y"],
    "obj_w":      c["obj_w"], "obj_h":    c["obj_h"],
    "obj_cx":     c["obj_cx"],"obj_cy":   c["obj_cy"],
    "ini_x":      c["ini_x"], "ini_y":    c["ini_y"],
    "A":          round(c["A"], 2),
    "W":          round(c["W"], 2),
    "W_rect":     c.get("W_rect", c["obj_w"]),
    "ID":         round(c["ID"], 4),
    "mt_teorico": round(c["mt_teorico"], 2),
}
```

Cada tarea almacena su nombre, la posición y dimensiones del objetivo (`obj_x`, `obj_y`, `obj_w`, `obj_h`), el centro de dicho objetivo (`obj_cx`, `obj_cy`), las coordenadas del punto de inicio (`ini_x`, `ini_y`), y las tres métricas derivadas: amplitud $A$, ancho $W$, índice de dificultad $ID$ redondeado a cuatro decimales, y el tiempo de movimiento teórico en milisegundos (`mt_teorico`).

---

## 8. SB08 — Exportar el conjunto en formato JSON

**Archivo:** `viewmodel/fitts_tester_vm.py` (líneas 327-384)

```python
def _exportar_json(self):
    if not self.tareas:
        return False
    self._restaurar_tarea_editando()
    ruta, _ = QFileDialog.getSaveFileName(
        self.view, "Guardar JSON", "tareas_fitts.json", "JSON (*.json)"
    )
    if not ruta:
        return False
    try:
        dir_j = os.path.dirname(ruta)
        guardadas = 0
        tareas_export = []
        for i, t in enumerate(self.tareas):
            tc = dict(t)
            img_n = f"captura_{i+1:02d}_{tc['nombre'][:20].replace(' ','_')}.png"
            img_p = os.path.join(dir_j, img_n)
            px = self._pixmaps.get(i)
            if px and not px.isNull():
                px.save(img_p, "PNG")
                guardadas += 1
            tc["imagen"] = img_n
            tc.pop("imagen_b64", None)
            tareas_export.append(tc)

        with open(ruta, "w", encoding="utf-8") as f:
            json.dump({
                "version":         "3.0",
                "creado":          datetime.now().isoformat(),
                "constantes":      {"a": A_CONST, "b": B_CONST},
                "modelo_W":        "smaller_of",
                "nombre_conjunto": self.nombre_prueba,
                "tareas":          tareas_export,
            }, f, indent=2, ensure_ascii=False)
```

La exportación guarda el archivo JSON y, en el mismo directorio, desacopla y guarda cada imagen asociada como un archivo `.png` individual. El archivo resultante registra la versión del esquema, la fecha de creación, las constantes utilizadas, el modelo de ancho y el array de tareas con sus rutas relativas.

---

## 9. SB09 — Carga del JSON mediante el explorador de archivos

**Archivos:** `viewmodel/fitts_tester_vm.py` (líneas 275-325) y `viewmodel/fitts_usuario_vm.py`

```python
def _cargar_json(self):
    ruta, _ = QFileDialog.getOpenFileName(
        self.view, "Cargar JSON", "", "JSON (*.json)"
    )
    if not ruta:
        return
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            data = json.load(f)

        dir_j = os.path.dirname(ruta)
        self.nombre_prueba = data.get("nombre_conjunto", "Conjunto importado")
        self.view.lbl_nombre_prueba.setText(f"Prueba: {self.nombre_prueba}")
        self.tareas.clear()
        self._pixmaps.clear()
        self.view.lista_tareas.clear()

        for t in data.get("tareas", []):
            img_p = os.path.join(dir_j, t.get("imagen", ""))
            if os.path.exists(img_p):
                px = QPixmap(img_p)
            else:
                px = QPixmap()
            idx = len(self.tareas)
            self._pixmaps[idx] = px
            self.tareas.append(t)
            self._agregar_item_lista(t, px)
```

`_cargar_json` permite reanudar una sesión de tester o cargar un banco de tareas en el módulo de usuario. Abre un diálogo `QFileDialog.getOpenFileName`, analiza el archivo con `json.load`, recupera el nombre del conjunto y reconstruye la lista de tareas recargando las imágenes adyacentes desde el disco.
