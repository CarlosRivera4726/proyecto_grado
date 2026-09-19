# Documentación funcional y técnica — Sprint 2: Persistencia, Conexión a Base de Datos y Medición de Tiempos/Trayectorias

Este documento describe, con evidencia de código fuente, diseño arquitectónico y referencias exactas en el proyecto, la implementación de los ítems del **Sprint 2**:

| Código | Prioridad | Elemento del Backlog | Responsable |
|:---:|:---:|:---|:---:|
| **SB10** | Alta | Configurar la carga de la imagen, métricas y cada tarea del JSON (Botón «Exportar a JSON y Guardar») | Equipo de Desarrollo |
| **SB11** | Alta | Implementar la conexión a MongoDB (Configuración, cliente y creación de índices) | Equipo de Desarrollo |
| **SB12** | Alta | Implementar la visualización de los conjuntos disponibles (Consulta en base de datos y diálogo de selección) | Equipo de Desarrollo |
| **SB13** | Alta | Configurar la carga de los datos del conjunto disponible seleccionado (Lógica tras el clic en el botón «Cargar conjunto») | Equipo de Desarrollo |
| **SB14** | Alta | Configurar el guardado de la cantidad de tiempo al realizar una tarea (Medición con temporizador de alta precisión y cálculo de métricas) | Equipo de Desarrollo |
| **SB15** | Alta | Configurar el guardado de la trayectoria del mouse al realizar una tarea (Muestreo continuo de coordenadas, interpolación y mapa de calor) | Equipo de Desarrollo |

---

## 1. SB10 — Configurar la carga de la imagen, métricas y cada tarea del JSON (Botón «Exportar a JSON y Guardar»)

**Archivos:** `view/fitts_tester_view.py` (líneas 665-667), `viewmodel/fitts_tester_vm.py` (líneas 113, 327-384, 493-540)

```python
# view/fitts_tester_view.py
self.btn_exportar = QPushButton("Exportar a JSON y guardar")
self.btn_exportar.setStyleSheet(qss_btn_primario())
pdl.addWidget(self.btn_exportar)
```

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

Al pulsar el botón «Exportar a JSON y guardar», se valida que existan tareas anotadas y una imagen válida. Si se confirma el guardado del JSON local mediante `QFileDialog`, el orquestador verifica la autenticación en la nube. Si no hay una sesión abierta, solicita las credenciales mediante un diálogo modal (`_iniciar_sesion()`), y finalmente serializa las capturas en Base64 para persistir el conjunto completo en MongoDB (`_guardar_mongodb()`).

---

## 2. SB11 — Implementar la conexión a MongoDB (Configuración, cliente y creación de índices)

**Archivos:** `config/settings.py` (líneas 28-36), `db/fitts_db.py` (líneas 30-80)

```python
# config/settings.py
MONGO_URI: str = os.getenv(
    "MONGO_URI",
    "mongodb+srv://carlosrivera717:xxxx@proyectogrado.e8l30wb.mongodb.net/?retryWrites=true&w=majority&appName=proyectogrado"
)
MONGO_DB: str = os.getenv("MONGO_DB", "fitts_lab")
```

```python
# db/fitts_db.py
_cliente: MongoClient = None

def get_client() -> MongoClient:
    global _cliente
    if _cliente is None:
        _cliente = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return _cliente

def conectar(reintentar: bool = True) -> Database:
    try:
        cliente = get_client()
        cliente.admin.command("ping")
        db = cliente[MONGO_DB]
        _crear_indices(db)
        return db
    except ConnectionFailure as exc:
        ...
```

La conexión utiliza el patrón Singleton mediante `get_client()`, manteniendo una única instancia de `MongoClient` para todo el ciclo de vida de la aplicación con un timeout de selección de 5000 ms. Al invocar `conectar()`, se ejecuta el comando de diagnóstico `{"ping": 1}` contra el servidor y se crean automáticamente los índices únicos: `usuario` en la colección `testers`, y un índice compuesto `(nombre, creado_por)` en `conjuntos_prueba`.

---

## 3. SB12 — Implementar la visualización de los conjuntos disponibles

**Archivos:** `view/fitts_login_view.py` (líneas 350-420), `db/fitts_db.py` (líneas 191-206)

```python
# db/fitts_db.py
def listar_conjuntos_resumen() -> list:
    db = conectar()
    conjuntos = list(
        db.conjuntos_prueba.find().sort("creado_en", DESCENDING)
    )
    resumen = []
    for c in conjuntos:
        resumen.append({
            "_id": str(c.get("_id")),
            "nombre": c.get("nombre", "Sin nombre"),
            "creado_por": c.get("creado_por", "—"),
            "creado_en": c.get("creado_en"),
            "num_tareas": len(c.get("tareas", [])),
            "tareas": c.get("tareas", [])
        })
    return resumen
```

La función `listar_conjuntos_resumen()` consulta en MongoDB los conjuntos existentes ordenados descendentemente por fecha. En la vista (`FittsLoginView`), el diálogo de conjuntos despliega una lista formateada con el título de la prueba, la cantidad de tareas que contiene y el autor del conjunto, permitiendo al usuario seleccionar cuál desea evaluar.

---

## 4. SB13 — Configurar la carga de los datos del conjunto disponible seleccionado

**Archivos:** `db/fitts_db.py` (líneas 272-277), `viewmodel/fitts_usuario_vm.py`

```python
# db/fitts_db.py
def obtener_conjunto(conjunto_id: str) -> dict:
    db  = conectar()
    doc = db.conjuntos_prueba.find_one({"_id": ObjectId(conjunto_id)})
    if doc is None:
        raise ValueError(f"Conjunto {conjunto_id} no encontrado.")
    return doc
```

Al seleccionar un conjunto y pulsar «Cargar conjunto», el diálogo extrae el `_id` de MongoDB y recupera el documento completo mediante `fitts_db.obtener_conjunto(sel_id)`. Se decodifican las imágenes en base64 reconstruyéndolas como objetos `QPixmap`, se puebla la lista de tareas y se selecciona automáticamente la primera tarea para comenzar la prueba.

---

## 5. SB14 — Configurar el guardado de la cantidad de tiempo al realizar una tarea

**Archivos:** `view/fitts_usuario_view.py` (líneas 370-409), `db/fitts_db.py` (líneas 297-345)

```python
# view/fitts_usuario_view.py
def iniciar_directo(self):
    ...
    self.t_inicio = 0.0
    self.fase = self.FASE_MOVER
    self._timer_timeout.start(60000)

def mouseMoveEvent(self, e):
    if self.fase == self.FASE_MOVER:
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
    mt_t = calc_MT(A, W)

    self.resultado = {
        "nombre":     self.tarea.get("nombre", ""),
        "timeout":    timeout,
        "A":          A,
        "W":          W,
        "ID":         calc_ID(A, W),
        "mt_teorico": mt_t,
        "mt_real":    tiempo_ms,
        "delta":      tiempo_ms - mt_t,
    }
    self.fase = self.FASE_FIN
    self._timer_timeout.stop()
    self.prueba_completada.emit(self.resultado)
```

La medición del tiempo utiliza `time.perf_counter()`, un temporizador monótono de alta resolución inmune a ajustes en el reloj del sistema. El conteo inicia con el primer movimiento del usuario y finaliza al alcanzar el objetivo. Se calcula la duración en milisegundos (`tiempo_ms = (t_fin - t_inicio) * 1000`) y se contrasta contra la predicción teórica ($MT = a + b \cdot ID$), generando el delta $\Delta$ para auditoría y persistencia.

---

## 6. SB15 — Configurar el guardado de la trayectoria del mouse al realizar una tarea

**Archivos:** `view/fitts_usuario_view.py`, `model/fitts_heatmap.py`, `db/fitts_db.py`

```python
def mouseMoveEvent(self, e):
    self.mouse_w = e.position().toPoint()
    if self.fase == self.FASE_MOVER:
        if self.t_inicio == 0:
            self.t_inicio = time.perf_counter()
            self.tiempos_tray[0] = self.t_inicio
        pt = self._a_original(self.mouse_w)
        self.trayectoria.append(pt)
        self.tiempos_tray.append(time.perf_counter())
    self.update()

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

Cada evento de movimiento registra la coordenada en el sistema espacial de la imagen original (`_a_original`) junto a su estampa temporal. Las estampas se normalizan de forma relativa ($t - t_{\text{inicio}}$). Mediante `_interpolate_trajectory()`, los trayectos se subdividen cada 4 píxeles para ponderar adecuadamente la permanencia temporal y renderizar mapas de calor continuos de uso, guardando además el recuento de puntos y duración total en los reportes y en MongoDB.
