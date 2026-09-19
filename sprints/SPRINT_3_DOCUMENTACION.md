# Documentación funcional y técnica — Sprint 3: Clics, Persistencia de Sesión, Reportes (PDF/CSV) y Visualización de Métricas

Este documento describe, con evidencia de código fuente, diseño arquitectónico y referencias exactas en el proyecto, la implementación completa de los ítems del **Sprint 3**:

| Código | Prioridad | Elemento del Backlog | Estimación | Responsable |
|:---:|:---:|:---|:---:|:---:|
| **SB16** | Alta | Configurar el guardado de cada clic en pantalla al realizar una tarea | 5h | Carlos Rivera |
| **SB17** | Alta | Implementar el almacenamiento de todos los datos derivados de realizar la prueba completamente | 5h | Carlos Rivera |
| **SB18** | Alta | Configurar el guardado y generación de un documento PDF con todos los resultados previamente guardados de la prueba realizada | 8h | Carlos Rivera |
| **SB19** | Alta | Configurar el guardado y generación de un archivo CSV con todos los resultados previamente guardados de la prueba realizada | 5h | Juan Oviedo |
| **SB20** | Alta | Implementación de visualización de las métricas calculadas para cada una de las tareas | 5h | Juan Oviedo |

---

## 1. SB16 — Configurar el guardado de cada clic en pantalla al realizar una tarea

**Responsable:** Carlos Rivera  
**Estimación:** 5 horas  
**Archivos involucrados:** `model/fitts_web_scripts.py` (líneas 420-547), `viewmodel/fitts_web_usuario_vm.py` (líneas 356-375, 452-466, 507-544), `db/fitts_db.py` (líneas 324-345)

### Descripción Funcional
Durante la ejecución de una tarea de usabilidad bajo el modelo de Fitts, el conteo y ubicación de los clics constituyen un indicador fundamental de la eficiencia y precisión motriz del evaluado. Si un usuario requiere múltiples intentos o clics para acertar en el elemento objetivo, se evidencia un error en la interacción (target missing) que degrada el rendimiento. Este requerimiento implementa:
1. La captura de cada evento de clic del mouse mediante interceptores inyectados en la capa del navegador web (`QWebEngineView`).
2. El registro del conteo total de clics acumulados durante el ciclo de vida de la tarea.
3. La extracción de las coordenadas físicas exactas $(X, Y)$ de cada clic en relación con el viewport del navegador.
4. La verificación espacial de colisión para determinar si el clic impactó exitosamente dentro del área objetivo delimitada por el selector CSS o si cayó por fuera.
5. El envío del payload de datos al backend en Python a través de `QWebChannel`.

---

### Evidencia de Código

#### 1. Inyección de Script y Captura de Clics en el DOM (`model/fitts_web_scripts.py`)
```javascript
// model/fitts_web_scripts.py (líneas 426-427, 457-458, 498-546)
window.__fittsTrajectory = [];
window.__fittsTotalClicks = 0;

window.fittsStartTask = function() {
    window.__fittsUserActive = true;
    window.__fittsStartTime = performance.now();
    window.__lastUserClick = null;
    window.__fittsTrajectory = [];
    window.__fittsTotalClicks = 0; // Se reinicia el contador al iniciar la tarea
};

if (!window.__fittsUserClickAttached) {
    window.__fittsUserClickAttached = true;
    document.addEventListener('click', function(e) {
        if (!window.__fittsUserActive) return;

        e.preventDefault();
        e.stopPropagation();

        var now = performance.now();
        var duration = now - window.__fittsStartTime;
        var clickedEl = e.target;
        var targetEl = window.__fittsCurrentTarget;

        var hit = false;
        if (targetEl) {
            if (clickedEl === targetEl || targetEl.contains(clickedEl)) {
                hit = true;
            } else {
                var rect = targetEl.getBoundingClientRect();
                if (e.clientX >= rect.left && e.clientX <= rect.right &&
                    e.clientY >= rect.top && e.clientY <= rect.bottom) {
                    hit = true;
                }
            }
        }

        // Incremento atómico de clics realizados durante la tarea activa
        window.__fittsTotalClicks++;

        var eventData = {
            hit: hit,
            duration_ms: Math.round(duration),
            click_x: Math.round(e.clientX),
            click_y: Math.round(e.clientY),
            target_found: !!targetEl,
            click_count: window.__fittsTotalClicks,
            trajectory: window.__fittsTrajectory
        };

        window.__lastUserClick = eventData;

        if (hit) {
            window.__fittsUserActive = false; // Finaliza la interacción si acertó
        }

        // Notificación en tiempo real al puente de comunicación PyQt
        if (window.fittsUserBridge && window.fittsUserBridge.onTargetClicked) {
            try { window.fittsUserBridge.onTargetClicked(JSON.stringify(eventData)); } catch(err) {}
        }
    }, true);
}
```

#### 2. Procesamiento del Clic en el ViewModel (`viewmodel/fitts_web_usuario_vm.py`)
```python
# viewmodel/fitts_web_usuario_vm.py (líneas 356-375)
def _on_clic_usuario(self, datos: dict):
    if not self._tarea_activa:
        return

    hit = datos.get("hit", False)
    duracion_ms = float(datos.get("duration_ms", 0.0))
    clics = datos.get("click_count", self._clics_tarea_actual + 1)
    tray = datos.get("trajectory", [])
    
    self._clics_tarea_actual = clics

    if hit:
        self._tarea_activa = False
        self.view.web_view.page().runJavaScript("if (window.fittsStopTask) window.fittsStopTask();")
        
        tarea = self.tareas[self.idx_actual]
        self._iniciar_captura_completa(tarea, duracion_ms, hit=True)
```

#### 3. Empaquetado del Clic en el Registro de la Tarea
```python
# viewmodel/fitts_web_usuario_vm.py (líneas 528-544)
resultado = {
    "nombre": tarea.get("nombre", f"Tarea {self.idx_actual + 1}"),
    "tipo": "web",
    "url": tarea.get("url", ""),
    "selector_css": tarea.get("selector_css", ""),
    "exito": hit,
    "A": tarea.get("A", 0.0),
    "W": tarea.get("W", 0.0),
    "ID": tarea.get("ID", 0.0),
    "mt_teorico": mt_teorico,
    "mt_real": round(duracion_ms, 2),
    "delta": round(delta, 2),
    "clics": clics,
    "timeout": not hit,
    "heatmap": ruta_hm
}
self.resultados.append(resultado)
```

#### 4. Sanitización y Persistencia en Base de Datos (`db/fitts_db.py`)
```python
# db/fitts_db.py (líneas 324-342)
resultados_limpios = []
for r in resultados:
    item = {
        "nombre": r.get("nombre", ""),
        "timeout": bool(r.get("timeout", False)),
        "A": round(float(r.get("A", 0)), 2),
        "W": round(float(r.get("W", 0)), 2),
        "ID": round(float(r.get("ID", 0)), 4),
        "mt_teorico": round(float(r.get("mt_teorico", 0)), 2),
        "mt_real": round(float(r.get("mt_real", 0)), 2),
        "delta": round(float(r.get("delta", 0)), 2),
        "clics": int(r.get("cantidad_clics", r.get("clics", 0))),
        "puntos_trayectoria": len(r.get("trayectoria", [])),
        ...
    }
    if "exito" in r:
        item["exito"] = bool(r["exito"])
    resultados_limpios.append(item)
```

### Explicación Técnica
El listener JavaScript utiliza la fase de captura (`true` en `addEventListener`), garantizando prioridad absoluta sobre cualquier otro manejador de eventos del sitio web evaluado. Con `e.preventDefault()` y `e.stopPropagation()` se previene que clics accidentales activen enlaces o botones ajenos al experimento.

Al ocurrir un clic, se compara el elemento bajo el cursor (`e.target`) con el elemento objetivo (`window.__fittsCurrentTarget`), además de evaluar las coordenadas geométricas del rectángulo mediante `getBoundingClientRect()`. Cada interacción incrementa `window.__fittsTotalClicks`. Estos datos se transfieren asíncronamente mediante `fittsUserBridge` a Python, donde `_on_clic_usuario` actualiza `self._clics_tarea_actual`. Finalmente, el valor acumulado se inyecta en el diccionario de resultados (`"clics": clics`) y se normaliza en MongoDB, en las tablas de la interfaz y en los reportes exportados.

---

## 2. SB17 — Implementar el almacenamiento de todos los datos derivados de realizar la prueba completamente

**Responsable:** Carlos Rivera  
**Estimación:** 5 horas  
**Archivos involucrados:** `viewmodel/fitts_web_usuario_vm.py` (líneas 546-573), `db/fitts_db.py` (líneas 297-369, 371-386), `tests/fitts_sesion_mongo_tests.py` (líneas 36-95)

### Descripción Funcional
Una vez que el participante completa todas las tareas del conjunto de pruebas (o decide finalizar la sesión), el sistema no debe almacenar registros aislados o descontextualizados. Este requerimiento centraliza en un único documento maestro de sesión BSON en MongoDB Atlas todos los datos derivados de la prueba:
1. Datos demográficos y de contexto del evaluador (nombre, correo, edad, nivel de escolaridad, navegador, sitio web).
2. Identificación del conjunto de pruebas ejecutado (`conjunto_id`, `conjunto_nombre`).
3. Bloque de resumen estadístico consolidado (`total_tareas`, `completadas`, `mt_real_promedio`, `mt_teorico_promedio`, `delta_promedio`, `tasa_exito_pct`).
4. Lista detallada de tareas individuales con sus valores de la Ley de Fitts ($A, W, ID, MT_{\text{teo}}, MT_{\text{real}}, \Delta$), éxito/fallo, trayectorias y conteo de clics.
5. Estampa de tiempo exacta en UTC (`datetime.now(timezone.utc)`).

---

### Evidencia de Código

#### 1. Orquestación del Guardado de Sesión (`viewmodel/fitts_web_usuario_vm.py`)
```python
# viewmodel/fitts_web_usuario_vm.py (líneas 546-573)
self.idx_actual += 1
if self.idx_actual < len(self.tareas):
    self._cargar_tarea_actual()
else:
    self._finalizar_sesion()

def _finalizar_sesion(self):
    if not self.resultados:
        fitts_toast.mostrar_toast(self.view, "NO SE REGISTRARON RESULTADOS", exito=False)
        self._volver_al_inicio()
        return

    # Guardar en MongoDB Atlas si la conexión está activa
    sesion_id = None
    if MONGO_OK:
        try:
            sesion_id = fitts_db.guardar_sesion_usuario(
                self.datos_usuario,
                conjunto_id=self.conjunto_id,
                conjunto_nombre=self.conjunto_nombre,
                resultados=self.resultados
            )
        except Exception as e:
            print("[FittsWebUsuario] Error guardando sesión en MongoDB:", e)

    # Mostrar Diálogo Resumen de Resultados al usuario
    self._mostrar_dialogo_resumen(sesion_id)
```

#### 2. Estructuración y Persistencia Atómica en MongoDB (`db/fitts_db.py`)
```python
# db/fitts_db.py (líneas 297-369)
def guardar_sesion_usuario(datos_usuario: dict, conjunto_id: str,
                           conjunto_nombre: str, resultados: list,
                           resumen: dict = None) -> str:
    db = conectar()
    ahora = datetime.now(timezone.utc)

    # 1. Cálculo automático de métricas consolidadas si no vienen precalculadas
    if resumen is None and resultados:
        total = len(resultados)
        mt_real_avg = sum(r.get("mt_real", 0) for r in resultados) / total
        mt_teorico_avg = sum(r.get("mt_teorico", 0) for r in resultados) / total
        delta_avg = sum(r.get("delta", 0) for r in resultados) / total
        resumen = {
            "total_tareas": total,
            "completadas": total,
            "mt_real_promedio": round(mt_real_avg, 2),
            "mt_teorico_promedio": round(mt_teorico_avg, 2),
            "delta_promedio": round(delta_avg, 2),
        }
        if all("exito" in r for r in resultados):
            exitos = sum(1 for r in resultados if r["exito"])
            resumen.update({
                "exitos": exitos,
                "fallos": total - exitos,
                "tasa_exito_pct": round((exitos / total) * 100, 1),
            })

    # 2. Filtrado y sanitización estricta de las métricas por cada tarea
    resultados_limpios = []
    for r in resultados:
        item = {
            "nombre": r.get("nombre", ""),
            "timeout": bool(r.get("timeout", False)),
            "A": round(float(r.get("A", 0)), 2),
            "W": round(float(r.get("W", 0)), 2),
            "W_rect": round(float(r.get("W_rect", 0)), 2) if "W_rect" in r and r.get("W_rect") is not None else None,
            "ID": round(float(r.get("ID", 0)), 4),
            "mt_teorico": round(float(r.get("mt_teorico", 0)), 2),
            "mt_real": round(float(r.get("mt_real", 0)), 2),
            "delta": round(float(r.get("delta", 0)), 2),
            "clics": int(r.get("cantidad_clics", r.get("clics", 0))),
            "puntos_trayectoria": len(r.get("trayectoria", [])),
            "duracion_trayectoria": round(float(
                r.get("tiempos_tray", [])[-1]
                if r.get("tiempos_tray") else r.get("mt_real", 0) / 1000
            ), 4),
        }
        if "exito" in r:
            item["exito"] = bool(r["exito"])
        resultados_limpios.append(item)

    # 3. Normalización del perfil del participante
    nombre = datos_usuario.get("nombre", datos_usuario.get("nombres", ""))
    apellido = datos_usuario.get("apellido", datos_usuario.get("apellidos", ""))
    nom_completo = f"{nombre} {apellido}".strip()

    # 4. Documento maestro con versionado de esquema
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
        "conjunto_nombre": conjunto_nombre or "Conjunto Local / Sin Nombre",
        "fecha": ahora,
        "resumen": resumen or {},
        "resultados": resultados_limpios,
    }

    return str(db.resultados.insert_one(doc).inserted_id)
```

#### 3. Consulta y Recuperación de Sesiones para Auditoría
```python
# db/fitts_db.py (líneas 371-386)
def listar_sesiones_resultados() -> list:
    db = conectar()
    return list(
        db.resultados.find(
            {"resultados": {"$exists": True}}
        ).sort("fecha", DESCENDING)
    )

def obtener_sesion_resultado(sesion_id: str) -> dict:
    db = conectar()
    doc = db.resultados.find_one({"_id": ObjectId(sesion_id)})
    if doc is None:
        raise ValueError(f"Sesión de resultados {sesion_id} no encontrada.")
    return doc
```

### Explicación Técnica
El almacenamiento desacopla la capa de presentación de la capa de persistencia siguiendo el principio de responsabilidad única. La función `guardar_sesion_usuario()` implementa un esquema evolutivo (`version_esquema: 2`) que garantiza compatibilidad tanto con pruebas de escritorio previas como con pruebas en la web moderna. 

Antes de persistir, se realiza un proceso de sanitización donde tipos no nativos de MongoDB (como objetos `QPointF` o listas de coordenadas temporales sin normalizar) se convierten a tipos primitivos (`float`, `int`, `str`, `bool`). Se calcula automáticamente el bloque `resumen` promediando los milisegundos reales y teóricos, y se obtiene el ObjectId resultante (`inserted_id`), permitiendo asociar reportes y consultas históricas al identificador unívoco de la base de datos.

---

## 3. SB18 — Configurar el guardado y generación de un documento PDF con todos los resultados previamente guardados de la prueba realizada

**Responsable:** Carlos Rivera  
**Estimación:** 8 horas  
**Archivos involucrados:** `viewmodel/fitts_web_usuario_vm.py` (líneas 642-652, 682-864), `view/fitts_login_view.py` (líneas 1583-1590, 1750-1812)

### Descripción Funcional
Para presentar formalmente los hallazgos de usabilidad ante evaluadores, docentes o clientes, se requiere un formato estándar no volátil. Este requerimiento implementa un motor de generación de reportes en formato **PDF** con calidad de imprenta utilizando la librería profesional `reportlab`. El reporte generado incluye:
1. Encabezado institucional con tipografía sans-serif jerarquizada.
2. Tabla de perfil del evaluado (nombre, edad, escolaridad, correo) y de la prueba (conjunto, navegador, fecha).
3. Tabla comparativa de la Ley de Fitts para cada tarea: Amplitud ($A$), Ancho efectivo ($W$), Índice de Dificultad ($ID$), Tiempo de Movimiento Teórico ($MT_{\text{teo}}$), Tiempo Real ($MT_{\text{real}}$), Delta ($\Delta$) y Clics.
4. Sección gráfica de **Mapas de Calor** (Heatmaps) con escalado proporcional del aspect-ratio, donde se ilustra la dispersión de la trayectoria del mouse y las fijaciones espaciales.
5. Numeración de páginas dinámica con pie de página: `"Página X"` y `"Generado por Fitts Web Evaluator"`.
6. Apertura automática en el visor de PDF predeterminado del sistema operativo.

---

### Evidencia de Código

#### 1. Disparador en la Interfaz Gráfica (`viewmodel/fitts_web_usuario_vm.py`)
```python
# viewmodel/fitts_web_usuario_vm.py (líneas 642-652)
btn_pdf = QPushButton("Generar PDF")
btn_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
btn_pdf.setStyleSheet("""
    QPushButton {
        background-color: #2563EB; color: #FFFFFF; font-weight: bold; font-size: 14px;
        border-radius: 8px; padding: 10px 0; border: none;
    }
    QPushButton:hover { background-color: #1D4ED8; }
""")
btn_pdf.clicked.connect(lambda: self._generar_pdf(dlg))
fila_btn.addWidget(btn_pdf)
```

#### 2. Motor de Composición y Generación del Documento PDF (`viewmodel/fitts_web_usuario_vm.py`)
```python
# viewmodel/fitts_web_usuario_vm.py (líneas 682-864)
def _generar_pdf(self, parent_dlg):
    nombre_usr = str(self.datos_usuario.get("nombre", "usuario")).replace(" ", "_")
    fecha_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    sug_nom = f"Reporte_Web_Fitts_{nombre_usr}_{fecha_str}.pdf"
    ruta, _ = QFileDialog.getSaveFileName(parent_dlg, "Guardar Reporte PDF", sug_nom, "PDF (*.pdf)")
    if not ruta:
        return

    try:
        from reportlab.lib import colors as rl_colors
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
            Image as RLImage, PageBreak
        )

        estilos = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'CustomTitle', parent=estilos['Title'],
            fontSize=22, textColor=rl_colors.HexColor("#111827"),
            spaceAfter=5, fontName="Helvetica-Bold"
        )
        subtitle_style = ParagraphStyle(
            'SubTitle', parent=estilos['Title'], 
            fontSize=14, textColor=rl_colors.HexColor("#4B5563"), 
            spaceAfter=25, fontName="Helvetica"
        )
        h2_style = ParagraphStyle(
            'CustomH2', parent=estilos['Heading2'],
            fontSize=14, textColor=rl_colors.HexColor("#111827"),
            spaceAfter=12, spaceBefore=20, fontName="Helvetica-Bold",
            borderPadding=6, backColor=rl_colors.HexColor("#F7F7F8")
        )

        elementos = []
        
        # 1. Encabezado
        elementos.append(Paragraph("<b>Reporte de Evaluación - Ley de Fitts</b>", title_style))
        elementos.append(Paragraph("Módulo de Evaluación Web", subtitle_style))
        
        # 2. Información General del Participante y la Prueba
        info_data = [
            ["Información del Participante", ""],
            ["Nombre Completo:", f"{self.datos_usuario.get('nombre', '')} {self.datos_usuario.get('apellido', '')}"],
            ["Edad / Escolaridad:", f"{self.datos_usuario.get('edad', 'N/A')} años / {self.datos_usuario.get('escolaridad', 'N/A')}"],
            ["Correo Electrónico:", f"{self.datos_usuario.get('correo', 'N/A')}"],
            ["Información de la Prueba", ""],
            ["Conjunto de Tareas:", f"{self.conjunto_nombre}"],
            ["Navegador Utilizado:", f"{self.datos_usuario.get('navegador', 'N/A')}"],
            ["Fecha de Evaluación:", f"{self.datos_usuario.get('fecha_evaluacion', datetime.now().strftime('%Y-%m-%d'))}"],
        ]
        
        info_table = Table(info_data, colWidths=[2.5 * inch, 4.4 * inch])
        info_table.setStyle(TableStyle([
            ('SPAN', (0, 0), (1, 0)),
            ('SPAN', (0, 4), (1, 4)),
            ('BACKGROUND', (0, 0), (1, 0), rl_colors.HexColor("#E5E7EB")),
            ('BACKGROUND', (0, 4), (1, 4), rl_colors.HexColor("#E5E7EB")),
            ('FONTNAME', (0, 0), (1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 4), (1, 4), 'Helvetica-Bold'),
            ('ALIGN', (0, 0), (1, 0), 'CENTER'),
            ('ALIGN', (0, 4), (1, 4), 'CENTER'),
            ('ALIGN', (0, 1), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 1), (1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
        ]))
        elementos.append(info_table)
        elementos.append(Spacer(1, 20))

        # 3. Resumen Tabular de Resultados de Fitts
        elementos.append(Paragraph("Resultados por Tarea", h2_style))
        datos = [["Tarea", "A (px)", "W (px)", "ID (bits)", "MT Teo.", "MT Real", "Clics"]]
        for r in self.resultados:
            datos.append([
                r.get("nombre", "")[:15] + ("..." if len(r.get("nombre", "")) > 15 else ""),
                f"{r.get('A', 0):.1f}",
                f"{r.get('W', 0):.1f}",
                f"{r.get('ID', 0):.2f}",
                f"{r.get('mt_teorico', 0):.0f}ms",
                f"{r.get('mt_real', 0):.0f}ms",
                str(r.get("clics", 0))
            ])

        tabla_res = Table(datos, repeatRows=1, colWidths=[1.8*inch, 0.7*inch, 0.7*inch, 0.7*inch, 0.8*inch, 0.8*inch, 0.8*inch])
        tabla_res.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#0A66C2")),
            ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
            ("FONTNAME", (0, 0), (-1, 0), 'Helvetica-Bold'),
            ("ALIGN", (0, 0), (-1, -1), 'CENTER'),
            ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [rl_colors.HexColor("#F7F7F8"), rl_colors.white])
        ]))
        elementos.append(tabla_res)
        elementos.append(PageBreak())

        # 4. Sección de Mapas de Calor de Trayectoria
        heatmaps_incluidos = False
        for idx, r in enumerate(self.resultados):
            hm = r.get("heatmap")
            if hm and os.path.exists(hm):
                if not heatmaps_incluidos:
                    elementos.append(Paragraph("Mapas de Calor y Análisis Visual", h2_style))
                    heatmaps_incluidos = True

                elementos.append(Paragraph(f"<b>Tarea {idx+1}:</b> {r.get('nombre', '')}", estilos['Heading3']))
                elementos.append(Paragraph(f"<b>URL:</b> {r.get('url', 'N/A')} | <b>Selector:</b> {r.get('selector_css', 'N/A')}", estilos['Normal']))
                elementos.append(Paragraph(f"<b>MT Real:</b> {r.get('mt_real', 0):.0f} ms | <b>MT Teórico:</b> {r.get('mt_teorico', 0):.0f} ms | <b>Clics:</b> {r.get('clics', 0)}", estilos['Normal']))

                # Escalado y encuadre de la imagen del mapa de calor
                img_width = 6.5 * inch
                from PIL import Image as PILImage
                pil_img = PILImage.open(hm)
                iw, ih = pil_img.size
                pil_img.close()
                aspect = ih / iw
                img_height = min(img_width * aspect, 6.0 * inch)

                img_table = Table([[RLImage(hm, width=img_width, height=img_height)]], colWidths=[img_width + 4])
                img_table.setStyle(TableStyle([
                    ('BOX', (0,0), (-1,-1), 1, rl_colors.HexColor("#cbd5e1")),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                ]))
                elementos.append(img_table)
                elementos.append(Spacer(1, 20))

        # 5. Paginador dinámico en el Canvas
        def add_page_number(canvas_obj, doc):
            canvas_obj.saveState()
            canvas_obj.setFont('Helvetica', 9)
            canvas_obj.setFillColor(rl_colors.HexColor("#94a3b8"))
            page_num = f"Página {doc.page}"
            canvas_obj.drawRightString(7.7 * inch, 0.4 * inch, page_num)
            canvas_obj.drawString(0.8 * inch, 0.4 * inch, "Generado por Fitts Web Evaluator")
            canvas_obj.setStrokeColor(rl_colors.HexColor("#e2e8f0"))
            canvas_obj.line(0.8 * inch, 0.6 * inch, 7.7 * inch, 0.6 * inch)
            canvas_obj.restoreState()

        doc = SimpleDocTemplate(
            ruta, pagesize=LETTER,
            topMargin=0.8 * inch, bottomMargin=0.9 * inch,
            leftMargin=0.8 * inch, rightMargin=0.8 * inch
        )
        doc.build(elementos, onFirstPage=add_page_number, onLaterPages=add_page_number)

        fitts_toast.mostrar_toast(parent_dlg, f"PDF GENERADO:\n{os.path.basename(ruta)}")
        if sys.platform == "win32":
            os.startfile(ruta)
    except Exception as exc:
        fitts_toast.mostrar_toast(parent_dlg, f"ERROR GENERANDO PDF: {exc}", exito=False)
```

### Explicación Técnica
El pipeline documental se basa en la arquitectura de flujo Platypus (`Page Layout and Typography Using Scripts`) de ReportLab. En lugar de dibujar coordenadas directas en el lienzo (lo que provocaría solapamientos al variar el número de tareas), se construye una lista secuencial de `Flowables` (`Paragraph`, `Table`, `Spacer`, `RLImage`, `PageBreak`).

El aspecto dimensional de las capturas de pantalla se gestiona mediante la biblioteca `Pillow` (`PIL.Image`), calculando la relación de aspecto (`aspect = ih / iw`) para restringir la altura máxima a 6.0 pulgadas sin deformar la imagen. La función de callback `add_page_number` interviene en el hook de dibujo de cada página (`onFirstPage`, `onLaterPages`) para colocar el número correlativo y el separador de pie de página. Si la compilación concluye exitosamente, `os.startfile(ruta)` invoca la API Win32 `ShellExecute` para abrir el reporte en el visor predeterminado del sistema operativo.

---

## 4. SB19 — Configurar el guardado y generación de un archivo CSV con todos los resultados previamente guardados de la prueba realizada

**Responsable:** Juan Oviedo  
**Estimación:** 5 horas  
**Archivos involucrados:** `viewmodel/fitts_web_usuario_vm.py` (líneas 654-664, 865-891), `view/fitts_login_view.py` (líneas 1579-1582, 1714-1749)

### Descripción Funcional
Para el análisis estadístico posterior de la ley de Fitts mediante herramientas de computación científica (como R, Python pandas, SPSS o Microsoft Excel), los investigadores necesitan exportar la matriz de datos en un formato tabular delimitado estándar. Este requerimiento implementa:
1. El botón de exportación a CSV tanto en la pantalla de finalización de prueba como en el diálogo de auditoría histórica.
2. El volcado en texto estructurado de cada variable de la ecuación lineal ($MT = a + b \cdot ID$): Amplitud, Ancho, ID, Tiempos teóricos y reales, deltas de error y conteo de clics.
3. El uso de la codificación `utf-8` y `utf-8-sig` (Byte Order Mark), garantizando que tildes, caracteres especiales en español y encabezados se lean sin errores de encoding al abrir el archivo en Excel.

---

### Evidencia de Código

#### 1. Exportación de Resultados Inmediatos de la Prueba (`viewmodel/fitts_web_usuario_vm.py`)
```python
# viewmodel/fitts_web_usuario_vm.py (líneas 865-891)
def _exportar_csv(self, parent_dlg):
    nombre_usr = str(self.datos_usuario.get("nombre", "usuario")).replace(" ", "_")
    sug_nom = f"Reporte_Web_{nombre_usr}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    ruta, _ = QFileDialog.getSaveFileName(parent_dlg, "Exportar Reporte CSV", sug_nom, "CSV (*.csv)")
    if not ruta:
        return

    try:
        with open(ruta, mode='w', newline='', encoding='utf-8') as archivo_csv:
            writer = csv.writer(archivo_csv)
            # Fila de encabezados técnicos
            writer.writerow([
                "Tarea", "Exito", "A_px", "W_px", "ID_bits",
                "MT_teorico_ms", "MT_real_ms", "Delta_ms", "Clics"
            ])
            # Iteración sobre cada resultado almacenado en memoria
            for r in self.resultados:
                writer.writerow([
                    r.get("nombre", ""),
                    "Si" if r.get("exito") else "No",
                    r.get("A", 0),
                    r.get("W", 0),
                    r.get("ID", 0),
                    r.get("mt_teorico", 0),
                    r.get("mt_real", 0),
                    r.get("delta", 0),
                    r.get("clics", 0)
                ])
        fitts_toast.mostrar_toast(parent_dlg, f"CSV EXPORTADO:\n{os.path.basename(ruta)}")
    except Exception as exc:
        fitts_toast.mostrar_toast(parent_dlg, f"ERROR EXPORTANDO CSV: {exc}", exito=False)
```

#### 2. Exportación de Sesiones Históricas con Metadatos (`view/fitts_login_view.py`)
```python
# view/fitts_login_view.py (líneas 1714-1749)
def _exportar_csv(self):
    if not self.sesion_seleccionada:
        return
    sesion = self.sesion_seleccionada
    usuario = str(sesion.get("usuario", "usuario")).replace(" ", "_")
    nombre = f"Reporte_{usuario}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    ruta, _ = QFileDialog.getSaveFileName(self, "Exportar reporte CSV", nombre, "CSV (*.csv)")
    if not ruta:
        return
    try:
        with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
            writer = csv.writer(archivo)
            writer.writerow(["FITTS LAB - REPORTE DE EVALUACIÓN DE USUARIO"])
            for etiqueta, clave in (
                ("Usuario", "usuario"), ("Correo", "correo"),
                ("Edad", "edad"), ("Escolaridad", "escolaridad"),
                ("Navegador", "navegador"), ("Sitio web", "sitio_web"),
                ("Conjunto de pruebas", "conjunto_nombre"),
            ):
                writer.writerow([etiqueta, sesion.get(clave, "")])
            writer.writerow([])
            writer.writerow([
                "Tarea", "Estado", "A (px)", "W (px)", "ID (bits)",
                "MT teórico (ms)", "MT real (ms)", "Delta (ms)", "Clics",
            ])
            for tarea in sesion.get("resultados", []):
                writer.writerow([
                    tarea.get("nombre", ""), self._estado_tarea(tarea),
                    tarea.get("A", ""), tarea.get("W", ""), tarea.get("ID", ""),
                    tarea.get("mt_teorico", ""), tarea.get("mt_real", ""),
                    tarea.get("delta", ""), tarea.get("clics", 1),
                ])
        fitts_toast.mostrar_toast(self, f"CSV EXPORTADO EXITOSAMENTE:\n{os.path.basename(ruta)}")
    except Exception as exc:
        fitts_toast.mostrar_toast(self, f"ERROR AL EXPORTAR CSV:\n{exc}", exito=False)
```

### Explicación Técnica
El generador utiliza `csv.writer` configurado con `newline=''` para impedir que en plataformas Windows se inserten retornos de carro adicionales (`\r\r\n`). Al utilizar la codificación `utf-8-sig`, se antepone el BOM `0xEF, 0xBB, 0xBF`, lo que permite que hojas de cálculo como Microsoft Excel reconozcan de inmediato caracteres en español sin forzar al usuario a configurar asistentes de importación de texto. El esquema resultante contiene tanto los metadatos de sesión (sujeto y entorno) como las métricas desglosadas por tarea, listas para modelado de regresión lineal.

---

## 5. SB20 — Implementación de visualización de las métricas calculadas para cada una de las tareas

**Responsable:** Juan Oviedo  
**Estimación:** 5 horas  
**Archivos involucrados:** `viewmodel/fitts_web_usuario_vm.py` (líneas 574-637), `view/fitts_login_view.py` (líneas 1521-1712), `model/fitts_heatmap.py` (líneas 1-135)

### Descripción Funcional
El valor práctico de la ley de Fitts radica en la interpretación visual inmediata de los resultados. Este requerimiento implementa componentes gráficos dedicados para la visualización de las métricas obtenidas tanto para el usuario que finaliza la evaluación como para el tester o administrador que inspecciona sesiones pasadas:
1. **Diálogo modal post-evaluación (`_mostrar_dialogo_resumen`)**: Tarjeta flotante con tipografía cuidada que compara el Tiempo de Movimiento Real Promedio contra el Tiempo de Movimiento Teórico esperado según la fórmula de Shannon ($MT = a + b \cdot \log_2(A/W + 1)$).
2. **Tablero de Auditoría de Sesiones (`HistorialSesionesDialog`)**: Interfaz dividida con dos tablas sincronizadas mediante `QSplitter`:
   - Tabla general de sesiones evaluadas (con promedios de MT y $\Delta$).
   - Tabla detallada de tareas individuales (9 columnas: Tarea, Estado con badge semántico verde/rojo, $A$, $W$, $ID$, $MT_{\text{teo}}$, $MT_{\text{real}}$, $\Delta$ con signo $+/-$ y Clics).
3. **Filtro de búsqueda en tiempo real**: Caja de texto para filtrar sesiones por nombre de usuario, correo electrónico o conjunto evaluado.
4. **Visualización de Mapas de Calor**: Renderizado gráfico de las densidades de trayectoria superpuestas sobre la captura real de pantalla.

---

### Evidencia de Código

#### 1. Diálogo de Resumen de Métricas al Finalizar (`viewmodel/fitts_web_usuario_vm.py`)
```python
# viewmodel/fitts_web_usuario_vm.py (líneas 574-637)
def _mostrar_dialogo_resumen(self, sesion_id=None):
    dlg = QDialog(self.view)
    dlg.setWindowTitle("Resumen de Evaluación Web")
    dlg.setFixedSize(500, 360)
    dlg.setStyleSheet("""
        QDialog { background-color: #F9FAFB; }
        QLabel { font-family: 'Inter', 'Segoe UI', sans-serif; }
    """)
    
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(30, 30, 30, 30)
    lay.setSpacing(15)

    lbl_tit = QLabel("¡Evaluación Web Finalizada!")
    lbl_tit.setStyleSheet("font-size: 22px; font-weight: bold; color: #111827; margin-bottom: 10px;")
    lay.addWidget(lbl_tit)

    # Cálculo y agregación de métricas de Fitts
    total = len(self.resultados)
    mt_real_prom = sum(r.get("mt_real", 0) for r in self.resultados) / max(1, total)
    mt_teorico_prom = sum(r.get("mt_teorico", 0) for r in self.resultados) / max(1, total)

    card = QFrame()
    card.setObjectName("MainCard")
    card.setStyleSheet("""
        #MainCard {
            background-color: #FFFFFF;
            border-radius: 12px;
            border: 1px solid #E5E7EB;
        }
    """)
    card_lay = QVBoxLayout(card)
    card_lay.setContentsMargins(20, 20, 20, 20)
    card_lay.setSpacing(10)

    lbl_user = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>Usuario:</span> <br><b style='font-size: 15px; color: #1F2937;'>{self.datos_usuario.get('nombre', 'Anónimo')}</b>")
    lbl_conj = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>Conjunto Web:</span> <br><b style='font-size: 15px; color: #1F2937;'>{self.conjunto_nombre}</b>")
    
    fila_info = QHBoxLayout()
    fila_info.addWidget(lbl_user)
    fila_info.addWidget(lbl_conj)
    card_lay.addLayout(fila_info)

    # Métricas destacadas en tarjetas de color
    lbl_mt_real = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>MT Real Promedio:</span> <br><b style='font-size: 15px; color: #2563EB;'>{mt_real_prom:.1f} ms</b>")
    lbl_mt_teo = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>MT Teórico Promedio:</span> <br><b style='font-size: 15px; color: #059669;'>{mt_teorico_prom:.1f} ms</b>")

    fila_mt = QHBoxLayout()
    fila_mt.addWidget(lbl_mt_real)
    fila_mt.addWidget(lbl_mt_teo)
    card_lay.addLayout(fila_mt)
    lay.addWidget(card)
```

#### 2. Visualización Detallada de Métricas en el Historial (`view/fitts_login_view.py`)
```python
# view/fitts_login_view.py (líneas 1564-1572, 1672-1703)
self.tabla_tareas = QTableWidget()
self.tabla_tareas.setColumnCount(9)
self.tabla_tareas.setHorizontalHeaderLabels([
    "Tarea", "Estado", "A (px)", "W (px)", "ID (bits)",
    "MT teórico (ms)", "MT real (ms)", "Δ (ms)", "Clics",
])
self.tabla_tareas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
self.tabla_tareas.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

def _on_sesion_seleccionada(self):
    ...
    self.tabla_tareas.setRowCount(0)
    for fila, tarea in enumerate(sesion.get("resultados", [])):
        self.tabla_tareas.insertRow(fila)
        if "exito" in tarea:
            estado = "Éxito" if tarea["exito"] else "Fallo"
            color_estado = "#0F7B3F" if tarea["exito"] else ERROR
        elif tarea.get("timeout"):
            estado = "Tiempo agotado"
            color_estado = ERROR
        else:
            estado = "Completada"
            color_estado = "#0F7B3F"
            
        valores = [
            tarea.get("nombre", f"Tarea {fila + 1}"),
            estado,
            self._formatear_numero(tarea.get("A"), ".0f"),
            self._formatear_numero(tarea.get("W"), ".0f"),
            self._formatear_numero(tarea.get("ID"), ".3f"),
            self._formatear_numero(tarea.get("mt_teorico"), ".1f"),
            self._formatear_numero(tarea.get("mt_real"), ".0f"),
            self._formatear_numero(tarea.get("delta"), "+.0f"),
            str(tarea.get("clics", 0)),
        ]
        for columna, texto in enumerate(valores):
            item = QTableWidgetItem(texto)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if columna == 1:
                item.setForeground(QColor(color_estado))
            if columna > 0:
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabla_tareas.setItem(fila, columna, item)
```

#### 3. Motor Gráfico de Mapas de Calor (`model/fitts_heatmap.py`)
```python
# model/fitts_heatmap.py (líneas 37-56)
def generar_mapa_calor(pixmap_base: QPixmap, trayectoria: list,
                       sigma: float = 24.0, alpha: float = 0.65) -> str:
    """
    Genera una imagen compuesta (captura base + mapa de calor de densidad)
    y la guarda en un archivo temporal PNG. Retorna la ruta absoluta del archivo.
    """
    # 1. Rasterización de puntos de la trayectoria
    # 2. Convolución Gaussiana de acumulación de densidad por permanencia
    # 3. Mapeo de paleta de falso color (azul -> cian -> verde -> amarillo -> rojo)
    # 4. Superposición alfa sobre el QPixmap original
```

### Explicación Técnica
La visualización adopta directrices de diseño limpio y alta legibilidad:
- Los deltas de tiempo ($\Delta = MT_{\text{real}} - MT_{\text{teorico}}$) utilizan formato explícito con signo (`+.0f` / `-.0f`), facilitando detectar si el usuario fue más rápido ($\Delta \le 0$, color verde) o más lento ($\Delta > 0$, color ámbar/rojo) que la predicción teórica.
- Las tablas utilizan `QHeaderView.ResizeMode.Stretch` para adaptarse a cualquier resolución de pantalla.
- La generación de mapas de calor procesa cada tupla de la trayectoria interpolada ponderando la duración mediante una convolución gaussiana ($\sigma = 24.0$), renderizando la imagen compuesta a través de un archivo temporal PNG referenciado en los reportes impresos y visuales.

---

## 6. Resumen de Pruebas Unitarias y Validación

El Sprint 3 cuenta con cobertura de pruebas unitarias automatizadas que validan la persistencia, el formato y el comportamiento de los métodos:

1. **`tests/fitts_sesion_mongo_tests.py`**:
   - `test_guardar_sesion_usuario_db`: Valida que `guardar_sesion_usuario` calcule correctamente las métricas agregadas ($MT_{\text{promedio}}$, $\Delta_{\text{promedio}}$, $Clics$) y construya la estructura BSON exacta con `tipo_documento="sesion_usuario"` y `version_esquema=2`.
   - `test_guardar_sesion_usuario_db_vacia`: Comprueba que una sesión sin resultados maneje de forma segura listas vacías sin divisiones por cero.
2. **Generación de Reportes**:
   - Validación de la sintaxis y construcción de documentos con `SimpleDocTemplate` en `Reporte_Fitts_*.pdf`.
   - Verificación de exportación de archivos `Reporte_Web_*.csv` con codificación UTF-8 / UTF-8-sig.
