# Documentación funcional y técnica — Sprint 4: mejoras de acceso, pruebas web, supervisión, historial y administración

Este documento describe, con evidencia del código actual, las mejoras del **Sprint 4** expuestas en `docs/MONOGRAFIA SEPTIEMBRE 28.docx`, sección 2.5.4 e ilustraciones 96–115. El sprint recoge ampliaciones de funciones previas y capacidades nuevas; no sustituye la descripción de SB01–SB20 de los tres sprints anteriores.

La tabla de pila de sprint de la monografía termina en **SB20**. Por ello, `S4-01` a `S4-06` son **identificadores de organización de este documento**, no nuevos códigos oficiales del backlog. La fuente no asigna prioridad, estimación ni responsable por cada mejora, y esos datos no se infieren.

| Código documental | Prioridad | Elemento del Sprint 4 | Estimación | Responsable |
|:---:|:---:|:---|:---:|:---:|
| **S4-01** | No consignada | Renovar el acceso, la identidad visual y los roles Tester/Super Tester | No consignada | No consignado |
| **S4-02** | No consignada | Diseñar pruebas sobre páginas web e importar conjuntos desde JSON o MongoDB | No consignada | No consignado |
| **S4-03** | No consignada | Consultar y buscar el historial; exportar reportes PDF/CSV desde el lado Tester | No consignada | No consignado |
| **S4-04** | No consignada | Supervisar sesiones en vivo y decidir continuar o repetir cada tarea | No consignada | No consignado |
| **S4-05** | No consignada | Administrar testers, roles, conjuntos y sesiones desde el panel Super Tester | No consignada | No consignado |
| **S4-06** | No consignada | Mejorar la ejecución web del usuario, la preparación de la tarea y la retroalimentación | No consignada | No consignado |

---

## 1. S4-01 — Renovar el acceso, la identidad visual y los roles

**Archivos involucrados:** `view/fitts_login_view.py:956-1193,1211-1240`, `view/fitts_logo_helper.py:123-213`, `db/fitts_db.py:74-154,162-196`.  
**Fuente funcional:** monografía, ilustraciones 96 y 113.

### Descripción Funcional

La pantalla inicial separa el ingreso del Tester del acceso de la persona que realiza la evaluación. Presenta el logo de Fitts Lab y el del laboratorio de usabilidad. El registro inicial crea al primer Tester como `super_tester`; después, el acceso acepta usuario o correo y verifica la contraseña. El rol determina el acceso al panel administrativo.

### Evidencia de Código

#### 1. Identidad visual del inicio (`view/fitts_login_view.py:1224-1240`)

```python
fila_logos = QHBoxLayout()
fila_logos.setAlignment(Qt.AlignmentFlag.AlignCenter)
fila_logos.setSpacing(20)

self.lbl_logo = QLabel()
self.lbl_logo.setObjectName("logo_inicio")
self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
configurar_logo_dinamico(self.lbl_logo, max_w=190, max_h=120, parent_widget=self)
fila_logos.addWidget(self.lbl_logo)

self.lbl_logo_ux = QLabel()
self.lbl_logo_ux.setObjectName("logo_inicio")
self.lbl_logo_ux.setAlignment(Qt.AlignmentFlag.AlignCenter)
px_ux = obtener_pixmap_logo_ux(max_w=140, max_h=90)
if px_ux and not px_ux.isNull():
    self.lbl_logo_ux.setPixmap(px_ux)
fila_logos.addWidget(self.lbl_logo_ux)
```

#### 2. Asignación de rol y autenticación (`db/fitts_db.py:91-98,128-146`)

Al registrar la primera cuenta, `registrar_tester()` consulta el número de testers y asigna `super_tester` si no existe ninguno; los registros posteriores reciben un rol permitido. `autenticar_tester()` busca por `usuario` o `correo`, rechaza cuentas inactivas y verifica el hash de contraseña antes de devolver los datos. La función de registro almacena `password_hash` y `salt`, y no los devuelve al consumidor (`db/fitts_db.py:106-125`).

### Explicación Técnica

`DialogoLoginTester` distingue el alta inicial del formulario ordinario. `configurar_logo_dinamico()` usa el logo local y puede actualizarlo desde MongoDB sin bloquear la vista. La autorización administrativa no depende solo de ocultar botones: las operaciones de roles y eliminación también se protegen en `db/fitts_db.py`.

---

## 2. S4-02 — Diseñar pruebas web e importar conjuntos

**Archivos involucrados:** `viewmodel/fitts_web_tester_vm.py:152-263,485-578,676-727`, `view/fitts_web_tester_view.py`, `model/fitts_web_scripts.py`.  
**Fuente funcional:** monografía, ilustraciones 97–99.

### Descripción Funcional

El Tester puede registrar una prueba con nombre y URL, cargar un conjunto JSON local o seleccionar uno existente en MongoDB. La tarea ya no se limita a una imagen plana: el Tester inspecciona la página real en un `QWebEngineView`, marca el elemento objetivo del DOM y un punto de inicio. El módulo conserva selector CSS, geometría, scroll, resolución y métricas para reproducir la tarea después.

### Evidencia de Código

#### 1. Dos rutas de importación (`viewmodel/fitts_web_tester_vm.py:152-165,171-207`)

`_cargar_conjunto_inicio()` abre un `QFileDialog`, lee `doc["tareas"]`, rechaza un JSON sin tareas y aplica el conjunto. `_cargar_conjunto_mongo()` llama a `fitts_db.listar_conjuntos()`, presenta un `SelectorConjuntoDialog`, recupera el documento con `fitts_db.obtener_conjunto()` y aplica sus tareas. Ambas rutas confluyen en `_aplicar_conjunto_cargado()` (`viewmodel/fitts_web_tester_vm.py:209-237`).

#### 2. Registro y captura de la tarea (`viewmodel/fitts_web_tester_vm.py:239-263,485-517,537-565`)

```python
def _anadir_tarea(self):
    if not self.elemento_activo:
        fitts_toast.mostrar_toast(self.view, "DEBES SELECCIONAR UN ELEMENTO OBJETIVO (DOM)", exito=False)
        return

    if not self.punto_inicio:
        fitts_toast.mostrar_toast(self.view, "DEBES FIJAR LA POSICIÓN INICIAL DE LA PRUEBA", exito=False)
        return
```

El registro de tarea incluye `tipo="web"`, `url`, `selector_css`, coordenadas del objetivo e inicio en viewport y página, `scroll_x/y`, `resolucion_w/h`, `A`, `W`, `ID` y `mt_teorico`. Antes de almacenarlo se valida la URL y se consulta el scroll de la página mediante `runJavaScript()`.

### Explicación Técnica

El `ViewModel` conecta las señales de la vista con la navegación, el inspector y las acciones de añadir, editar, eliminar y exportar tareas (`viewmodel/fitts_web_tester_vm.py:265-285`). Al guardar, el conjunto se exporta a JSON y se envía a `fitts_db.guardar_conjunto()`. La URL y el selector permiten volver a identificar el objetivo en el sitio web, mientras el scroll y la resolución fijan el contexto visual de la evaluación.

---

## 3. S4-03 — Historial, búsqueda y reportes desde Tester

**Archivos involucrados:** `view/fitts_login_view.py:1701-1917,1929-2190`, `db/fitts_db.py:352-467`, `viewmodel/fitts_web_tester_vm.py:283-284`.  
**Fuente funcional:** monografía, ilustraciones 101–102 y 111–112.

### Descripción Funcional

El Tester abre un historial de evaluaciones: la tabla superior muestra sesiones y la inferior detalla las tareas de la sesión elegida. Un campo de búsqueda filtra por nombre de usuario, correo o conjunto. Al seleccionar una sesión se habilita la exportación de su reporte PDF o CSV. Esto amplía el acceso a los reportes del Sprint 3: ahora pueden recuperarse desde el lado Tester para sesiones históricas.

### Evidencia de Código

#### 1. Filtro instantáneo (`view/fitts_login_view.py:1849-1860`)

```python
def _filtrar_sesiones(self, query: str):
    query = query.strip().lower()
    if not query:
        self.sesiones_filtradas = list(self.sesiones)
    else:
        self.sesiones_filtradas = [
            sesion for sesion in self.sesiones
            if query in str(sesion.get("usuario", "")).lower()
            or query in str(sesion.get("correo", "")).lower()
            or query in str(sesion.get("conjunto_nombre", "")).lower()
        ]
    self._cargar_sesiones()
```

#### 2. Selección y exportación (`view/fitts_login_view.py:1862-1877,1929-1965`)

`_on_sesion_seleccionada()` activa `btn_csv` y `btn_pdf` únicamente tras seleccionar una sesión. `_exportar_csv()` propone un nombre, pide la ruta con `QFileDialog` y escribe en `utf-8-sig` el perfil y las métricas por tarea. `_generar_pdf()` abre otro diálogo de guardado y compone el documento mediante ReportLab.

### Explicación Técnica

El historial consulta sesiones persistidas; no reconstruye resultados a partir de capturas aisladas. El filtro opera sobre la lista de sesiones ya cargada y la selección mantiene un documento de referencia para exportar. Las pruebas históricas, las tareas y los reportes quedan ligados a esa sesión específica.

---

## 4. S4-04 — Supervisión en vivo y validación de tareas

**Archivos involucrados:** `db/fitts_db.py:564-805`, `viewmodel/fitts_web_tester_vm.py:816-934`, `viewmodel/fitts_web_usuario_vm.py:130-148,589-677,1080-1113`.  
**Fuente funcional:** monografía, ilustraciones 100, 108–110 y 115 (la monografía repite el número 115 para dos imágenes).

### Descripción Funcional

Al comenzar una evaluación se crea una sesión en `sesiones_en_vivo`. El usuario mantiene el estado mediante latidos; el Tester consulta las sesiones activas, elige una y recibe los eventos de objetivo alcanzado o detención manual. El usuario ve una espera de validación solo si hay supervisión activa. El Tester decide **continuar** o **repetir** y la decisión se transmite a través de MongoDB.

### Evidencia de Código

#### 1. Sesión y evento compartidos (`db/fitts_db.py:585-599,602-638`)

`crear_sesion_en_vivo()` persiste el participante, el conjunto, el índice de tarea, el estado `en_curso` y las marcas de tiempo. `notificar_objetivo_en_vivo()` incorpora tarea, tiempos, delta y clics al último evento, y actualiza el estado a `esperando_aprobacion`. `listar_sesiones_en_vivo_activas()` descarta de la lista las sesiones con latido anterior al umbral de 15 segundos (`db/fitts_db.py:771-805`).

#### 2. Decisión del Tester (`viewmodel/fitts_web_tester_vm.py:918-929`)

```python
from view.fitts_web_usuario_view import DialogoAvisoTesterObjetivo
dlg = DialogoAvisoTesterObjetivo(parent=self.view, **evento)
dlg.exec()
if getattr(dlg, "accion", "") == "repetir":
    fitts_db.enviar_comando_tester_en_vivo(self._sesion_supervisada_id, "repetir")
    fitts_toast.mostrar_toast(self.view, "ORDEN ENVIADA: REPETIR TAREA")
else:
    fitts_db.enviar_comando_tester_en_vivo(self._sesion_supervisada_id, "continuar")
    fitts_toast.mostrar_toast(self.view, "ORDEN ENVIADA: APROBAR Y CONTINUAR")
```

#### 3. Consumo de la orden (`viewmodel/fitts_web_usuario_vm.py:1080-1113`)

`_verificar_comando_tester()` consume el comando una vez, cierra el diálogo de espera y, ante `continuar`, incorpora el resultado pendiente y carga la tarea siguiente o finaliza la sesión; ante `repetir`, descarta el pendiente y reinicia la tarea. Si no existe un Tester supervisando, `_comenzar_validacion_hit()` informa de ello en lugar de mantener un diálogo esperando indefinidamente (`viewmodel/fitts_web_usuario_vm.py:649-677`).

### Explicación Técnica

`sesiones_en_vivo` funciona como estado y canal de coordinación entre dos aplicaciones de escritorio. El Tester marca la sesión supervisada y sondea su estado; el usuario consulta y consume órdenes. La marca del último evento evita abrir repetidamente el mismo diálogo. Esta documentación confirma el diseño por código, **no** una prueba extremo a extremo entre dos equipos o contra MongoDB Atlas real.

---

## 5. S4-05 — Administración de Super Tester

**Archivos involucrados:** `view/fitts_super_tester_view.py:102-228,256-564,737-787`, `db/fitts_db.py:74-125,162-196`, `viewmodel/fitts_web_tester_vm.py:283-286`.  
**Fuente funcional:** monografía, ilustraciones 103–106 y 113.

### Descripción Funcional

El panel exclusivo del rol `super_tester` presenta indicadores de testers registrados, conjuntos de prueba y sesiones evaluadas. Permite crear testers con rol, consultar cuentas, cambiar roles y eliminar testers mediante diálogos de confirmación. La base de datos impide revocar o eliminar al único Super Tester.

### Evidencia de Código

#### 1. Indicadores del panel (`view/fitts_super_tester_view.py:291-301`)

```python
kpis_layout = QHBoxLayout()
kpis_layout.setSpacing(12)

self.card_testers = self._crear_kpi_card("TESTERS REGISTRADOS", "—", C['azul'])
self.card_conjuntos = self._crear_kpi_card("CONJUNTOS DE PRUEBA", "—", C['naranja'])
self.card_sesiones = self._crear_kpi_card("SESIONES EVALUADAS", "—", C['verde'])

kpis_layout.addWidget(self.card_testers)
kpis_layout.addWidget(self.card_conjuntos)
kpis_layout.addWidget(self.card_sesiones)
```

#### 2. Confirmación y protección de rol (`view/fitts_super_tester_view.py:737-787`, `db/fitts_db.py:171-196`)

`_cambiar_rol_seleccionado()` y `_eliminar_tester_seleccionado()` preguntan antes de escribir. La vista también impide eliminar la propia cuenta activa. La capa de datos consulta cuántas cuentas `super_tester` quedan y rechaza revocar o eliminar la última, aunque otra ruta invocase esas funciones directamente.

### Explicación Técnica

El panel coordina consultas de resumen y acciones administrativas; `DialogoCrearTesterModal._guardar()` valida el alta y delega la persistencia. Separar la confirmación en la interfaz de la protección en `db.fitts_db` evita que la regla de integridad dependa únicamente de la presentación.

---

## 6. S4-06 — Ejecución web y retroalimentación del usuario

**Archivos involucrados:** `view/fitts_web_usuario_view.py:68-102`, `viewmodel/fitts_web_usuario_vm.py:113-160,419-529,589-692`, `model/fitts_web_scripts.py`.  
**Fuente funcional:** monografía, ilustraciones 107–109 y 114–115.

### Descripción Funcional

La vista del usuario reúne el navegador y los controles de recarga, revisión y repetición, junto con mensajes de progreso. Al cargar una tarea se aplica la resolución utilizada por el Tester, se restaura el scroll y se prepara el punto inicial. Durante la medición se restringen las salidas de la URL de la tarea; al acertar o solicitar revisión, se detiene la medición y se muestra el estado de validación que corresponda.

### Evidencia de Código

#### 1. Tamaño y posición reproducidos (`viewmodel/fitts_web_usuario_vm.py:113-125,150-160,419-448`)

```python
def _aplicar_resolucion_tester(self):
    if not self.tareas:
        return
    tarea = self.tareas[self.idx_actual] if (0 <= self.idx_actual < len(self.tareas)) else self.tareas[0]
    w = tarea.get("resolucion_w") or getattr(self, "resolucion_w", None)
    h = tarea.get("resolucion_h") or getattr(self, "resolucion_h", None)
    if w and h:
        try:
            self.view.web_view.setFixedSize(int(w), int(h))
        except Exception as e:
            print(f"[FittsWebUsuario] Error ajustando resolución: {e}")
```

`_restaurar_posicion_tarea()` utiliza `scroll_x/y`; para conjuntos antiguos puede derivarlo del punto inicial en página menos el viewport. Después desplaza `window` y `document.scrollingElement` antes de armar la tarea.

#### 2. Navegación restringida y respuesta al clic (`view/fitts_web_usuario_view.py:87-98`, `viewmodel/fitts_web_usuario_vm.py:589-617`)

`PaginaWebBloqueada.acceptNavigationRequest()` consulta `_navegacion_permitida()` con la URL activa y el indicador `modo_medicion`. `_on_clic_usuario()` registra duración, número de clics y trayectoria; si `hit` es verdadero, detiene el script y comienza la validación/captura; si falla, mantiene la detección para el siguiente intento. `_repetir_tarea()` restablece el estado y el marcador para un nuevo intento.

### Explicación Técnica

La resolución y el scroll vinculan lo que definió el Tester con lo que ve el usuario. La página restringida evita que una navegación altere la tarea en marcha, mientras la validación da una respuesta visible durante la decisión remota. El funcionamiento visual sobre una URL real no se deduce de las pruebas unitarias por sí solas.

---

## 7. Resumen de Pruebas Unitarias y Validación

La evidencia automatizada disponible es selectiva; no equivale a una validación integral del Sprint 4 ni a una conexión real con MongoDB Atlas.

| Área | Pruebas existentes | Resultado observado |
|:---|:---|:---|
| Autenticación, roles y panel | `tests/test_fitts_auth_tester.py` | 7 pruebas selectivas pasaron, incluidas protección del último Super Tester y carga básica del panel con datos simulados |
| Logos | `tests/test_fitts_logo.py` | 6 pruebas selectivas pasaron, con carga local y sustitutos de MongoDB |
| Persistencia e historial | `tests/fitts_sesion_mongo_tests.py` | 4 pruebas selectivas pasaron; validan sesión, búsqueda y PDF temporal |
| Navegación y supervisión web | `tests/test_fitts_web.py` | 8 pruebas relacionadas pasaron selectivamente con dobles de prueba |

La ejecución de la suite completa **no quedó validada**: la investigación intentó `unittest discover` y `tests.test_fitts_web`, que terminaron con código 127; la causa de ese código no se determinó. Permanecen pendientes una prueba de interfaz con páginas reales, la importación interactiva de archivos y una evaluación supervisada entre dos equipos contra una base MongoDB real.
