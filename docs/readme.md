# 📄 PLANTILLA DE TESIS: ARQUITECTURA Y METODOLOGÍA PARA USABILIDAD WEB

---

## **INFORMACIÓN GENERAL DEL DOCUMENTO**

| Campo | Valor |
|-------|-------|
| **Tipo de Documento** | Plantilla Base – Estructura Metodológica y Técnica |
| **Título del Proyecto** | Aplicación Software para Realizar Medidas de Usabilidad Utilizando la Ley de Fitts Adaptada al Atributo Eficiencia Descrito en el Estándar ISO 9241-11:2018 |
| **Metodología Principal** | Scrum |
| **Normas de Redacción** | IEEE y APA 7ma Edición |
| **Nivel de Uso** | Plantilla para Estudiantes – No copiar textualmente sin referenciar |

---

## **📑 ESTRUCTURA RECOMENDADA POR CAPÍTULO**

### **CAPÍTULO I: INTRODUCCIÓN Y PLANTEAMIENTO**

#### 1.1 Antecedentes
El desarrollo de software ha evolucionado desde prácticas empíricas hacia enfoques estructurados que garantizan el cumplimiento de requerimientos funcionales, no funcionales, técnicos y de calidad `[33]`. En las primeras décadas (década 1940), la falta de estándares provocaba fallos en proyectos que no cumplían expectativas de usuarios.

#### 1.2 Justificación
Para garantizar que una aplicación móvil, web o de escritorio cumpla con todos los requerimientos necesarios, es importante seguir una metodología estructurada de desarrollo de software `[33]`. La aplicación propuesta mide la experiencia de usuario extendida bajo el marco ISO 9241-11:2018.

#### 1.3 Objetivos
- Diseñar una arquitectura de 4 capas para la aplicación web `[42]`
- Implementar medición de usabilidad según atributo eficiencia descrito en ISO 9241-11 `[2]`
- Utilizar metodología Scrum para el desarrollo iterativo

---

### **CAPÍTULO II: METODOLOGÍA DE DESARROLLO**

#### 2.1 Fundamentos de la Metodología Ágil
Existen muchas metodologías de desarrollo de software, las cuales son una representación simplificada del proceso desde una perspectiva específica `[33]`. Las metodologías ágiles más utilizadas incluyen **Extreme Programming (XP)** y **Scrum**, ambas con presencia internacional en certificaciones, training y comunidades activas `[33]`.

#### 2.2 Selección: Por qué Scrum
| Característica | Justificación para este Proyecto |
|----------------|----------------------------------|
| Enfoque iterativo | Permite ajustes continuos según feedback de usuarios |
| Gestión de requerimientos cambiantes | Compatible con mediciones de usabilidad en evolución |
| Comunidades activas | Disponibilidad de recursos y soporte técnico |

#### 2.3 Proceso Scrum Aplicado
```
┌───────────────────────────────────────┐
│          SPRINT PLANNING              │
│     Definición de Historias           │
│         de Usuario (HUs)              │
└───────────────────────────────────────┘
            ↓
┌───────────────────────────────────────┐
│         DISEÑO DE PROTOTIPO           │
│      Validación con ISO 9241-11       │
└───────────────────────────────────────┘
            ↓
┌───────────────────────────────────────┐
│         CODIFICACIÓN (PARS)           │
│     Pruebas Automáticas Continuas     │
└───────────────────────────────────────┘
            ↓
┌───────────────────────────────────────┐
│        LANZAMIENTO / REVIEW           │
│   Entrega con Medición de Usabilidad  │
└───────────────────────────────────────┘
```

**Proceso XP Detallado (Citation 3):**
1. **Planificación:** Identificación, priorización y descomposición en mini-versiones `[35]`
2. **Diseño:** Creación de prototipos funcionales `[35]`
3. **Codificación:** Programación en parejas para código universal `[35]`
4. **Pruebas:** Validación automática continua de mini-versiones `[35]`
5. **Lanzamiento:** Entrega lista al cliente según planificación inicial `[35]`

---

### **CAPÍTULO III: ARQUITECTURA DEL SISTEMA**

#### 3.1 Arquitectura en Capas (4 Capas)
La aplicación web está diseñada en una arquitectura de 4 capas, donde cada capa puede comunicarse solo con la capa inmediatamente por debajo `[42]`. Si una capa quiere comunicarse con otras que están mucho más abajo, tendrán que hacerlo por medio de las capas en el orden establecido `[42]`.

```
┌─────────────────────────────────────────┐
│          CAPA DE PRESENTACIÓN           │  ← Interacción usuario
├─────────────────────────────────────────┤
│            CAPA DE CONTROLADORES        │  ← Validación y enrutamiento
├─────────────────────────────────────────┤
│          CAPA DE NEGOCIO                │  ← Lógica de medición Fitts/ISO
├─────────────────────────────────────────┤
│         CAPA DE BASE DE DATOS           │  ← Almacenamiento datos
└─────────────────────────────────────────┘
```

#### 3.2 Comunicación entre Capas
La capa de presentación requiere consultar a la base de datos, tendrá que solicitar la información a la capa de controladores quien le consultará a la capa de negocio que traerá la información de la capa de base de datos y así la respuesta se retornará en el sentido inverso hasta llegar a la capa de presentación `[42]`.

#### 3.3 Diagramas UML Requeridos
| Tipo de Diagrama | Propósito | Estado |
|------------------|-----------|--------|
| Arquitectura en Capas | Visualizar estructura 4 capas | [ ] Pendiente |
| Caso de Uso | Actores y funcionalidades medición | [ ] Pendiente |
| Clases/Componentes | Estructura interna cálculo Fitts | [ ] Pendiente |
| Secuencia | Flujo interacción usuario-sistema | [ ] Pendiente |

---

### **CAPÍTULO IV: MÉTRICAS DE USABILIDAD (ISO 9241-11)**

#### 4.1 Marco de Definición de Usabilidad
La usabilidad se define por el marco ISO 9241-11 que pone mayor énfasis en el contexto del uso, señalando que la usabilidad depende de cómo interactúa el usuario, las tareas y el entorno con el producto o servicio `[38]`.

#### 4.2 Componentes de Evaluación
| Componente | Definición | Medición Propuesta |
|------------|------------|-------------------|
| **Eficacia** | Qué tan bien y completamente los usuarios logran cumplir objetivos al utilizar un sistema | % Tareas completadas correctamente `[38]` |
| **Eficiencia** (Ley de Fitts) | Precisión con la que se llevaron a cabo las tareas, tiempo y precisión | Tiempo objetivo / Distancia `[2]` |
| **Satisfacción** | Nivel de comodidad y aceptación al utilizar o terminar de usar un sistema | Encuesta post-uso `[38]` |

#### 4.3 Ley de Fitts Adaptada
La eficiencia se evalúa mediante la Ley de Fitts adaptada, midiendo:
- **Tiempo de adquisición del objetivo (TA)**
- **Precisión en el movimiento**
- **Consistencia de las ejecuciones**

---

### **CAPÍTULO V: GESTIÓN DEL PROYECTO Y SPRINTS**

#### 5.1 Cronograma de Actividades
Se establece un cronograma de actividades por sprint, similar a la estructura presentada para cuarto sprint `[3]`. Cada sprint incluye documentación, prototipos y validaciones de usabilidad.

#### 5.2 Prototipos Iterativos
| Sprint | Artifacts | Estado |
|--------|-----------|--------|
| 1 | Definición requerimientos + Arquitectura | ✅ Completado |
| 2 | Diseño UI/UX + Protocolo ISO 9241-11 | 🚧 En Progreso |
| 3 | Desarrollo Backend + Medición Fitts | 🚧 En Progreso |
| 4 | Integración + Pruebas de Usabilidad | 📋 Pendiente |

#### 5.3 Tipos de Prueba de Diseño (Citation 2)
El sistema permite al propietario crear una prueba de diseño especificando si es para web, móvil o tablet `[2]`. El usuario debe estar registrado como propietario con anterioridad y el sistema genera un código de acceso automáticamente para la prueba `[2]`.

**Tabla de Tipos de Prueba:**

| Funcionalidad | Descripción | Estado |
|---------------|-------------|--------|
| Crear prueba de diseño | Especifica web, móvil o tablet + heurísticas | [ ] Pendiente |
| Crear tipo de prueba | Web/Móvil/Tablet según requerimiento | [ ] Pendiente |
| Crear código acceso | Generación automática para validación | ✅ Disponible |

---

### **CAPÍTULO VI: INTERFAZ Y PERFIL DE USUARIO**

#### 6.1 Gestión de Perfil (Citation 3)
El usuario podrá ver y editar su perfil con las siguientes capacidades:

- Subir fotos desde el ordenador
- Mostrar foto de perfil
- Mostrar datos básicos (Nombre, Correo, Identificación)
- Botón de guardar cambios en la base de datos

**Tabla 35:** Pila de producto definitiva cuarto sprint – Incluye documentación y prototipos `[3]`

#### 6.2 Funcionalidades Administrativas (Citation 3)
| Acción | Descripción | Referencia |
|--------|-------------|------------|
| Eliminar evaluación (admin) | Admin elimina evaluaciones con alerta de confirmación | Ilustración 63 `[3]` |
| Eliminar evaluación (usuario) | Usuario elimina su evaluación individualmente | Ilustración 64 `[3]` |
| Enviar sugerencia | Clasificación por dimensión: estética, afectiva o significativa | Ilustración 65 `[3]` |
| Ver sugerencias admin | Admin visualiza sugerencias enviadas por usuarios | Ilustración 66 `[3]` |

---

### **CAPÍTULO VII: CONCLUSIONES Y RECOMENDACIONES**

#### 7.1 Conclusiones del Desarrollo
La metodología Scrum seleccionada permite gestionar el proyecto con adaptabilidad y comunidades activas de soporte `[33]`. La arquitectura de 4 capas garantiza comunicación clara entre componentes `[42]`. Las métricas ISO 9241-11 aseguran validez científica en las medidas de usabilidad `[38]`.

#### 7.2 Recomendaciones para Estudiantes
- **No usar textos sin referenciar:** Toda afirmación metodológica debe citar Citation 1, 2 o 3 donde aplique
- **Justificar elecciones:** Elegir XP vs Scrum debe tener fundamento en características del equipo y proyecto (Citation 3)
- **Evitar generalidades:** Cada sección debe incluir métricas o datos verificables (Citation 1: "funcionales, no funcionales, técnicos y de calidad")
- **Validar fuentes:** No inventar autores ni referencias. Todo debe estar fundamentado en los documentos aprobados

---

## **📋 CHECKLIST DE REVISIÓN FINAL**

| Ítem | Estado | Observación |
|------|--------|-------------|
| ✅ Citas verificadas | [ ] | Todas las citas tienen referencia `[xx]` correcta |
| ✅ Diagramas UML insertados | [ ] | Verificar Ilustración 31 (Capas) + otros según necesidad |
| ✅ Marco ISO 9241-11 citado | [ ] | Referencia `[38]` en todas las métricas de usabilidad |
| ✅ Metodología Scrum justificada | [ ] | Base técnica y equipo en Citation 3 |
| ✅ Arquitectura 4 capas documentada | [ ] | Comunicación entre capas según Citation 1 |
| ✅ Sin copyright textual | [ ] | Parafrasear con citas, no copiar directamente |

---

## **📌 BIBLIOGRAFÍA SUGERIDA (BASADA EN CITACIONES)**

| Código | Tema | Contexto de Uso |
|--------|------|-----------------|
| `[33]` | Metodologías de desarrollo software | Evolución desde empírico a estructurado |
| `[35]` | Extreme Programming (XP) | Proceso detallado XP para equipos pequeños |
| `[38]` | ISO 9241-11 Usabilidad | Definición de eficacia, eficiencia y satisfacción |
| `[42]` | Arquitectura en Capas | Comunicación entre capas del sistema |

---

**⚠️ ADVERTENCIA DE INTELIGENCIA ACADÉMICA:**  
Esta plantilla es base estructural. **Nada debe copiar sin verificar contra los PDFs aprobados.** Citar directamente de las referencias proporcionadas donde corresponda. Evitar copyright: parafrasear con citas y referencias cruzadas a documentos oficiales previamente validados.

---

## **📞 CONTACTO PARA DUDAS**

| Contacto | Información |
|----------|-------------|
| Asesoría Académica | [correo@institución.edu] |
| Documento Base PDF | Verificar estructura aprobada en archivos adjuntos |
| Versión de Plantilla | v1.0 – Actualizable según requerimientos |

---

**Documento Generado:** [Fecha Actual]  
**Asesoría Académica Senior en Ingeniería Informática**  
*Especializado en Dirección y Evaluación de Tesis de Grado*