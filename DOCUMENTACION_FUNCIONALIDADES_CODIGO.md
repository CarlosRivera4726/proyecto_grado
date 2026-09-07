# Documentación funcional y técnica — Fitts Lab (Módulos de Ejecución, Persistencia y Métricas)

Este documento describe, con evidencia de código y referencias exactas en el proyecto, cómo está implementado cada uno de los siguientes requerimientos:

1. **Configurar la carga de la imagen, métricas y cada tarea del JSON** (Botón «Exportar a JSON y Guardar»)
2. **Implementar la conexión a MongoDB** (Configuración, cliente y creación de índices)
3. **Implementar la visualización de los conjuntos disponibles** (Consulta en base de datos y diálogo de selección)
4. **Configurar la carga de los datos del conjunto disponible seleccionado** (Lógica tras el clic en el botón «Cargar conjunto»)
5. **Configurar el guardado de la cantidad de tiempo al realizar una tarea** (Medición con temporizador de alta precisión y cálculo de métricas)
6. **Configurar el guardado de la trayectoria del mouse al realizar una tarea** (Muestreo continuo de coordenadas, interpolación y mapa de calor)

---

## 1. Configurar la carga de la imagen, métricas y cada tarea del JSON (Botón «Exportar a JSON y Guardar»)

**Archivos:** `view/fitts_tester_view.py` (líneas 665-667), `viewmodel/fitts_tester_vm.py` (líneas 113, 327-384, 493-540)

### Interfaz gráfica (Vista)
```python
# view/fitts_tester_view.py
self.btn_exportar = QPushButton("Exportar a JSON y guardar")
self.btn_exportar.setStyleSheet(qss_btn_primario())
pdl.addWidget(self.btn_exportar)
```

### Conexión y método orquestador (ViewModel)
```python
# viewmodel/fitts_tester_vm.py
self.view.btn_exportar.clicked.connect(self._exportar_y_guardar)

def _exportar_y_guardar(self):
    if not self.tareas or not self._pixmap_activo or self._pixmap_activo.isNull():
        fitts_toast.mostrar_toast(
            self.view, "PRIMERO CAPTURE O SUBA UNA IMAGEN Y DEFINA LAS TAREAS", exito=False)
        return
    self._restaurar_tarea_editando()
    if not self._exportar_json():
        return
    if not self.mongo_activo and MONGO_OK:
        self._iniciar_sesion()
    if self.mongo_activo:
        self._guardar_mongodb()
```

### Exportación del archivo JSON y guardado de imágenes
```python
# viewmodel/fitts_tester_vm.py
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
            }, f, ensure_ascii=False, indent=2)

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

### Serialización de imágenes en Base64 y persistencia en MongoDB
```python
# viewmodel/fitts_tester_vm.py
def _guardar_mongodb(self):
    if not self.tareas or not self.mongo_activo:
        return
    nombre_conjunto = self.conjunto_cargado_nom if self._mongo_modo \
        else (self.nombre_prueba or "Conjunto sin nombre")
    tareas_mongo = []
    sin_imagen = []
    for i, t in enumerate(self.tareas):
        tc = dict(t)
        tc.pop("imagen", None)
        px = self._pixmaps.get(i)
        if px and not px.isNull():
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            px.save(buf, "PNG")
            buf.close()
            tc["imagen_b64"] = base64.b64encode(ba.data()).decode()
        else:
            sin_imagen.append(tc.get("nombre", "?"))
        tareas_mongo.append(tc)

    try:
        cid = self.conjunto_cargado_id if self._mongo_modo else None
        fitts_db.guardar_conjunto(nombre_conjunto, tareas_mongo, nombre_conjunto, cid)
        self.usuario_actual = nombre_conjunto
        self.nombre_prueba = nombre_conjunto
        self.conjunto_cargado_nom = nombre_conjunto
        dlg = fitts_login_view.DialogoRegistroExitoso(self.view)
        dlg.exec()
    except Exception as ex:
        fitts_toast.mostrar_toast(
            self.view, f"NO SE PUDO GUARDAR EN MONGODB:\n{ex}", exito=False)
```

**Descripción:**
El botón `btn_exportar` ejecuta `_exportar_y_guardar()`, el cual realiza un doble flujo de persistencia: local y en la nube. Primero valida que existan tareas definidas y una imagen cargada; luego llama a `_exportar_json()`, donde se abre un explorador de archivos para guardar un archivo `.json` con el nombre de la prueba, constantes matemáticas ($a$ y $b$) y la lista de tareas con sus métricas calculadas ($A$, $W$, $ID$, $MT$), guardando a su vez cada captura física como imagen `.png` en el mismo directorio. Si la conexión a MongoDB está disponible, `_guardar_mongodb()` serializa cada imagen a formato Base64 (`imagen_b64`) e inserta el conjunto completo en la colección `conjuntos_prueba` de MongoDB.

---

## 2. Implementar la conexión a MongoDB

**Archivos:** `config/fitts_config.py` (líneas 1-40), `db/fitts_db.py` (líneas 13-40)

### Configuración y lectura de credenciales seguras
```python
# config/fitts_config.py
import os
from pathlib import Path

# Carga de variables de entorno desde .env
_env_path = Path(__file__).parent.parent / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip())

MONGO_PASSWORD = os.environ.get("MONGO_PASSWORD", "").strip('\"\'')
MONGO_USER     = os.environ.get("MONGO_USER", "").strip('\"\'')
MONGO_CLUSTER  = os.environ.get("MONGO_CLUSTER", "").strip('\"\'')
DB_NAME        = os.environ.get("FITTS_DB_NAME", "fitts_lab").strip('\"\'')

MONGO_URI = (
    f"mongodb+srv://{MONGO_USER}:{MONGO_PASSWORD}"
    f"@{MONGO_CLUSTER}/?appName=Cluster0"
)
```

### Inicialización de cliente, conexión y creación de índices
```python
# db/fitts_db.py
from pymongo import MongoClient, DESCENDING, IndexModel, ASCENDING
from config import MONGO_URI, DB_NAME

_client = None
_db     = None

def conectar():
    global _client, _db
    if _db is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        _client.admin.command("ping")  # Verifica conectividad real
        _db = _client[DB_NAME]
        _crear_indices(_db)
    return _db

def _crear_indices(db):
    db.conjuntos_prueba.create_indexes([
        IndexModel([("creado_en",  DESCENDING)]),
        IndexModel([("creado_por", ASCENDING)]),
    ])
    db.resultados.create_indexes([
        IndexModel([("conjunto_id", ASCENDING)]),
        IndexModel([("usuario",     ASCENDING)]),
        IndexModel([("fecha",       DESCENDING)]),
    ])
    db.usuarios.create_indexes([
        IndexModel([("nombre", ASCENDING)], unique=True),
    ])
```

**Descripción:**
La capa de base de datos implementa el patrón *Singleton* mediante las variables globales `_client` y `_db`, garantizando que la aplicación mantenga una única conexión activa hacia el clúster de MongoDB Atlas. Las credenciales se leen desde el archivo protegido `.env` sin exponer contraseñas en el código fuente. La función `conectar()` ejecuta una verificación inmediata (`ping`) con un tiempo límite de espera de 5 segundos (`serverSelectionTimeoutMS=5000`) para evitar congelar la interfaz gráfica si no hay conexión a internet. Adicionalmente, `_crear_indices()` optimiza automáticamente las búsquedas y ordenamientos en las colecciones `conjuntos_prueba`, `resultados` y `usuarios`.

---

## 3. Implementar la visualización de los conjuntos disponibles

**Archivos:** `db/fitts_db.py` (líneas 96-103), `viewmodel/fitts_usuario_vm.py` (líneas 219-236), `view/fitts_login_view.py` (líneas 215-254)

### Consulta a la base de datos
```python
# db/fitts_db.py
def listar_conjuntos() -> list:
    db = conectar()
    return list(
        db.conjuntos_prueba.find(
            {}, {"nombre": 1, "creado_por": 1, "creado_en": 1}
        ).sort("creado_en", DESCENDING)
    )
```

### Invocación y control en el ViewModel
```python
# viewmodel/fitts_usuario_vm.py
def _cargar_mongodb(self):
    if not MONGO_OK:
        fitts_toast.mostrar_toast(self.view, "MONGODB NO DISPONIBLE", exito=False)
        return False
    try:
        conjuntos = fitts_db.listar_conjuntos()
    except Exception as ex:
        fitts_toast.mostrar_toast(
            self.view, f"NO SE PUDO CONECTAR A MONGODB:\n{ex}", exito=False)
        return False
    if not conjuntos:
        fitts_toast.mostrar_toast(
            self.view, "NO HAY CONJUNTOS DE PRUEBA GUARDADOS EN MONGODB", exito=False)
        return False

    dlg = fitts_login_view.SelectorConjuntoDialog(conjuntos, self.view)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return None
```

### Diálogo de visualización gráfica de los conjuntos
```python
# view/fitts_login_view.py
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
        ...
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
```

**Descripción:**
Para mostrar los conjuntos disponibles guardados en la nube, `fitts_db.listar_conjuntos()` proyecta únicamente los metadatos esenciales (`nombre`, `creado_por`, `creado_en`), optimizando la transferencia de datos. El ViewModel valida la respuesta y despliega el diálogo modal `SelectorConjuntoDialog`. Este diálogo puebla un `QListWidget` mostrando cada conjunto con su autor y fecha de creación formateada, almacenando internamente el identificador único `_id` de MongoDB en cada ítem mediante `Qt.ItemDataRole.UserRole`.

---

## 4. Configurar la carga de los datos del conjunto disponible seleccionado

**Archivos:** `view/fitts_login_view.py` (líneas 255-275), `viewmodel/fitts_usuario_vm.py` (líneas 237-275), `db/fitts_db.py` (líneas 105-110)

### Evento del botón «Cargar conjunto» en el diálogo
```python
# view/fitts_login_view.py
btn_sel = QPushButton("Cargar conjunto")
btn_sel.clicked.connect(self._aceptar)

def _aceptar(self):
    item = self.lista.currentItem()
    if not item:
        fitts_toast.mostrar_toast(
            self.parent() or self, "SELECCIONA UN CONJUNTO PARA CONTINUAR", exito=False)
        return
    self.conjunto_id_seleccionado = item.data(Qt.ItemDataRole.UserRole)
    self.accept()
```

### Descarga y decodificación de las tareas del conjunto seleccionado
```python
# viewmodel/fitts_usuario_vm.py
sel_id = dlg.conjunto_id_seleccionado
if not sel_id:
    return None
try:
    conjunto = fitts_db.obtener_conjunto(sel_id)
except Exception as ex:
    fitts_toast.mostrar_toast(
        self.view, f"NO SE PUDO CARGAR EL CONJUNTO:\n{ex}", exito=False)
    return False

self.tareas = []
self.pixmaps = {}
self.resultados = []
self.tareas_completadas = set()
self.idx_actual = -1
self.conjunto_actual_id = sel_id
self.conjunto_actual_nom = conjunto.get("nombre", "")
self.view.lista_tareas.clear()

for t in conjunto.get("tareas", []):
    tc = dict(t)
    b64 = tc.pop("imagen_b64", "")
    key = tc.get("nombre", f"tarea_{len(self.tareas)}")
    tc["imagen"] = key
    if b64:
        px = QPixmap()
        px.loadFromData(base64.b64decode(b64))
        self.pixmaps[key] = px if not px.isNull() else None
    else:
        self.pixmaps[key] = None
    self.tareas.append(tc)
    self.view.lista_tareas.addItem(f"  {tc['nombre']}")

if self.tareas:
    self.view.lista_tareas.setCurrentRow(0)
return True
```

### Consulta del documento completo en base de datos
```python
# db/fitts_db.py
def obtener_conjunto(conjunto_id: str) -> dict:
    db  = conectar()
    doc = db.conjuntos_prueba.find_one({"_id": ObjectId(conjunto_id)})
    if doc is None:
        raise ValueError(f"Conjunto {conjunto_id} no encontrado.")
    return doc
```

**Descripción:**
Al hacer clic en el botón «Cargar conjunto», el diálogo extrae el `_id` de MongoDB asociado al elemento seleccionado en la lista y retorna `Accepted`. En el ViewModel, `fitts_db.obtener_conjunto(sel_id)` recupera el documento completo con todas sus tareas. Luego, se limpian las colecciones en memoria de la sesión previa y se recorre cada tarea: se extrae la cadena codificada en Base64 (`imagen_b64`), se decodifica en bytes binarios con `base64.b64decode()` y se reconstruye como un objeto gráfico `QPixmap` con `px.loadFromData()`. Finalmente, las tareas se insertan en la lista visual del usuario (`lista_tareas`) y se selecciona automáticamente la primera tarea para comenzar la prueba.

---

## 5. Configurar el guardado de la cantidad de tiempo al realizar una tarea

**Archivos:** `view/fitts_usuario_view.py` (líneas 100-111, 148-155, 169-203), `viewmodel/fitts_usuario_vm.py` (líneas 354-383), `db/fitts_db.py` (líneas 130-178)

### Medición de tiempo con `time.perf_counter()` (Canvas)
```python
# view/fitts_usuario_view.py
def iniciar_directo(self):
    ...
    self.t_inicio = 0.0
    self.fase = self.FASE_MOVER
    self._timer_timeout.start(60000)  # Límite máximo de 1 minuto

def mouseMoveEvent(self, e):
    if self.fase == self.FASE_MOVER:
        # El cronómetro arranca en el primer movimiento intencional del usuario
        if self.t_inicio == 0:
            self.t_inicio = time.perf_counter()
            self.tiempos_tray[0] = self.t_inicio
        ...

def _finalizar_tarea(self, timeout=False):
    if not self.tarea:
        return
    t_fin = time.perf_counter()
    tiempo_ms = (t_fin - self.t_inicio) * 1000 if self.t_inicio else 0
    
    A = self.tarea.get("A", 0)
    W = self.tarea.get("W", 0)
    mt_t = calc_MT(A, W)  # Tiempo de movimiento teórico según Ley de Fitts

    self.resultado = {
        "nombre":     self.tarea.get("nombre", ""),
        "timeout":    timeout,
        "A":          A,
        "W":          W,
        "ID":         calc_ID(A, W),
        "mt_teorico": mt_t,
        "mt_real":    tiempo_ms,
        "delta":      tiempo_ms - mt_t,
        ...
    }
    self.fase = self.FASE_FIN
    self._timer_timeout.stop()
    self.prueba_completada.emit(self.resultado)
```

### Recepción en el ViewModel y persistencia en base de datos
```python
# viewmodel/fitts_usuario_vm.py
def _on_resultado(self, res: dict):
    self.resultados.append(res)
    self.tareas_completadas.add(self.idx_actual)
    self.view.m_mtr.set(f"{res['mt_real']:.0f}")
    diferencia = res["delta"]
    self.view.m_dif.set(
        f"{diferencia:+.0f}",
        "#3FB950" if diferencia <= 0 else "#E3B341",
    )
    ...
    if self.mongo_activo and self.conjunto_actual_id:
        fitts_db.guardar_resultado(
            self.conjunto_actual_id,
            self.conjunto_actual_nom,
            self.usuario_actual,
            resultado_clean,
        )
```

### Registro consolidado de tiempos en la sesión (MongoDB)
```python
# db/fitts_db.py
def guardar_sesion_usuario(datos_usuario: dict, conjunto_id: str,
                           conjunto_nombre: str, resultados: list,
                           resumen: dict = None) -> str:
    total = len(resultados)
    mt_real_avg = sum(r.get("mt_real", 0) for r in resultados) / total
    mt_teorico_avg = sum(r.get("mt_teorico", 0) for r in resultados) / total
    delta_avg = sum(r.get("delta", 0) for r in resultados) / total
    ...
    # Guarda en MongoDB el tiempo real, teórico, delta y el promedio global
```

**Descripción:**
La medición del tiempo utiliza `time.perf_counter()`, un temporizador monótono de alta resolución del sistema operativo inmune a cambios en el reloj del sistema. El conteo no empieza arbitrariamente al cargar la pantalla, sino en el instante exacto en que el usuario ejecuta su primer movimiento de mouse desde el punto inicial fijado (`t_inicio = time.perf_counter()`). Al completarse la tarea o pulsar sobre el objetivo, `_finalizar_tarea()` registra `t_fin`, calcula la duración en milisegundos (`tiempo_ms = (t_fin - t_inicio) * 1000`) y la compara contra el tiempo teórico de Fitts ($MT = a + b \cdot ID$), generando el valor $\Delta$ (delta). Estos valores se reflejan inmediatamente en la interfaz y se envían a MongoDB para auditoría y generación de estadísticas de desempeño.

---

## 6. Configurar el guardado de la trayectoria del mouse al realizar una tarea

**Archivos:** `view/fitts_usuario_view.py` (líneas 100-106, 143-156, 177-196, 204-250), `db/fitts_db.py` (líneas 169-174)

### Inicialización y muestreo en tiempo real
```python
# view/fitts_usuario_view.py
def iniciar_directo(self):
    ...
    ix, iy = self.tarea["ini_x"], self.tarea["ini_y"]
    iw = self._a_widget(ix, iy)
    QCursor.setPos(self.mapToGlobal(iw))  # Fija el cursor en la posición inicial
    self.trayectoria  = [QPointF(ix, iy)]
    self.tiempos_tray = [0.0]

def mouseMoveEvent(self, e):
    self.mouse_w = e.position().toPoint()
    if self.fase == self.FASE_MOVER:
        if self.t_inicio == 0:
            self.t_inicio = time.perf_counter()
            self.tiempos_tray[0] = self.t_inicio
        # Transforma las coordenadas de la ventana a las dimensiones reales de la imagen
        pt = self._a_original(self.mouse_w)
        self.trayectoria.append(pt)
        self.tiempos_tray.append(time.perf_counter())
    self.update()
```

### Empaquetado y normalización relativa de la trayectoria
```python
# view/fitts_usuario_view.py
def _finalizar_tarea(self, timeout=False):
    ...
    tiempos_relativos = [
        t - self.t_inicio for t in self.tiempos_tray
    ] if self.t_inicio else []

    self.resultado = {
        ...
        "trayectoria":  [(p.x(), p.y()) for p in self.trayectoria],
        "tiempos_tray": tiempos_relativos,
        "clics_posiciones": self.clics,
        "cantidad_clics": len(self.clics),
        "heatmap": None,
    }
    heatmap = self._generar_heatmap()
    if heatmap:
        self.resultado["heatmap"] = heatmap
```

### Interpolación de la trayectoria para el mapa de calor (Heatmap)
```python
# view/fitts_usuario_view.py
def _interpolate_trajectory(self, spacing=4.0):
    puntos = [(p.x(), p.y()) for p in self.trayectoria]
    tiempos = list(self.tiempos_tray)
    if len(puntos) < 2:
        return [(puntos[0][0], puntos[0][1], 0.0)] if puntos else []
    interpolada = []
    for i in range(1, len(puntos)):
        x0, y0 = puntos[i - 1]
        x1, y1 = puntos[i]
        dt = tiempos[i] - tiempos[i - 1]
        longitud = math.hypot(x1 - x0, y1 - y0)
        pasos = max(1, int(longitud / spacing))
        tiempo_segmento = dt / pasos
        for paso in range(pasos):
            factor = paso / pasos
            interpolada.append((
                x0 + (x1 - x0) * factor,
                y0 + (y1 - y0) * factor,
                tiempo_segmento,
            ))
    interpolada.append((puntos[-1][0], puntos[-1][1], 0.0))
    return interpolada
```

### Almacenamiento resumido de la trayectoria en la base de datos
```python
# db/fitts_db.py
item = {
    "nombre": r.get("nombre", ""),
    "puntos_trayectoria": len(r.get("trayectoria", [])),
    "duracion_trayectoria": round(float(
        r.get("tiempos_tray", [])[-1]
        if r.get("tiempos_tray") else r.get("mt_real", 0) / 1000
    ), 4),
    "clics": int(r.get("cantidad_clics", 0)),
}
```

**Descripción:**
El seguimiento del mouse inicia fijando el cursor físico del sistema operativo en el centro del punto de inicio mediante `QCursor.setPos()`. Cada evento de movimiento en `mouseMoveEvent()` convierte la coordenada actual del widget (`mouse_w`) al sistema de coordenadas de la imagen original (`_a_original`) sin verse afectado por el escalado o redimensionamiento de la ventana. Se registran pares ordenados $(x, y)$ junto con la marca de tiempo precisa en `self.trayectoria` y `self.tiempos_tray`. Al terminar la tarea, las estampas de tiempo se normalizan de forma relativa ($t - t_{\text{inicio}}$). Mediante `_interpolate_trajectory()`, se subdividen los trayectos rápidos cada 4 píxeles para ponderar adecuadamente la permanencia temporal y renderizar mapas de calor continuos de uso, guardando además el recuento de puntos y duración total en los reportes y en MongoDB.
