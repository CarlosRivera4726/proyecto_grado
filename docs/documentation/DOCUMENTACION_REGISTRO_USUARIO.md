# Documentación funcional — Registro de usuario en Fitts Lab

Este documento describe, con evidencia de código, cómo está implementado el registro de usuarios que ejecutan las pruebas de Fitts Lab.

El flujo comprende:

1. Seleccionar el rol Usuario desde la pantalla de bienvenida
2. Cargar un conjunto de tareas antes del registro
3. Abrir el asistente de registro
4. Capturar y validar los datos personales
5. Capturar y validar escolaridad y correo electrónico
6. Capturar y validar los datos de la prueba
7. Normalizar los datos en el ViewModel
8. Registrar o actualizar el usuario en MongoDB
9. Asociar los datos del usuario con los resultados de la sesión

---

## 1. Entrada al módulo Usuario

**Archivos:** `view/fitts_login_view.py` (líneas 880-886), `viewmodel/fitts_login_vm.py` (líneas 12-32), `viewmodel/fitts_navigation.py` (líneas 52-78)

```python
self.card_usuario = RoleCard("USUARIO")
self.card_usuario.clicked.connect(self.usuario_solicitado.emit)
fila.addWidget(self.card_usuario)
```

```python
class FittsLoginViewModel(QObject):
    solicitar_usuario = pyqtSignal()

    def __init__(self, view, model=None):
        ...
        self.view.usuario_solicitado.connect(self._on_solicitar_usuario)

    def _on_solicitar_usuario(self):
        self.solicitar_usuario.emit()
```

```python
self.login_vm.solicitar_usuario.connect(self.ir_a_usuario)


def ir_a_usuario(self):
    self.setCurrentIndex(1)
    self.setWindowTitle("Fitts Lab — Módulo Usuario")
    ...
    QTimer.singleShot(0, self.usuario_vm.arrancar)
```

La tarjeta `USUARIO` pertenece exclusivamente a la vista y emite `usuario_solicitado` cuando recibe el clic. El `FittsLoginViewModel` retransmite ese evento mediante `solicitar_usuario`, sin abrir ventanas ni acceder a datos.

El `FittsNavigationController` recibe la señal, cambia el `QStackedWidget` al módulo Usuario y programa la ejecución de `FittsUsuarioViewModel.arrancar()`. De esta manera, la navegación, la vista y la lógica del registro permanecen separadas de acuerdo con la arquitectura MVC/MVVM usada por el proyecto.

---

## 2. Carga obligatoria de un conjunto de tareas

**Archivos:** `viewmodel/fitts_usuario_vm.py` (líneas 101-118), `view/fitts_login_view.py` (líneas 497-582)

```python
def arrancar(self):
    self._abrir_carga_datos()


def _abrir_carga_datos(self):
    dlg = fitts_login_view.DialogoCargarDatos(
        self.view,
        cargar_json=self._cargar_json,
        cargar_mongo=self._cargar_mongodb,
        tiene_tareas=lambda: bool(self.tareas),
    )
    if dlg.exec() != QDialog.DialogCode.Accepted:
        self._volver_al_inicio()
        return
```

```python
def _siguiente(self):
    if not self._hay_tareas():
        fitts_toast.mostrar_toast(
            self,
            "PRIMERO DEBES CARGAR UN CONJUNTO DESDE JSON O MONGODB",
            exito=False)
        return
    self.accept()
```

El registro no es la primera ventana del módulo. Antes debe cargarse un conjunto de tareas desde un archivo JSON o desde MongoDB. `DialogoCargarDatos` recibe tres callbacks del ViewModel:

- `cargar_json`: carga un conjunto local.
- `cargar_mongo`: consulta y carga un conjunto almacenado en MongoDB.
- `tiene_tareas`: informa si la carga produjo al menos una tarea.

El botón `Siguiente` solo acepta el diálogo cuando `tiene_tareas()` devuelve `True`. Si se cancela la ventana, el ViewModel emite la navegación de regreso al inicio y no abre el registro.

Esta condición asegura que un usuario nunca sea registrado para una evaluación que todavía no tiene tareas cargadas.

---

## 3. Inicio del asistente de registro

**Archivos:** `viewmodel/fitts_usuario_vm.py` (líneas 115-120), `view/fitts_login_view.py` (líneas 1181-1223)

```python
dlg_registro = fitts_login_view.DialogoRegistroUsuario(self.view)
if dlg_registro.exec() != QDialog.DialogCode.Accepted:
    self._volver_al_inicio()
    return

registro = dlg_registro.datos_usuario or {}
```

```python
class DialogoRegistroUsuario(QDialog):
    def __init__(self, parent=None):
        ...
        self.datos_usuario = None
        self._build()

    def _abrir_formulario(self):
        dlg = DialogoFormularioRegistro(self.parent())
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos_usuario = dlg.datos
            self.accept()
```

Después de cargar las tareas se abre `DialogoRegistroUsuario`. Esta pantalla funciona como portada del asistente y contiene el botón `Registrar usuario`.

Al pulsarlo se abre `DialogoFormularioRegistro`. Los datos solo se copian a `datos_usuario` y el diálogo principal solo se acepta cuando todos los pasos internos terminan correctamente. Cerrar, volver atrás o cancelar cualquier paso impide que el ViewModel continúe la sesión.

---

## 4. Registro de datos personales

**Archivo:** `view/fitts_login_view.py` (líneas 1085-1172)

```python
self.inp_nombres = QLineEdit()
self.inp_apellidos = QLineEdit()
self.inp_edad = QSpinBox()
self.inp_edad.setRange(0, 120)
self.inp_edad.setValue(20)

form.addRow("NOMBRES", self.inp_nombres)
form.addRow("APELLIDOS", self.inp_apellidos)
form.addRow("EDAD", self.inp_edad)
```

```python
def _validar(self):
    ventana_modulo = self.parent() or self
    if not self.inp_nombres.text().strip():
        fitts_toast.mostrar_toast(
            ventana_modulo, "COMPLETA EL CAMPO NOMBRES", exito=False)
        return
    if not self.inp_apellidos.text().strip():
        fitts_toast.mostrar_toast(
            ventana_modulo, "COMPLETA EL CAMPO APELLIDOS", exito=False)
        return

    self.datos = {
        "nombres": self.inp_nombres.text().strip(),
        "apellidos": self.inp_apellidos.text().strip(),
        "edad": self.inp_edad.value(),
    }
```

El primer formulario recopila:

| Campo | Widget | Validación actual |
|---|---|---|
| Nombres | `QLineEdit` | Obligatorio; se eliminan espacios externos con `strip()` |
| Apellidos | `QLineEdit` | Obligatorio; se eliminan espacios externos con `strip()` |
| Edad | `QSpinBox` | Rango permitido entre 0 y 120; valor inicial 20 |

Si nombres o apellidos están vacíos, se muestra un toast y el formulario permanece abierto. Cuando los campos son válidos se crea un diccionario parcial con las claves `nombres`, `apellidos` y `edad`, y se abre el siguiente paso.

---

## 5. Escolaridad y correo electrónico

**Archivo:** `view/fitts_login_view.py` (líneas 991-1079)

```python
self.cmb_escolaridad = QComboBox()
self.cmb_escolaridad.addItems([
    "Primaria", "Secundaria", "Pregrado", "Posgrado", "Otro"
])

self.inp_correo = QLineEdit()
self.inp_correo.setPlaceholderText("correo@ejemplo.com")
```

```python
correo = self.inp_correo.text().strip()
if " " in correo:
    fitts_toast.mostrar_toast(
        ventana_modulo,
        "EL CORREO ELECTRÓNICO NO DEBE CONTENER ESPACIOS",
        exito=False)
    return

patron_correo = r'^[\w\.-]+@(gmail\.com|unimayor\.edu\.co)$'
if not re.match(patron_correo, correo):
    fitts_toast.mostrar_toast(
        ventana_modulo,
        "FORMATO DE CORREO ELECTRÓNICO INVÁLIDO, DEBE TERMINAR EN "
        "@gmail.com O @unimayor.edu.co",
        exito=False)
    return
```

El segundo formulario recopila el nivel de escolaridad y el correo electrónico.

La escolaridad se selecciona de un catálogo cerrado: `Primaria`, `Secundaria`, `Pregrado`, `Posgrado` u `Otro`.

El correo debe cumplir todas estas reglas:

1. No puede estar vacío.
2. No puede contener espacios.
3. La parte local solo admite caracteres compatibles con `\w`, punto, guion y guion bajo.
4. El dominio debe ser exactamente `gmail.com` o `unimayor.edu.co`.

Cuando la información es válida se guarda en `self.datos` y se abre el formulario de datos de la prueba. Los datos de este paso se agregan posteriormente al diccionario generado en el formulario personal mediante `self.datos.update(dlg.datos)`.

---

## 6. Datos de la prueba

**Archivo:** `view/fitts_login_view.py` (líneas 895-985)

```python
self.inp_sitio = QLineEdit()
self.inp_sitio.setPlaceholderText("https://ejemplo.com")

self.cmb_navegador = QComboBox()
self.cmb_navegador.addItems([
    "Chrome", "Firefox", "Edge", "Safari", "Opera", "Brave"
])

self.date_eval = QDateEdit()
self.date_eval.setCalendarPopup(True)
self.date_eval.setDate(QDate.currentDate())
```

```python
sitio = self.inp_sitio.text().strip()
if not sitio:
    ...
if " " in sitio:
    ...
patron = r'^https://.+\.com$'
if not re.match(patron, sitio):
    ...

self.datos = {
    "sitio_web": sitio,
    "navegador": self.cmb_navegador.currentText(),
    "fecha_evaluacion": self.date_eval.date().toString("yyyy-MM-dd"),
}
self.accept()
```

El tercer formulario recopila:

| Campo | Widget | Validación actual |
|---|---|---|
| Sitio web a medir | `QLineEdit` | Obligatorio, sin espacios, debe iniciar con `https://` y terminar en `.com` |
| Navegador | `QComboBox` | Chrome, Firefox, Edge, Safari, Opera o Brave |
| Fecha de evaluación | `QDateEdit` | Inicialmente contiene la fecha actual y se serializa como `yyyy-MM-dd` |

La expresión regular actual del sitio es `^https://.+\.com$`. Por tanto, el formulario no acepta direcciones HTTP, dominios con otra terminación ni valores que contengan espacios.

Al aceptar este paso, sus datos regresan al formulario de escolaridad; luego se combinan con los datos personales. El resultado final del asistente tiene esta forma:

```python
{
    "nombres": "Ana",
    "apellidos": "Gómez",
    "edad": 24,
    "escolaridad": "Pregrado",
    "correo": "ana@gmail.com",
    "sitio_web": "https://ejemplo.com",
    "navegador": "Chrome",
    "fecha_evaluacion": "2026-09-02"
}
```

---

## 7. Normalización en el ViewModel

**Archivo:** `viewmodel/fitts_usuario_vm.py` (líneas 120-135)

```python
registro = dlg_registro.datos_usuario or {}
self.datos_usuario = {
    "nombre": registro.get("nombres", registro.get("nombre", "")),
    "apellido": registro.get("apellidos", registro.get("apellido", "")),
    "edad": registro.get("edad"),
    "escolaridad": registro.get("escolaridad", ""),
    "correo": registro.get("correo", ""),
    "sitio_web": registro.get("sitio_web", ""),
    "navegador": registro.get("navegador", ""),
    "fecha_evaluacion": registro.get("fecha_evaluacion", ""),
}
self.usuario_actual = (
    f"{self.datos_usuario['nombre']} "
    f"{self.datos_usuario['apellido']}".strip()
)
```

Los diálogos producen las claves plurales `nombres` y `apellidos`, pero la capa de persistencia trabaja con `nombre` y `apellido`. El ViewModel realiza esta normalización antes de invocar MongoDB.

El mismo bloque construye `usuario_actual`, que es el nombre completo mostrado durante la sesión y enviado como referencia al guardar resultados individuales.

La separación de responsabilidades queda así:

- La vista captura y valida los valores introducidos.
- El ViewModel transforma el contrato de la vista al contrato del modelo de persistencia.
- La capa `db` crea o actualiza el documento en MongoDB.

---

## 8. Registro o actualización en MongoDB

**Archivos:** `viewmodel/fitts_usuario_vm.py` (líneas 136-146), `db/fitts_db.py` (líneas 27-58)

```python
if MONGO_OK:
    try:
        fitts_db.login_usuario(self.datos_usuario)
        self.mongo_activo = True
    except Exception as ex:
        fitts_toast.mostrar_toast(
            self.view,
            f"NO SE PUDO CONECTAR A MONGODB:\n{ex} — MODO LOCAL ACTIVADO",
            exito=False,
        )
```

```python
def login_usuario(datos: dict) -> dict:
    db = conectar()
    ahora = datetime.now(timezone.utc)
    nombre = datos.get("nombre", "")

    update_data = {k: v for k, v in datos.items() if k != "nombre"}
    update_data["ultimo_acceso"] = ahora

    return db.usuarios.find_one_and_update(
        {"nombre": nombre},
        {
            "$set": update_data,
            "$setOnInsert": {"creado_en": ahora},
        },
        upsert=True,
        return_document=True,
    )
```

La colección `usuarios` tiene un índice único sobre `nombre`. `login_usuario` usa `find_one_and_update` con `upsert=True`:

- Si ya existe un documento con el mismo `nombre`, actualiza apellido, correo y demás datos, además de `ultimo_acceso`.
- Si no existe, crea uno y añade `creado_en`.
- Tanto `creado_en` como `ultimo_acceso` se guardan con fecha UTC.

Si MongoDB no está disponible, el ViewModel informa el error y continúa en modo local. El usuario puede ejecutar las tareas, pero `mongo_activo` permanece en `False` y la sesión no se persistirá hasta que exista una conexión válida.

> **Consideración técnica actual:** la identidad única se basa únicamente en `nombre`, no en correo ni en la combinación de nombre y apellido. Dos personas con el mismo nombre pueden actualizar el mismo documento. Este documento describe el comportamiento existente; cambiar el identificador requiere una decisión funcional y una migración del índice de MongoDB.

---

## 9. Asociación del usuario con la sesión de resultados

**Archivos:** `viewmodel/fitts_usuario_vm.py` (método `_cerrar_y_guardar_sesion`), `db/fitts_db.py` (líneas 130-201)

```python
fitts_db.guardar_sesion_usuario(
    self.datos_usuario,
    self.conjunto_actual_id,
    conjunto_nom,
    self.resultados
)
```

```python
doc = {
    "tipo_documento": "sesion_usuario",
    "version_esquema": 2,
    "usuario": nom_completo or nombre or "Anónimo",
    "nombre_pila": nombre,
    "apellido": apellido,
    "correo": datos_usuario.get("correo", ""),
    "edad": datos_usuario.get("edad"),
    "escolaridad": datos_usuario.get("escolaridad", ""),
    "sitio_web": datos_usuario.get("sitio_web", ""),
    "navegador": datos_usuario.get("navegador", ""),
    "fecha_evaluacion": datos_usuario.get("fecha_evaluacion", ""),
    "conjunto_id": str(conjunto_id) if conjunto_id else None,
    "conjunto_nombre": conjunto_nombre,
    "fecha": ahora,
    "resumen": resumen or {},
    "resultados": resultados_limpios,
}
```

El registro inicial se guarda en la colección `usuarios`, pero los datos también se copian al documento de sesión en la colección `resultados`. Esta duplicación es intencional desde el punto de vista histórico: conserva cómo estaban registrados los datos de la persona en el momento exacto de la evaluación, incluso si el documento principal del usuario se actualiza después.

La sesión queda identificada con `tipo_documento = "sesion_usuario"` y `version_esquema = 2`. Además de los datos personales, almacena el conjunto evaluado, la fecha, el resumen y el detalle de cada tarea.

El módulo Tester consulta posteriormente estos documentos mediante `listar_sesiones_resultados()` y los presenta en `DialogoHistorialPruebasTester`, permitiendo buscar por usuario, correo o conjunto y exportar nuevamente la sesión.

---

## Resumen del flujo

```text
Pantalla de bienvenida
        │
        └── Seleccionar USUARIO
                    │
                    ▼
          Cargar tareas JSON/Mongo
                    │
          ¿Hay tareas cargadas?
             │              │
            No             Sí
             │              │
       Mostrar error        ▼
                    Registrar usuario
                             │
                             ▼
                 Nombres, apellidos y edad
                             │
                             ▼
                   Escolaridad y correo
                             │
                             ▼
                  Sitio, navegador y fecha
                             │
                             ▼
                  Normalización en ViewModel
                             │
                    ┌────────┴────────┐
                    │                 │
              Mongo disponible   Mongo no disponible
                    │                 │
             Upsert usuario       Modo local
                    │                 │
                    └────────┬────────┘
                             ▼
                    Ejecutar evaluación
                             │
                             ▼
                 Guardar sesión y resultados
```

---

## Criterios funcionales verificables

1. El botón `Siguiente` de carga no permite avanzar sin tareas.
2. Cancelar la carga o el registro regresa a la pantalla de inicio.
3. Nombres y apellidos son obligatorios.
4. La edad solo admite valores entre 0 y 120.
5. El correo es obligatorio y solo admite `@gmail.com` o `@unimayor.edu.co`.
6. El sitio web es obligatorio, no admite espacios, debe comenzar con `https://` y terminar en `.com`.
7. El navegador se selecciona de un catálogo cerrado.
8. La fecha se guarda con formato `yyyy-MM-dd`.
9. Los campos plurales de los formularios se normalizan a `nombre` y `apellido`.
10. Con MongoDB disponible, el usuario se crea o actualiza mediante `upsert`.
11. Sin MongoDB, se informa el error y la aplicación continúa en modo local.
12. Al finalizar, los datos del usuario se incluyen en el documento histórico de la sesión.
