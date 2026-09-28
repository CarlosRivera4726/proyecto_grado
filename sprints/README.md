# 🚀 Documentación de Sprints — Fitts Lab

Este directorio contiene la documentación técnica y funcional detallada del desarrollo del proyecto de grado **Fitts Lab**, estructurada por Sprints conforme a la metodología Scrum. Cada documento detalla los ítems del Product Backlog abordados, las evidencias de código fuente con números de línea, la arquitectura de clases y la justificación teórica basada en la **Ley de Fitts** y el estándar **ISO 9241-11:2018**.

---

## 📋 Índice General de Sprints

| Sprint | Enfoque Principal | Rango de Ítems | Documento | Estado |
|:---:|:---|:---:|:---:|:---:|
| **Sprint 1** | Autenticación, Capturas, Fórmulas de Fitts y Conjuntos JSON | SB01 a SB09 | [SPRINT_1_DOCUMENTACION.md](file:///c:/Users/Carlos/Documents/GitHub/proyecto_grado/sprints/SPRINT_1_DOCUMENTACION.md) | Completado |
| **Sprint 2** | Persistencia, Conexión a Base de Datos y Medición de Tiempos/Trayectorias | SB10 a SB15 | [SPRINT_2_DOCUMENTACION.md](file:///c:/Users/Carlos/Documents/GitHub/proyecto_grado/sprints/SPRINT_2_DOCUMENTACION.md) | Completado |
| **Sprint 3** | Clics en Pantalla, Persistencia de Sesión Completa, Reportes (PDF/CSV) y Visualización de Métricas | SB16 a SB20 | [SPRINT_3_DOCUMENTACION.md](file:///c:/Users/Carlos/Documents/GitHub/proyecto_grado/sprints/SPRINT_3_DOCUMENTACION.md) | Completado |
| **Sprint 4** | Acceso, pruebas web, historial, supervisión, administración y experiencia del usuario | S4-01 a S4-06 (documentales) | [SPRINT_4_DOCUMENTACION.md](SPRINT_4_DOCUMENTACION.md) | Completado |

---

## 📑 Detalle de Ítems por Sprint

### 🔹 [Sprint 1 — Pila de Producto](file:///c:/Users/Carlos/Documents/GitHub/proyecto_grado/sprints/SPRINT_1_DOCUMENTACION.md)
* **SB01:** Implementar flujo de tester y usuario para inicio de sesión
* **SB02:** Implementar botón para captura de pantalla
* **SB03:** Implementar botón para abrir una imagen del explorador de archivos
* **SB04:** Configurar la fórmula para calcular la métrica de Fitts de cada tarea
* **SB05:** Implementar la obtención de ancho, alto, punto de inicio y distancia del punto de inicio al objetivo
* **SB06:** Configurar el valor de las constantes a y b de la ecuación de la ley de Fitts
* **SB07:** Configurar los datos que se exportarán en el conjunto JSON, métricas de cada tarea y nombre de la prueba
* **SB08:** Exportar el conjunto en formato JSON
* **SB09:** Implementar la carga del JSON mediante el explorador de archivos

### 🔹 [Sprint 2 — Persistencia y Medición](file:///c:/Users/Carlos/Documents/GitHub/proyecto_grado/sprints/SPRINT_2_DOCUMENTACION.md)
* **SB10:** Configurar la carga de la imagen, métricas y cada tarea del JSON (Botón «Exportar a JSON y Guardar»)
* **SB11:** Implementar la conexión a MongoDB (Configuración, cliente y creación de índices)
* **SB12:** Implementar la visualización de los conjuntos disponibles (Consulta en base de datos y diálogo de selección)
* **SB13:** Configurar la carga de los datos del conjunto disponible seleccionado (Lógica tras el clic en el botón «Cargar conjunto»)
* **SB14:** Configurar el guardado de la cantidad de tiempo al realizar una tarea (Medición con temporizador de alta precisión y cálculo de métricas)
* **SB15:** Configurar el guardado de la trayectoria del mouse al realizar una tarea (Muestreo continuo de coordenadas, interpolación y mapa de calor)

### 🔹 [Sprint 3 — Clics, Sesión Completa, Reportes y Visualización](file:///c:/Users/Carlos/Documents/GitHub/proyecto_grado/sprints/SPRINT_3_DOCUMENTACION.md)
* **SB16:** Configurar el guardado de cada clic en pantalla al realizar una tarea *(5h - Carlos Rivera)*
* **SB17:** Implementar el almacenamiento de todos los datos derivados de realizar la prueba completamente *(5h - Carlos Rivera)*
* **SB18:** Configurar el guardado y generación de un documento PDF con todos los resultados previamente guardados de la prueba realizada *(8h - Carlos Rivera)*
* **SB19:** Configurar el guardado y generación de un archivo CSV con todos los resultados previamente guardados de la prueba realizada *(5h - Juan Oviedo)*
* **SB20:** Implementación de visualización de las métricas calculadas para cada una de las tareas *(5h - Juan Oviedo)*

### [Sprint 4 — Acceso, pruebas web y supervisión](SPRINT_4_DOCUMENTACION.md)
* **S4-01:** Acceso, identidad visual y roles Tester/Super Tester
* **S4-02:** Diseño de pruebas web e importación desde JSON o MongoDB
* **S4-03:** Historial, búsqueda y reportes PDF/CSV desde Tester
* **S4-04:** Supervisión en vivo y validación para continuar o repetir
* **S4-05:** Panel Super Tester, indicadores y administración de cuentas
* **S4-06:** Ejecución web y retroalimentación del usuario

Los códigos S4-01 a S4-06 organizan esta documentación; la monografía no agrega códigos SB después de SB20.
