# Documentación funcional — Fitts Lab (pila de producto)

Este documento describe, con evidencia de código, cómo está implementado cada elemento de la pila de producto:

1. Implementar flujo de tester y usuario para inicio de sesión
2. Implementar botón para captura de pantalla
3. Implementar botón para abrir una imagen del explorador de archivos
4. Configurar la fórmula para calcular la métrica de Fitts de cada tarea
5. Implementar la obtención de ancho, alto, punto de inicio y distancia del punto de inicio al objetivo
6. Configurar el valor de las constantes a y b de la ecuación de la ley de Fitts
7. Configurar los datos que se exportarán en el conjunto JSON, métricas de cada tarea y nombre de la prueba
8. Exportar el conjunto en formato JSON
9. Implementar la carga del JSON mediante el explorador de archivos

---

## 1. Flujo de tester y usuario para inicio de sesión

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

El `FittsLoginViewModel` se suscribe a esas señales de la vista y las retransmite hacia arriba como `solicitar_tester` / `solicitar_usuario`. Es una capa intermedia deliberadamente delgada dentro del patrón MVVM del proyecto: no decide nada, solo desacopla la vista del controlador de navegación.

Quien realmente decide el flujo es `FittsNavigationController` (en `fitts_navigation.py`), un `QStackedWidget` que contiene las tres pantallas (login, usuario, tester) indexadas. Al recibir `solicitar_tester` o `solicitar_usuario` cambia de índice con `setCurrentIndex` y dispara el método `arrancar()` del ViewModel correspondiente, que a su vez abre el diálogo de registro real (login de datos del usuario o diálogo de registro/importación del tester).

---

## 2. Botón para captura de pantalla

**Archivo:** `viewmodel/fitts_tester_vm.py` (líneas 107-122) y `view/fitts_tester_view.py` (líneas 467-469)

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

La captura en sí se hace con `QApplication.primaryScreen().grabWindow(0)`, que toma una imagen de toda la pantalla primaria (el argumento `0` referencia el escritorio, no una ventana específica). Después de capturar, la ventana se vuelve a maximizar y a activar para devolver el foco al usuario. Si la captura falla (`px.isNull()`), se notifica con un toast de error en lugar de continuar; si tuvo éxito, la imagen se entrega a `_cargar_pixmap`, que es el mismo punto de entrada que usa la carga desde archivo (punto 3), de modo que ambos caminos alimentan el mismo flujo de anotación de tareas.

---

## 3. Botón para abrir una imagen del explorador de archivos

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

El botón "Subir imagen" (`btn_cargar`) invoca `_cargar_imagen`, que abre el diálogo nativo del sistema operativo mediante `QFileDialog.getOpenFileName`, restringido a extensiones de imagen (`png`, `jpg`, `jpeg`, `bmp`, `webp`). Si el usuario cancela el diálogo, `ruta` viene vacía y no ocurre nada; si selecciona un archivo válido, se construye un `QPixmap` a partir de esa ruta.

Cuando el pixmap se carga correctamente (`not px.isNull()`), se delega a `_cargar_pixmap`, el mismo método que usa la captura de pantalla. Este método resetea el estado de anotación de la tarea anterior (`_restaurar_tarea_editando`, que reintegra a la lista una tarea que estuviera en edición), fija la nueva imagen como imagen activa, la carga en el lienzo (`canvas.cargar_imagen`), habilita los botones de marcar objetivo e inicio, y limpia las métricas mostradas para que el tester empiece a anotar sobre una imagen limpia.

---

## 4. Fórmula para calcular la métrica de Fitts de cada tarea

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

Este módulo (`model/fitts_model.py`) es la "fuente única de verdad" matemática del proyecto, según su propio docstring, compartida entre el módulo tester y el módulo usuario. Implementa la formulación de Shannon de la ley de Fitts, tal como la describe MacKenzie (1992), referenciado en el encabezado del archivo.

`calc_ID` calcula el Índice de Dificultad (ID) en bits, según `ID = log2(A/W + 1)`, donde `A` es la distancia (amplitud) al objetivo y `W` es el ancho efectivo del objetivo. Si `W` es cero o negativo se devuelve `0.0` para evitar una división por cero o un logaritmo indefinido.

`calc_MT` calcula el Tiempo de Movimiento teórico (MT) con la ecuación lineal `MT = a + b · ID`, usando las constantes globales `A_CONST` y `B_CONST` (documentadas en el punto 6). Este es el valor que el sistema espera que tarde un usuario en llegar al objetivo, y contra el cual se compara después el tiempo real medido durante la prueba (`mt_real`, calculado en el módulo usuario) para producir el delta que se ve en resultados y reportes.

---

## 5. Obtención de ancho, alto, punto de inicio y distancia del punto de inicio al objetivo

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

Esta lógica vive dentro de `CanvasConfig`, el widget de lienzo donde el tester anota la imagen capturada o cargada. El tester define dos elementos con el mouse: arrastra un rectángulo para marcar el objetivo (`MODO_OBJETIVO`) y hace un clic simple para marcar el punto de inicio (`MODO_INICIO`). Ambos gestos se manejan en `mousePressEvent`, `mouseMoveEvent` y `mouseReleaseEvent`.

El ancho y alto del objetivo se obtienen en `mouseReleaseEvent` restando las coordenadas iniciales y finales del arrastre (`w = abs(p2.x()-p1.x())`, `h = abs(p2.y()-p1.y())`), tras convertir las coordenadas de pantalla (escaladas por el zoom del lienzo) a coordenadas de la imagen original mediante `_a_orig`. Solo se acepta el rectángulo si supera 5 píxeles en ambas dimensiones, para descartar clics accidentales. El punto de inicio se obtiene igual de simple en `mousePressEvent`, guardando directamente la posición del clic convertida a coordenadas originales.

La distancia se calcula en `_emitir_si_lista`, que solo se ejecuta cuando ambos elementos (objetivo e inicio) ya están definidos. Primero calcula el centro del rectángulo objetivo (`cx`, `cy`), y luego llama a `dist(ix, iy, cx, cy)` (la función euclidiana del punto 4) para obtener `A`, la distancia entre el punto de inicio y el centro del objetivo. Con `A` y `W` ya calculados, esta misma función invoca `calc_ID` y `calc_MT` y empaqueta todo en un diccionario que se emite por la señal `configuracion_lista`, la cual el ViewModel del tester escucha para actualizar las tarjetas de métricas en pantalla.

---

## 6. Constantes a y b de la ecuación de la ley de Fitts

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

Estas dos constantes son los parámetros empíricos de la ecuación lineal de la ley de Fitts (`MT = a + b·ID`). `A_CONST` (el intercepto `a`) está fijado en `0`, y el comentario justifica esa elección: teóricamente una tarea sin dificultad (ID = 0) no debería requerir tiempo de movimiento, por lo que el valor ideal del intercepto es cero.

`B_CONST` (la pendiente `b`) está fijada en `237` ms/bit. El comentario cita como respaldo el trabajo de Soukoreff y MacKenzie sobre estandarización de evaluación de dispositivos apuntadores, señalando que el rendimiento típico de un mouse convencional está entre 3.7 y 4.9 bits/segundo, lo cual —al invertirse a milisegundos por bit— da un rango válido de 204 a 270 ms/bit. El valor elegido, 237, cae dentro de ese rango de referencia.

Ambas constantes son variables de módulo, definidas una sola vez y reutilizadas en todo el sistema: `calc_MT` las consume directamente, la clase envoltorio `FittsModel` las expone como atributos estáticos, y el exportador de JSON (punto 7) las registra dentro del bloque `"constantes"` del archivo exportado para dejar constancia con qué parámetros se generaron los tiempos teóricos de cada tarea.

---

## 7. Configurar los datos que se exportarán en el conjunto JSON (métricas de cada tarea y nombre de la prueba)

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
    "W_rect":     c["W_rect"],
    "ID":         round(c["ID"], 4),
    "mt_teorico": round(c["mt_teorico"], 2),
}
```

```python
with open(ruta, "w", encoding="utf-8") as f:
    json.dump({
        "version":         "3.0",
        "creado":          datetime.now().isoformat(),
        "constantes":      {"a": A_CONST, "b": B_CONST},
        "modelo_W":        "smaller_of",
        "nombre_conjunto": self.nombre_prueba,
        "tareas":          tareas_export,
    }, f, ensure_ascii=False, indent=2)
```

El primer bloque, dentro de `_guardar_tarea`, es donde se define la estructura de una tarea individual: toma el diccionario `config_actual` (que llega desde la señal `configuracion_lista` del canvas, ver punto 5) y arma un diccionario limpio con nombre, descripción, coordenadas y dimensiones del objetivo, punto de inicio, y las métricas calculadas (`A`, `W`, `ID`, `mt_teorico`), redondeando los valores numéricos para que el archivo final no arrastre precisión de punto flotante innecesaria.

El segundo bloque, dentro de `_exportar_json`, define la estructura del conjunto completo que se va a escribir a disco. Además de la lista de tareas (`tareas_export`), incluye metadatos de contexto: una versión de esquema (`"version": "3.0"`), una marca de tiempo de creación, las constantes `a` y `b` con las que se calcularon los tiempos teóricos (para que el archivo sea auto-descriptivo aunque cambien las constantes en el futuro), el criterio de cálculo del ancho (`"modelo_W": "smaller_of"`, el menor entre ancho y alto) y el nombre de la prueba (`self.nombre_prueba`), que el tester define al inicio del flujo mediante `DialogoRegistrarPrueba`.

Antes de armar el objeto final, el código itera cada tarea (`for i, t in enumerate(self.tareas)`) para generar un nombre de archivo de imagen asociado y adjuntarlo como el campo `"imagen"` de cada tarea; esto es lo que permite que el JSON funcione como un índice liviano que referencia imágenes guardadas por separado, en vez de embeber cada imagen dentro del propio JSON.

---

## 8. Exportar el conjunto en formato JSON

**Archivo:** `viewmodel/fitts_tester_vm.py` (líneas 318-361)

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
            json.dump({...}, f, ensure_ascii=False, indent=2)

        fitts_toast.mostrar_toast(
            self.view,
            f"JSON EXPORTADO CORRECTAMENTE\n{os.path.basename(ruta)}\n"
            f"Imágenes exportadas: {guardadas}")
        return True
    except Exception as ex:
        fitts_toast.mostrar_toast(
            self.view, f"ERROR AL EXPORTAR:\n{ex}", exito=False)
        return False
```

`_exportar_json` es la función que materializa en disco el conjunto de tareas configurado por el tester. Primero valida que exista al menos una tarea (`if not self.tareas: return False`) y llama a `_restaurar_tarea_editando()` para asegurarse de que ninguna tarea quede "atrapada" fuera de la lista si el tester estaba editándola en ese momento. Luego abre el diálogo nativo de guardado (`QFileDialog.getSaveFileName`), con `tareas_fitts.json` como nombre sugerido por defecto.

Por cada tarea, guarda la imagen asociada como un archivo `.png` independiente en la misma carpeta que el JSON, con un nombre generado a partir del índice y el nombre de la tarea (por ejemplo `captura_01_Boton_Guardar.png`), y elimina cualquier campo `imagen_b64` residual (usado solo para el guardado en MongoDB) antes de escribir el JSON, para no duplicar la imagen en dos formatos distintos dentro del mismo archivo de tareas.

El volcado real a disco ocurre con `json.dump(..., ensure_ascii=False, indent=2)`: `ensure_ascii=False` conserva tildes y caracteres especiales en español sin escaparlos, e `indent=2` produce un archivo legible por humanos. Si todo sale bien se notifica al tester cuántas imágenes se exportaron correctamente; si ocurre cualquier excepción (por ejemplo, permisos de escritura), se captura y se muestra como un toast de error en lugar de dejar que la aplicación se caiga. Esta función es invocada tanto por el botón "Exportar" directo como por `_exportar_y_guardar`, que además intenta sincronizar el conjunto con MongoDB si hay conexión disponible.

---

## 9. Implementar la carga del JSON mediante el explorador de archivos

**Archivo:** `viewmodel/fitts_usuario_vm.py` (líneas 127-153)

```python
def _cargar_json(self):
    ruta, _ = QFileDialog.getOpenFileName(
        self.view, "Abrir JSON de tareas", "", "JSON (*.json)"
    )
    if not ruta:
        return
    self.dir_json = os.path.dirname(ruta)
    with open(ruta, encoding="utf-8") as f:
        data = json.load(f)

    self.tareas = data.get("tareas", [])
    self.pixmaps = {}
    self.resultados = []
    self.tareas_completadas = set()
    self.idx_actual = -1
    self.view.lista_tareas.clear()
    self.view.btn_pdf.setEnabled(False)
    self.view.btn_csv.setEnabled(False)

    for t in self.tareas:
        img_path = os.path.join(self.dir_json, t["imagen"])
        px = QPixmap(img_path)
        self.pixmaps[t["imagen"]] = px if not px.isNull() else None
        self.view.lista_tareas.addItem(f"  {t['nombre']}")

    if self.tareas:
        self.view.lista_tareas.setCurrentRow(0)
```

Este método es el lado "usuario" (consumidor) del conjunto JSON exportado por el tester en el punto 8. Está conectado al botón `btn_cargar` del módulo Usuario y abre el mismo tipo de diálogo nativo del sistema operativo, pero en modo apertura (`getOpenFileName`) en lugar de guardado, filtrado también a archivos `.json`.

Al seleccionar un archivo, guarda la carpeta contenedora en `self.dir_json` —dato clave porque el JSON no embebe las imágenes, solo referencia sus nombres de archivo (campo `"imagen"`, ver punto 7), así que hace falta saber en qué carpeta buscarlas—. Carga el contenido con `json.load` y extrae la lista de tareas del campo `"tareas"`. Antes de poblar la nueva lista, reinicia todo el estado de una sesión anterior (pixmaps, resultados, tareas completadas, índice actual) para que cargar un nuevo conjunto no arrastre datos de una prueba previa.

Finalmente, itera cada tarea del JSON y reconstruye su imagen asociada uniendo `dir_json` con el nombre relativo guardado en `t["imagen"]`, cargándola como `QPixmap`; si la imagen no se encuentra o está corrupta, guarda `None` en su lugar en vez de fallar toda la carga. Cada tarea se agrega también como un ítem visual en `lista_tareas`, y si hay al menos una tarea cargada, selecciona automáticamente la primera fila (`setCurrentRow(0)`) para que el usuario pueda empezar la prueba de inmediato.
