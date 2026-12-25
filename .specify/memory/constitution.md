<!--
Sync Impact Report
- Version: 1.0.0 (ratificación inicial, 2026-12-14)
- Origen: constitución 2.5.0 del ERP Notarial (repo `confrontador-notarial`).
  Se reciclan los principios comunes a todos los módulos del ERP (II a VIII,
  restricciones técnicas, flujo y gobernanza) y se reemplaza el principio I:
  el usuario decidió el 2026-12-14 que el agente notarial es otra parte del
  proyecto y puede usar IA generativa, con las condiciones de este documento.
- Plantillas: sin cambios (plan-template lee la constitución en "Constitution Check").
- Version: 1.0.0 → 2.0.0 (MAJOR: se redefine el principio IV)
- Principios modificados: IV. Privacidad (excepción: registro de invocaciones
  del modelo en la cuenta de AWS, 30 días)
- Motivo: el usuario decidió el 2026-12-16 poder revisar qué se consulta al
  modelo. Pendiente la aprobación de la notaría (Ley 29733)
- Fecha: 2026-12-16
- Version: 2.0.0 → 3.0.0 (MAJOR: se redefine el principio I)
- Principios modificados: I (varias regiones de un mismo país, modelos sin
  conservación obligatoria y temperatura 0 solo si el modelo la admite);
  IV (el registro queda en la región desde la que se llama al modelo)
- Motivo: GLM-5 se retira de Bedrock el 2027-04-25. Amazon Ergo 1.0 (elegido por
  el usuario el 2026-12-24 para las preguntas rápidas) y Claude Sonnet 5.6
  (propuesto para el análisis profundo) se ofrecen repartidos entre varias
  regiones de Estados Unidos. PROPUESTA: no rige hasta que la notaría la
  apruebe (Ley 29733)
- Plantillas: sin cambios. También se corrige el pie, que seguía en 1.0.0.
- Fecha: 2026-12-24
- TODO pendientes: ninguno.
-->

# Constitución del Agente Notarial (módulo del ERP Notarial)

El ERP Notarial de Mago Systems para la Notaría Espinosa (Perú, ~100 personas)
se compone de módulos en repositorios separados que comparten estos principios:

| Módulo | Repositorio | Qué hace |
|---|---|---|
| Confrontador | `confrontador-notarial` | Confronta el borrador de escritura contra la minuta y los documentos del cliente. Sin IA generativa. |
| Agente notarial | `agente_notarial` (este) | Asistente con base de conocimiento por criterios (Organización, Área, Personal), estudio de título y revisión de minutas con las reglas de la notaría. |

Un cambio en un principio común (II a VIII) se propone en los dos repositorios.

## Principios fundamentales

### I. IA generativa con control (propio de este módulo)

- Este módulo PUEDE usar modelos de lenguaje generativos y servicios de IA
  externos (decisión del usuario, 2026-12-14). El modelo redacta y razona; **la
  autoridad sobre los datos la tiene el código**:
  - Los datos con una única respuesta correcta (DNI, partida, montos, fechas)
    se comprueban por código contra la fuente, como en el confrontador.
  - Toda cita que muestre el agente DEBE existir en la base o en el documento:
    el servidor elimina las citas a fuentes que no envió y descarta los
    hallazgos cuyo texto no aparece literal en el documento.
  - El control de acceso se aplica en el servidor antes de llamar al modelo;
    nunca depende de lo que el modelo responda.
  - La recuperación de fragmentos es determinista; el modelo se llama con
    temperatura 0, salvo que no la admita (algunos de los que razonan).
- Al modelo solo se envía lo necesario para la tarea (la pregunta y los
  fragmentos encontrados, o el documento que el usuario pidió revisar).
- Solo proveedores que no entrenan con los datos del cliente y los procesan en
  una cuenta controlada y en regiones conocidas de un mismo país (hoy: Amazon
  Bedrock, Estados Unidos). Nunca un perfil global, que reparte entre países. El
  proveedor y el modelo se configuran por entorno y quedan registrados en cada
  consulta.
- Solo modelos que no obligan a que el proveedor conserve lo enviado o lo
  respondido, ni a que lo revisen personas.
- Interruptor: `AGENTE_ACTIVO`, apagado por defecto. Apagado, el módulo no se
  muestra ni responde.
- La respuesta es apoyo al abogado o notario: nunca firma, presenta ni decide.

### II. Núcleo de dominio puro

- La lógica de negocio (búsqueda, validación de citas, reglas, limpieza de
  normas) vive en módulos de funciones puras que NO importan Django, la base de
  datos, el OCR, la red ni el sistema de archivos.
- La extracción de texto (OCR, docx, pdf…) y la llamada al modelo son
  adaptadores: entregan o reciben texto y nada más.
- Las vistas son delgadas: validan la entrada, llaman a `services.py` y
  renderizan. Las tareas del worker orquestan (extraer → núcleo → guardar →
  borrar) y no deciden nada del negocio.

### III. Pruebas primero en el núcleo (NO NEGOCIABLE)

- Toda regla nueva y todo bug del núcleo empieza con un test que falla.
- Los tests usan SOLO datos ficticios. Nunca DNI, nombres ni fragmentos de
  escrituras reales.
- Los tests no llaman al modelo ni a la red: usan dobles. La calidad del
  agente se mide aparte, con casos ficticios y un set de preguntas validadas
  por la abogada, y un cambio de modelo o de prompt no se integra si empeora
  esa medición.
- Las pruebas de integración cubren: subida de archivos, permisos por rol y
  por criterio, procesamiento en el worker y borrado de archivos temporales.

### IV. Privacidad de datos personales

- Los expedientes contienen datos personales (Ley 29733). Nunca se versionan.
- Los archivos subidos son TEMPORALES: existen solo mientras se procesan, se
  borran en un bloque `finally` y una tarea diaria elimina huérfanos con más de
  24 h. Del banco de conocimiento se guarda el texto extraído, nunca el archivo
  original.
- Lo que este módulo SÍ conserva, con supresión a pedido (borrar el documento
  o la conversación lo borra todo):
  - el texto de los documentos subidos al banco, por criterio;
  - las conversaciones de cada usuario, hasta que él las borre;
  - las copias fijas de los enlaces compartidos, hasta que se revoquen o se
    borre la conversación.
- Antes de subir a Organización o a un área, y antes de compartir, el sistema
  advierte quién podrá ver el contenido.
- Los adjuntos del estudio de título no se guardan en el banco salvo que el
  usuario los suba expresamente.
- Los logs, mensajes de error y registros de auditoría no incluyen DNI,
  nombres ni contenido de documentos o consultas.
- Única excepción: el registro de invocaciones del proveedor del modelo
  (Amazon Bedrock), que guarda lo enviado y lo respondido para revisar las
  consultas. Condiciones: en la misma cuenta y en la región desde la que se
  llama al modelo, cifrado, sin acceso público, borrado automático a los 30 días
  y acceso solo para quien administra la cuenta. El ERP no lo lee ni lo muestra.

### V. Simplicidad

- Monolito modular: un proyecto Django, una app por módulo.
- Prohibido sin enmienda: microservicios, SPA (React/Next.js/Vue), API REST
  pública, HTMX, Redis, capas de caché, CQRS/MediatR, repositorios genéricos
  sobre el ORM, frameworks de agentes.
- Una abstracción (interfaz, clase base) solo existe con al menos dos
  implementaciones reales.
- Toda complejidad adicional se justifica en "Complexity Tracking" del plan.

### VI. Seguridad y control de acceso

- Autenticación de Django. Toda vista exige login y permiso explícito por rol,
  con **una sola excepción**: la vista de un enlace compartido, que muestra
  solo su copia fija, no da acceso a documentos citados sin permiso, no es
  indexable y se puede revocar.
- Dos roles globales, como en el ERP: **Administrador** (administra cuentas,
  áreas y el banco de Organización) y **Usuario**. El responsable de un área es
  una marca por área, no un tercer rol. Cuentas, roles y áreas se administran
  desde el Django admin.
- Permisos por criterio: Organización (todos), Área (sus miembros) y Personal
  (su dueño), aplicados en el servidor en cada lectura.
- Validación de archivos por contenido real y por tamaño máximo, en el
  servidor. Los archivos nunca se sirven como estáticos públicos.
- Auditoría: quién subió, revisó, retiró, compartió y consultó, sin contenido.
- Todo funciona en la LAN salvo la llamada al modelo; los modelos locales
  (OCR, embeddings) y los assets se aprovisionan en el despliegue con su SHA-256.

### VII. DevSecOps: la seguridad se verifica en cada cambio

- **Pipeline de CI obligatorio** (GitHub Actions) en cada Pull Request y en
  `main`: lint, tests, SAST, dependencias vulnerables (SCA) y secretos.
- **SonarQube (Sonar way) es la puerta de calidad**: un PR no se mergea si el
  Quality Gate falla.
- **Secretos:** nunca en el repositorio. `gitleaks` en pre-commit y en el CI;
  credenciales de AWS y tokens en GitHub Secrets, SSM o el `.env` del servidor.
- **Dependencias:** `pip-audit` en el CI y Dependabot. Una vulnerabilidad alta
  o crítica sin corrección bloquea el merge, salvo excepción documentada.
- **Hallazgos:** no se aceptan sin justificación escrita en el PR.
- **Rama `main` protegida:** solo se integra por PR con el CI en verde.
- El repositorio es privado y nunca contiene datos personales reales.
- **Arranque:** el primer PR con código añade el pipeline con lint, tests,
  dependencias y secretos; SonarQube se activa en el PR siguiente y desde
  entonces todos los controles son obligatorios.

### VIII. Usabilidad: heurísticas de Nielsen

Toda pantalla cumple las 10 heurísticas de Nielsen, como en el ERP: estado
visible de todo proceso de más de 1 s; vocabulario de la notaría (criterio,
minuta, partida), nunca técnico; cancelar y volver; mismos componentes para la
misma función; validar antes de enviar y confirmar lo irreversible; reconocer
antes que recordar; filtros y búsqueda en listados; pantallas mínimas; errores
en lenguaje claro sin datos personales; ayuda breve junto a los campos. Mínimos
de accesibilidad: etiquetas, teclado, foco visible y contraste.

## Restricciones técnicas

- **Backend:** Python 3.13 + Django (LTS) y PostgreSQL 17 (`psycopg`), base y
  rol propios del módulo.
- **Frontend:** plantillas de Django + Bootstrap 5 + Alpine.js, con la marca de
  la notaría. Assets en `static/vendor/` con su versión; sin CDN.
- **Tareas en segundo plano:** worker con cola sobre PostgreSQL (sin Redis).
- **Extracción:** la del ERP (RapidOCR sobre ONNX Runtime en CPU, PyMuPDF,
  `.docx` desde el XML), reutilizada del confrontador.
- **Búsqueda:** embeddings `multilingual-e5-small` en ONNX Runtime (CPU),
  verificados por SHA-256, con vectores en la base; sin extensiones de base de
  datos mientras el volumen no lo exija.
- **Modelo de lenguaje:** Amazon Bedrock (Converse), proveedor y modelo por
  entorno.
- **Dependencias:** versiones fijadas con hashes. Ninguna dependencia nueva si
  la biblioteca estándar, Django o una ya instalada lo resuelve.
- **Calidad y seguridad:** `ruff` (con reglas `S`), `pytest` con cobertura,
  SonarQube, `gitleaks`, `pip-audit`, Dependabot, `pre-commit`.
- **Despliegue:** demo en AWS (EC2 detrás de un túnel de Cloudflare);
  producción on-premise en el Windows Server de la notaría, como el ERP (IIS +
  waitress, worker en tarea programada, HTTPS con certificado del dominio).

## Flujo de desarrollo

- Spec Kit por funcionalidad: `/speckit-specify` → `/speckit-clarify` →
  `/speckit-plan` → `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`.
- La spec manda: si el comportamiento cambia, primero `spec.md`, luego el código.
- Las reglas de negocio las define la notaría, no el agente. Toda duda queda
  como `[NEEDS CLARIFICATION]` hasta que el usuario responda.
- Un worktree por funcionalidad; integración a `main` mediante Pull Request.
- Cada `spec.md` incluye requisitos de seguridad y, si tiene interfaz, de UX
  (principio VIII); cada `plan.md` indica cómo se cumplen.

## Gobernanza

- Esta constitución prevalece sobre cualquier otra práctica del repositorio.
- Toda enmienda se hace por Pull Request, con motivo, versión nueva y
  actualización del Sync Impact Report.
- Versionado semántico: MAJOR = se elimina o redefine un principio; MINOR = se
  añade un principio o sección; PATCH = redacción.
- El "Constitution Check" de cada `plan.md` verifica los principios I–VIII.

**Version**: 3.0.0 | **Ratified**: 2026-12-14 | **Last Amended**: 2026-12-24
