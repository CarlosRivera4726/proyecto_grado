# Aplicación Software para Medidas de Usabilidad con la Ley de Fitts

**Trabajo de Grado — Ingeniería Informática**  
Institución Universitaria Colegio Mayor del Cauca · Facultad de Ingeniería · Popayán, Cauca · 2025

---

## Descripción

Aplicación de escritorio desarrollada en Python/PyQt6 que permite medir la **eficiencia de interacción** de usuarios siguiendo la **Ley de Fitts** (formulación de Shannon, MacKenzie 1992), adaptada al atributo *eficiencia* definido en el estándar **ISO 9241-11:2018**.

La herramienta está diseñada para ser utilizada en laboratorios de usabilidad (UXLab). Permite a evaluadores (*testers*) diseñar conjuntos de tareas de apuntamiento con mouse, y a usuarios ejecutarlas mientras la aplicación registra tiempos de movimiento reales para compararlos con los tiempos teóricos predichos por el modelo.

### Modelo matemático

```
MT = a + b × ID
ID = log₂(A/W + 1)      ← Formulación de Shannon
```

| Símbolo | Significado |
|---------|-------------|
| MT | Tiempo de movimiento predicho (ms) |
| a | Constante de intercepto (0 ms) |
| b | Pendiente del dispositivo (237 ms/bit) |
| ID | Índice de Dificultad (bits) |
| A | Distancia al objetivo (píxeles) |
| W | Menor entre el ancho y el alto del objetivo (modelo SMALLER OF) |

---

## Características principales

- **Módulo Tester** (`fitts_tester.py`): creación y gestión de conjuntos de tareas con imagen de referencia, parámetros geométricos y métricas teóricas precalculadas. Permite cargar, editar y eliminar conjuntos propios desde MongoDB.
- **Módulo Usuario** (`fitts_usuario.py`): ejecución de las tareas con contador de 5 segundos, posicionamiento automático del cursor en el punto de inicio y registro de tiempo real, trayectoria y desviaciones.
- **Login** (`fitts_login.py`): autenticación de usuarios/testers contra MongoDB Atlas.
- **Almacenamiento en la nube**: todos los datos (tareas, imágenes en base64, resultados) se guardan en MongoDB Atlas, sin archivos locales en el flujo normal.
- **Permisos por propietario**: solo el tester que creó un conjunto puede eliminarlo.
- **Exportación JSON** con imágenes: disponible desde el módulo Tester para respaldo local.
- **17 tests unitarios** del modelo matemático (`tests/fitts_tests.py`).

---

## Estructura del proyecto

```
proyecto_grado/
├── main.py                # Pantalla de inicio (TESTER / USUARIO)
├── fitts_login.py         # Pantalla de autenticación y diálogos
├── fitts_tester.py        # Módulo creador de conjuntos de tareas
├── fitts_usuario.py       # Módulo ejecutor de pruebas
│
├── config/
│   ├── __init__.py
│   └── fitts_config.py     # Carga de variables de entorno (.env)
│
├── db/
│   ├── __init__.py
│   └── fitts_db.py         # Operaciones MongoDB (conjuntos, resultados, usuarios)
│
├── model/
│   ├── __init__.py
│   └── fitts_model.py      # Modelo matemático de la Ley de Fitts
│
├── tests/
│   ├── __init__.py
│   └── fitts_tests.py      # Tests unitarios
│
├── tareas_fitts.json       # Ejemplo de conjunto exportado
├── .env                    # Credenciales (NO incluido en control de versiones)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Requisitos

- Python 3.12 o superior
- Cuenta en [MongoDB Atlas](https://www.mongodb.com/atlas) con un cluster configurado

### Instalación de dependencias

```bash
pip install -r requirements.txt
```

| Paquete | Versión mínima | Uso |
|---------|---------------|-----|
| `PyQt6` | 6.6.0 | Interfaz gráfica de escritorio |
| `pymongo[srv]` | 4.6.0 | Conexión a MongoDB Atlas |

---

## Variables de entorno

Crea un archivo `.env` en la raíz del proyecto con las siguientes variables (todas requeridas excepto `FITTS_DB_NAME`):

```env
MONGO_USER=tu_usuario_mongodb
MONGO_PASSWORD=tu_contraseña_mongodb
MONGO_CLUSTER=cluster0.xxxxx.mongodb.net
FITTS_DB_NAME=fitts_lab
```

> **Importante:** el archivo `.env` está incluido en `.gitignore` y **nunca debe subirse al repositorio**.

| Variable | Requerida | Descripción |
|----------|-----------|-------------|
| `MONGO_USER` | Sí | Usuario de MongoDB Atlas con rol de lectura/escritura |
| `MONGO_PASSWORD` | Sí | Contraseña del usuario MongoDB |
| `MONGO_CLUSTER` | Sí | Host del cluster (ej: `cluster0.layqcfz.mongodb.net`) |
| `FITTS_DB_NAME` | No | Nombre de la base de datos (por defecto: `fitts_lab`) |

---

## Ejecución

```bash
# Iniciar la aplicación (desde la raíz del proyecto)
python main.py

# Ejecutar tests unitarios
python -m pytest tests/
# o bien
python tests/fitts_tests.py
```

### Ejecución con Docker

```bash
# Construir la imagen
docker build -t fitts-lab .

# Ejecutar la aplicación con interfaz gráfica vía navegador web:
# Abrir en el navegador: http://localhost:6080/vnc.html
docker run --rm -p 6080:6080 --env-file .env fitts-lab

# Ejecutar pruebas unitarias dentro del contenedor (modo headless):
docker run --rm fitts-lab python -m unittest discover tests
```

---

## Autores

| Nombre | Código |
|--------|--------|
| Carlos Felipe Rivera Güeche | 2078990 |
| Juan José Oviedo Díaz | 483870 |

**Asesor:** Profesor Felipe Ordóñez López

---

## Institución

**Institución Universitaria Colegio Mayor del Cauca**  
Facultad de Ingeniería — Ingeniería Informática  
Popayán, Cauca, Colombia · 2025

---

## Referencia principal

MacKenzie, I. S. (1992). *Fitts' law as a research and design tool in human-computer interaction*. Human-Computer Interaction, 7(1), 91–139. https://doi.org/10.1207/s15327051hci0701_3
