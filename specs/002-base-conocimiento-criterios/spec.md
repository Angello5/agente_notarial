# Feature Specification: Base de conocimiento por criterios

**Feature Branch**: `002-base-conocimiento-criterios` (repo `agente_notarial`)

**Created**: 2026-12-12

**Status**: Plan aprobado en lo funcional (2026-12-14); pendiente de confirmar la estructura del repo propio

**Input**: User description: "Plataforma tipo Juztina solo para la Notaría Espinosa: un gran banco de información y un agente que responde a partir de ella. Mezclarla con Minka: antes de usar el chat se elige el criterio (de la organización, específico o grupal para áreas como legal o transferencias vehiculares). Cuando haya información nueva se sube según el criterio y queda guardada para que el agente responda con ella. Aclaraciones del 2026-12-07: el criterio específico es por usuario; todos pueden subir; hoy no hay contenido y hay que empezar desde cero; demo en AWS y producción on-premise; todas las áreas de la notaría; las respuestas se deben poder compartir como en ChatGPT. 2026-12-12: incluir como fuente inicial de normas el dataset abierto leyes-pe (11,029 artículos consolidados del SPIJ). 2026-12-14: cada criterio tiene también reglas de revisión al estilo del Playbook de Minka, para revisar minutas y documentos con el criterio de la notaría (ver `referentes.md`). 2026-12-15: los criterios siguen a Minka (Personal, Institucional y Compuesto) y se mantienen las áreas; ver «Aclaraciones 2026-12-15»."

## Origen

El agente F75 responde solo con lo que el abogado adjunta en cada consulta y con su propio conocimiento general; no tiene memoria de la notaría. El cliente quiere que el conocimiento de la notaría (normas, criterios internos, modelos, checklists) quede guardado una vez y que el agente lo use y lo cite en cada respuesta, separado por quién debe verlo.

## Marco constitucional

Esta funcionalidad vive en el repositorio `agente_notarial`, módulo del ERP Notarial con constitución propia (1.0.0, derivada de la del ERP). Su principio I permite IA generativa con control: citas validadas en el servidor, permisos antes del modelo e interruptor. También admite conservar conversaciones y el texto del banco, y el enlace compartido sin sesión (decisiones del usuario del 2026-12-12 y 2026-12-14). «F75» es el estudio de título que se desarrolló en el confrontador y llega aquí como spec 001.

## Aclaraciones 2026-12-15

- Criterios: **Institucional** (antes «Organización»), **Área** (Legal, Transferencias vehiculares…), **Compuesto** y **Personal**. Cada criterio tiene documentos y reglas de revisión.
- **Compuesto:** solo un administrador lo crea. Elige reglas de los criterios personales de varios miembros y las **copia** a un criterio nuevo: si después el miembro cambia o borra su regla, el compuesto no cambia. El administrador asigna qué usuarios lo usan.
- **La información de la notaría es el Institucional** (normas y documentos comunes): el chat consulta siempre el Institucional más los documentos del criterio elegido.
- **Una revisión aplica solo las reglas del criterio elegido**, como en Minka. Institucional es el criterio seleccionado por defecto.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Preguntar al agente dentro de un criterio y recibir respuesta citada (Priority: P1)

Un abogado abre el chat, elige el criterio en el que quiere consultar (Institucional, Mi espacio o un área como Legal o Transferencias vehiculares) y pregunta. El agente responde solo con información de ese criterio (más las normas de la Institucional) y cita cada fuente: norma y artículo, o documento y página. Si no encuentra nada, lo dice en vez de inventar.

**Why this priority**: Es el núcleo del producto: sin respuesta citada sobre el banco de la notaría no hay plataforma.

**Independent Test**: Con el banco cargado solo con normas públicas, un usuario pregunta «¿quién debe intervenir para vender un bien social?» en Institucional y recibe una respuesta que cita el artículo correspondiente del Código Civil con enlace a la fuente oficial.

**Acceptance Scenarios**:

1. **Given** normas cargadas en Institucional, **When** el usuario pregunta algo que esas normas responden, **Then** la respuesta cita al menos una fuente y cada cita abre el texto citado.
2. **Given** una pregunta sin respaldo en el criterio elegido, **When** el usuario la envía, **Then** el agente responde que no lo encuentra en ese criterio y no cita fuentes inventadas.
3. **Given** un artículo derogado en el banco, **When** el usuario pregunta sin pedir normas derogadas, **Then** la respuesta no se apoya en el artículo derogado.
4. **Given** el usuario eligió el área Vehicular, **When** pregunta, **Then** la respuesta solo usa fuentes de Vehicular y de Institucional, nunca de otra área ni del espacio personal de otra persona.

---

### User Story 2 - Subir información nueva a un criterio (Priority: P1)

Cualquier usuario sube un documento (PDF, Word, imagen o escaneo) y elige dónde guardarlo: Institucional, un área a la que pertenece o Mi espacio. El documento queda disponible para las siguientes consultas de ese criterio, con su autor y fecha visibles.

**Why this priority**: El banco empieza vacío; sin carga sencilla no se llena. Es inseparable de la Historia 1 para la demo.

**Independent Test**: Un usuario sube un checklist ficticio al área Legal y, minutos después, otro miembro de Legal pregunta por su contenido y recibe una respuesta que lo cita; un usuario que no es de Legal no lo ve.

**Acceptance Scenarios**:

1. **Given** un usuario miembro del área Legal, **When** sube un documento a Legal, **Then** el documento aparece en el listado de Legal con «subido por», fecha y estado «sin revisar».
2. **Given** un documento escaneado, **When** se sube, **Then** su texto se lee también en las páginas escaneadas (incluidos certificados con encabezado de texto y cuerpo en imagen) y, si la lectura es deficiente, se avisa al usuario.
3. **Given** un usuario que no pertenece al área Vehicular, **When** intenta subir a Vehicular, **Then** el sistema no se lo permite.
4. **Given** un documento con datos personales de un cliente, **When** el usuario lo sube a Institucional o a un área, **Then** el sistema le advierte antes de guardarlo que ese contenido será visible para todos los usuarios del criterio.

---

### User Story 3 - Compartir una respuesta (Priority: P2)

Un usuario comparte una conversación con un enlace, como en ChatGPT. Quien abre el enlace ve una copia fija de la conversación hasta ese momento, con sus citas. El autor puede revocar el enlace.

**Why this priority**: Es una exigencia del cliente, pero depende de que existan respuestas útiles (Historias 1 y 2).

**Independent Test**: Un usuario comparte una conversación; otro usuario de la notaría abre el enlace y ve el mismo contenido; tras revocar, el enlace deja de funcionar.

**Acceptance Scenarios**:

1. **Given** una conversación, **When** el autor crea el enlace, **Then** quien lo abre ve una copia que no cambia aunque la conversación continúe.
2. **Given** un enlace revocado, **When** alguien lo abre, **Then** ve un aviso de que ya no está disponible.
3. **Given** una respuesta que cita un documento del espacio personal del autor, **When** otra persona abre el enlace, **Then** ve el título de la cita pero no puede abrir ese documento.
4. **Given** una persona sin cuenta de la notaría, **When** abre el enlace, **Then** ve la conversación compartida (como en ChatGPT), pero no puede abrir ningún documento citado ni hacer preguntas.
5. **Given** un enlace creado hace meses, **When** se abre, **Then** sigue funcionando: los enlaces no vencen; solo dejan de funcionar si el autor los revoca o borra la conversación.

---

### User Story 4 - Historial de conversaciones (Priority: P2)

Cada usuario ve sus conversaciones anteriores en una barra lateral, puede retomarlas, renombrarlas y borrarlas.

**Why this priority**: Necesario para compartir y para el uso diario, pero la consulta funciona sin él.

**Independent Test**: Un usuario consulta, cierra sesión, vuelve a entrar y retoma la conversación; al borrarla desaparece de su historial y de cualquier enlace compartido.

**Acceptance Scenarios**:

1. **Given** conversaciones previas, **When** el usuario entra al chat, **Then** las ve ordenadas de la más reciente a la más antigua, solo las suyas.
2. **Given** una conversación borrada, **When** se abre un enlace que la compartía, **Then** el enlace ya no muestra el contenido.
3. **Given** una conversación antigua, **When** el usuario no la ha borrado, **Then** sigue en su historial: no hay borrado automático (supuesto por confirmar, ver Assumptions).

---

### User Story 5 - Curar el banco: revisar, reportar y retirar (Priority: P3)

Un responsable de área marca documentos como revisados, y cualquier usuario puede reportar un documento erróneo. El responsable puede retirarlo: deja de usarse en respuestas, pero se conserva su historial. El agente prefiere fuentes revisadas.

**Why this priority**: Como todos pueden subir, se necesita un control de calidad, pero la demo funciona sin él.

**Independent Test**: Un documento reportado y retirado deja de aparecer en las respuestas; sigue visible en el registro del responsable.

**Acceptance Scenarios**:

1. **Given** un documento «sin revisar», **When** el responsable lo marca revisado, **Then** las citas a ese documento lo indican como revisado.
2. **Given** un documento retirado, **When** cualquier usuario pregunta por su contenido, **Then** la respuesta no lo usa.

---

### User Story 6 - Banco inicial de normas públicas (Priority: P1)

Al iniciar, el banco de Institucional ya contiene las normas peruanas consolidadas que usa una notaría (Código Civil, Ley del Notariado, Código Procesal Civil, Ley General de Sociedades, tributación municipal, protección de datos, entre otras), divididas por artículo, con su estado (vigente o derogado) y el enlace a la fuente oficial. Se pueden actualizar cuando se publique una versión nueva de la fuente.

**Why this priority**: El cliente no tiene contenido propio todavía; sin normas precargadas la demo no responde nada.

**Independent Test**: Antes de subir ningún documento, una consulta sobre bancarización o bienes sociales recibe respuesta citada con artículo y enlace oficial.

**Acceptance Scenarios**:

1. **Given** el banco recién instalado, **When** se consulta el artículo 315 del Código Civil, **Then** el texto coincide con el texto consolidado oficial vigente y no trae pegado el título del artículo siguiente.
2. **Given** una versión nueva de la fuente de normas, **When** se actualiza, **Then** los artículos modificados se reemplazan, los derogados quedan marcados y se informa cuántos cambiaron.
3. **Given** normas que la fuente inicial no trae (bancarización, reglamentos de SUNARP, prevención de lavado de activos, asuntos no contenciosos), **When** se agregan, **Then** quedan en el mismo formato por artículo con su fuente oficial.

### User Story 7 - Revisar un documento con las reglas del criterio (Priority: P2)

El responsable de un área (o la organización) escribe en lenguaje simple las reglas de revisión de la notaría, por ejemplo: «si la minuta no indica el medio de pago y el precio supera el umbral de bancarización, observar». Cada regla tiene severidad (alta, media o baja). Un usuario sube una minuta, elige el criterio y pide «Revisar». Recibe hallazgos que muestran el texto exacto del documento, la regla que lo disparó, la norma que lo sustenta (con enlace) y por qué importa. Así funciona Minka.

**Why this priority**: Es lo que convierte el banco en una herramienta de trabajo y ordena los checklists que el agente F75 ya tiene. Depende de las Historias 1, 2 y 6.

**Independent Test**: Con la regla de bancarización cargada en Institucional, la revisión de una minuta ficticia sin medio de pago devuelve un hallazgo de severidad alta que cita la cláusula, la regla y el artículo de la Ley 28194.

**Acceptance Scenarios**:

1. **Given** reglas en Institucional y en el área Legal, **When** un miembro de Legal revisa una minuta con el criterio Legal, **Then** se aplican solo las reglas de Legal y cada hallazgo indica la regla y su criterio.
2. **Given** un hallazgo, **When** el usuario lo abre, **Then** ve el texto exacto del documento. Si el texto citado no aparece literalmente en el documento, el hallazgo no se muestra.
3. **Given** un documento que cumple todas las reglas, **When** se revisa, **Then** el resultado lo dice y no inventa hallazgos.
4. **Given** una regla editada, **When** se hace una revisión nueva, **Then** la revisión registra la versión del criterio usada; las revisiones anteriores conservan la versión con la que se hicieron.
5. **Given** un usuario con reglas personales, **When** revisa con Personal, **Then** se aplican solo sus reglas.
6. **Given** un compuesto creado por el administrador con reglas personales de dos usuarios, **When** uno de ellos edita su regla personal, **Then** el compuesto conserva la copia original; **and** solo los usuarios asignados ven y usan el compuesto.

### User Story 8 - Análisis profundo (Priority: P2)

Ante un estudio de título o una minuta difícil, el abogado activa «Análisis profundo» antes de enviar. Un modelo más potente estudia los documentos, revisa su propio borrador contra ellos y entrega la versión corregida. Tarda minutos, así que corre en segundo plano: el abogado puede seguir usando el agente o cerrar la página, y encuentra la respuesta en su historial.

**Why this priority**: Pedido del usuario (2026-12-23). Las preguntas rápidas siguen igual; solo paga más tiempo y costo quien lo necesita.

**Independent Test**: Con un doble del modelo, un análisis profundo hace dos llamadas al modelo configurado para ese modo, guarda solo la segunda respuesta en la conversación y no deja archivos temporales.

**Acceptance Scenarios**:

1. **Given** la opción activada, **When** el abogado envía, **Then** la pantalla responde de inmediato, muestra el paso en curso y permite cancelar; las preguntas normales no cambian.
2. **Given** un análisis terminado, **When** el abogado vuelve a la página, **Then** la pregunta y la respuesta, con sus citas ya validadas, están en su historial.
3. **Given** un análisis en curso, **When** el usuario lo cancela, **Then** no se guarda ninguna respuesta ni se hace la segunda llamada, y sus adjuntos temporales se borran.
4. **Given** que falla la revisión del borrador, **When** termina, **Then** se entrega el borrador con un aviso visible de que no tuvo la segunda revisión.

### Edge Cases

- Un usuario pertenece a varias áreas: solo consulta en el criterio que eligió (más Institucional), no en todas sus áreas a la vez.
- Dos fuentes se contradicen (un criterio interno del área frente a una norma): la respuesta muestra ambas y prioriza lo más específico, sin ocultar la norma.
- Se sube dos veces el mismo documento: se detecta y no se duplica.
- Un documento contiene instrucciones dirigidas al agente: se trata como texto a analizar, no como órdenes (como en F75).
- Un usuario es retirado de un área: deja de ver sus documentos y de citarlos en nuevas respuestas.
- El servicio del modelo no responde: el usuario recibe un mensaje claro y su pregunta no se pierde.
- Un escaneo ilegible: se avisa y no se presenta como «no consta».
- Dos reglas de criterios distintos se contradicen: se muestran ambos hallazgos con su criterio de origen; no se elige uno en silencio.
- Una regla mal escrita o ambigua: el responsable puede probarla contra un documento de ejemplo antes de activarla.
- El servidor se reinicia durante un análisis profundo: el análisis vuelve a la cola y se hace de nuevo.
- El usuario pierde el acceso al criterio mientras su análisis espera: el análisis termina en error y no usa esas fuentes.
- El modelo corta su respuesta por longitud: se informa como error; nunca se entrega un estudio cortado en silencio.

## Requirements *(mandatory)*

### Functional Requirements

**Criterios y permisos**

- **FR-001**: El sistema MUST ofrecer cuatro tipos de criterio: Institucional (todos los usuarios), Área (solo sus miembros), Compuesto (solo los usuarios que asigne el administrador) y Personal (solo su dueño).
- **FR-002**: Las áreas y los compuestos MUST ser configurables por un administrador (crear, renombrar, desactivar) y cada usuario MUST poder pertenecer a varios.
- **FR-003**: Antes de consultar, el usuario MUST elegir un criterio (Institucional por defecto); la búsqueda MUST limitarse a ese criterio más Institucional. Si el criterio es un área, un compuesto o Personal, sus documentos más afines MUST entrar en la respuesta aunque haya normas de Institucional más parecidas (hasta 3 de los 8 fragmentos), para que lo propio del área no quede tapado por las normas.
- **FR-004**: El control de acceso MUST aplicarse en el servidor en cada consulta, nunca depender de lo que responda el modelo.

**Banco de información**

- **FR-005**: Cualquier usuario MUST poder subir documentos a Institucional, a las áreas de las que es miembro y a su espacio personal.
- **FR-006**: Cada documento MUST registrar autor, fecha, criterio, estado (sin revisar, revisado, retirado) y versión.
- **FR-007**: El sistema MUST leer PDF, Word, imágenes y escaneos, reutilizando la lectura con OCR del ERP, y MUST avisar cuando la lectura sea deficiente.
- **FR-008**: Las normas MUST dividirse por artículo y conservar número, norma, estado de vigencia y enlace a la fuente oficial; los demás documentos, por sección o página.
- **FR-009**: El sistema MUST precargar en Institucional el banco de normas públicas a partir del dataset abierto leyes-pe (texto consolidado del SPIJ), verificando su integridad y limpiando los títulos del artículo siguiente que quedan pegados al texto.
- **FR-010**: El sistema MUST permitir actualizar el banco de normas con una versión nueva de la fuente e informar artículos nuevos, modificados y derogados.
- **FR-011**: El sistema MUST detectar documentos duplicados en un mismo criterio.

**Respuestas**

- **FR-012**: Cada respuesta MUST citar sus fuentes (norma y artículo, o documento y página) y cada cita MUST abrir el texto citado si el usuario tiene acceso a él.
- **FR-013**: Si el criterio no contiene información suficiente, el agente MUST decirlo y MUST NOT inventar citas, artículos ni normas.
- **FR-014**: Por defecto, las respuestas MUST NOT apoyarse en artículos derogados; MAY usarlos solo si el usuario lo pide, indicándolo.
- **FR-015**: El agente MUST preferir fuentes revisadas y, ante fuentes que se contradicen, MUST mostrar ambas.
- **FR-016**: El estudio de título de F75 (documentos del cliente adjuntos en la consulta) MUST seguir disponible; esos adjuntos MUST NOT guardarse en el banco salvo que el usuario los suba expresamente.

**Conversaciones y compartir**

- **FR-017**: El sistema MUST guardar las conversaciones de cada usuario, visibles solo para él, con opción de renombrar y borrar. Se guardan la pregunta, la respuesta y sus citas; los adjuntos y las revisiones con reglas no forman parte de la conversación. Al retomar una conversación, el servidor usa su criterio y su historial guardado, no los que envíe el navegador.
- **FR-018**: Las conversaciones MUST conservarse hasta que el usuario las borre; el plazo MUST ser configurable por si la notaría fija uno después (supuesto por confirmar).
- **FR-019**: El usuario MUST poder compartir una conversación con un enlace difícil de adivinar que muestra una copia fija, **sin vencimiento**, y que el autor puede revocar en cualquier momento (aclarado 2026-12-12).
- **FR-020**: El enlace compartido MUST poder abrirse sin sesión, como en ChatGPT (aclarado 2026-12-12); MUST NOT dar acceso a los documentos citados a quien no tenga permiso sobre su criterio, MUST NOT ser indexable por buscadores, y antes de crearlo el sistema MUST advertir al autor que cualquiera con el enlace verá la conversación, incluidos los datos que contenga.
- **FR-021**: El usuario MUST poder exportar una conversación a PDF y a Word.

**Curación y auditoría**

- **FR-022**: Cada área MUST tener al menos un responsable que pueda marcar documentos como revisados y retirarlos; cualquier usuario MUST poder reportar un documento.
- **FR-023**: Un documento retirado MUST dejar de usarse en respuestas y MUST conservarse en el registro.
- **FR-024**: El sistema MUST registrar quién subió, revisó, retiró, compartió y consultó, sin guardar el contenido de las consultas en el registro de auditoría. Los administradores ven ese registro en Agente › Registro. El contenido solo queda en el registro de invocaciones de Bedrock (30 días), según la excepción del principio IV de la constitución.
- **FR-025**: Al subir contenido a Institucional o a un área, el sistema MUST advertir que será visible para todos los usuarios del criterio y que no debe incluir datos personales de clientes salvo necesidad.

**Reglas de revisión (Playbook)**

- **FR-029**: Cada criterio MUST poder tener reglas de revisión escritas en lenguaje simple, cada una con título, descripción, severidad (alta, media, baja), tipos de documento a los que aplica y, opcionalmente, normas de sustento. Las crean el responsable del área, un administrador (Institucional y compuestos) o el dueño (Personal).
- **FR-030**: Una revisión MUST aplicar solo las reglas del criterio elegido (aclarado 2026-12-15), y cada hallazgo MUST indicar: texto exacto del documento, regla aplicada, criterio de origen, severidad, sustento legal citado (con enlace) y explicación.
- **FR-031**: El sistema MUST descartar todo hallazgo cuyo texto citado no aparezca literalmente en el documento revisado, comprobándolo en el servidor. Una respuesta del modelo que no se puede leer MUST mostrarse como error, nunca como un documento sin hallazgos.
- **FR-032**: Las reglas de cada criterio MUST versionarse; cada revisión MUST guardar la versión aplicada.
- **FR-034**: Un administrador MUST poder crear un compuesto eligiendo reglas de los criterios personales de varios usuarios; las reglas MUST copiarse (con referencia a la original) y MUST asignar los usuarios que lo usan.
- **FR-035**: El sistema MUST mostrar una pantalla «Criterios» con la lista de los criterios visibles para el usuario, agrupados por tipo, con su cantidad de reglas y de documentos y una marca en los que no puede editar. Al elegir uno, la misma pantalla MUST mostrar su tipo, nombre, descripción y quién puede editarlo, y dos pestañas: sus reglas (ordenadas por severidad, con búsqueda y filtro por severidad, y con creación y edición en línea para quien tiene permiso) y sus documentos, con acceso a la Biblioteca para subirlos (reorganizado 2026-12-17).
- **FR-036**: La pantalla «Biblioteca» MUST mostrar, para el criterio elegido, la lista de sus documentos con tipo, autor, fecha, revisión y estado, con búsqueda por título. En Institucional MUST listar además las normas cargadas, con su cantidad de artículos y cuántos están vigentes; en los demás criterios MUST indicar cuántos documentos y normas de Institucional usa también el agente. El formulario de subida MUST abrirse solo cuando el usuario lo pide (pedido 2026-12-17). La pantalla «Criterios» MUST mostrar esas mismas normas en una pestaña «Normas» de Institucional.
- **FR-037**: El usuario MUST poder pedir en el chat la explicación de un hallazgo de una revisión propia. El sistema envía al modelo los hallazgos guardados de esa revisión (regla, severidad, cita, motivo y sustento); el modelo explica por qué se marcó y MUST NOT retirarlo ni darlo por resuelto: eso lo decide el abogado. Una revisión ajena MUST responder 404 sin llamar al modelo.
- **FR-033**: Las listas de verificación y señales del agente F75 (`agente/actos/`, `agente/cotejo.py`) MUST poder cargarse como reglas iniciales de Institucional.

**Análisis profundo**

- **FR-038**: El usuario MUST poder pedir, por mensaje, un «Análisis profundo», apagado por defecto y sin que el sistema lo active solo. Usa el modelo configurado para ese modo; si no hay uno, el mismo de las preguntas.
- **FR-039**: Un análisis profundo MUST hacer dos pasos: estudiar lo recibido y revisar ese borrador contra los documentos y fragmentos. Solo la respuesta final se guarda y se muestra, con las mismas comprobaciones de citas y permisos que una pregunta normal. Si el segundo paso falla, MUST entregarse el borrador con un aviso.
- **FR-040**: El análisis MUST correr en segundo plano, mostrar en qué paso va y poder cancelarse. Cada usuario MUST tener como máximo uno en curso. La pregunta y los adjuntos esperan en un archivo temporal que se borra al terminar, fallar o cancelar; en la base nunca se guardan los adjuntos.
- **FR-041**: El registro de consultas MUST indicar qué modelo respondió y si fue un análisis profundo.
- **FR-042**: Con un proveedor sin búsqueda web, el sistema MUST borrar de la respuesta toda dirección web que no venía en lo que recibió el modelo, y el agente MUST NOT dar de memoria plazos, montos ni requisitos: dice que no lo encuentra y qué entidad lo publica.
- **FR-043**: Si en los documentos aparece una persona jurídica, el estudio de título MUST pedir, cuando es parte del acto y no constan, su partida registral vigente y la vigencia de poder de quien la representa.

**Despliegue**

- **FR-026**: La misma aplicación MUST poder instalarse en la nube para la demo y en el servidor de la notaría para producción, sin cambiar su funcionamiento.
- **FR-027**: Documentos, índice de búsqueda, conversaciones y permisos MUST residir donde se instale la aplicación; al servicio del modelo solo MUST enviarse la pregunta y los fragmentos necesarios para responderla.
- **FR-028**: Todo el módulo MUST poder apagarse con un interruptor (como F75), y apagado MUST NOT mostrarse ni responder.

### Key Entities

- **Área**: Unidad de la notaría (Legal, Transferencias vehiculares, etc.) o compuesto; nombre, tipo (área o compuesto), estado, miembros y responsables.
- **Membresía**: Relación entre usuario y área.
- **Criterio**: Documentos y reglas: Institucional, un Área, un Compuesto o el espacio Personal de un usuario.
- **Fuente**: Documento o norma guardada en un criterio; título, tipo (norma, criterio interno, modelo, checklist, otro), autor, fecha, estado de revisión, versión, vigencia y enlace oficial cuando es norma.
- **Fragmento**: Parte de una fuente que se busca y se cita (un artículo, una sección o una página), con su ubicación.
- **Conversación**: Preguntas y respuestas de un usuario dentro de un criterio, con las citas de cada respuesta.
- **Enlace compartido**: Copia fija de una conversación, sin vencimiento, con estado (activo o revocado), autor y fecha.
- **Reporte**: Aviso de un usuario sobre una fuente posiblemente errónea, con su resolución.
- **Regla**: Instrucción de revisión de un criterio: título, descripción, severidad, tipos de documento, normas de sustento, activa o no y, si es copia, la regla personal de origen.
- **Revisión**: Aplicación de las reglas de un criterio, en una versión dada, a un documento; tiene hallazgos.
- **Hallazgo**: Resultado de una revisión: texto citado, regla, severidad, sustento y explicación.
- **Análisis**: Análisis profundo pedido por un usuario: estado, paso en curso y, al terminar, el mensaje con la respuesta. No contiene la pregunta ni los adjuntos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: En un set de 50 preguntas validadas por la abogada, al menos el 85 % de las respuestas cita la fuente correcta y ninguna cita una fuente inexistente.
- **SC-002**: En el 100 % de las pruebas de permisos, ningún usuario recibe contenido de un área a la que no pertenece ni del espacio personal de otra persona.
- **SC-003**: Una pregunta típica se responde en menos de 15 segundos.
- **SC-004**: Un documento de texto de hasta 20 páginas queda disponible para consultas en menos de 2 minutos desde que se sube; un escaneo de hasta 6 páginas, en menos de 3 minutos.
- **SC-005**: Un usuario nuevo sube un documento a su área y lo consulta sin ayuda en su primer intento.
- **SC-006**: Compartir una conversación toma menos de 3 clics y el enlace muestra exactamente el contenido compartido.
- **SC-007**: Para las preguntas sin respaldo en el criterio, el agente lo reconoce en al menos el 90 % de los casos del set de evaluación.
- **SC-008**: En los casos ficticios de estudio de título (1 a 13), la revisión con las reglas iniciales detecta al menos los mismos defectos que el agente F75 (13 de 13 con el modelo de la demo), sin hallazgos con texto inexistente.

## Assumptions

- Usuarios y autenticación propios del módulo, con los mismos dos roles del ERP (Administrador y Usuario) administrados desde el Django admin. En el ERP, el módulo se instala dentro del confrontador (aclarado 2026-12-16): un solo ingreso, los usuarios y roles del confrontador, y el grupo «Agente» (Consulta, Criterios, Biblioteca) en su menú. El repo agente_notarial sigue funcionando solo para desarrollo y pruebas.
- «Criterio específico» significa espacio personal por usuario (aclarado el 2026-12-07).
- Todos los usuarios pueden subir (aclarado); el control de calidad es posterior (marca «sin revisar», reportes y retiro), no una aprobación previa. Si el cliente prefiere aprobación previa para Institucional, es un cambio acotado.
- La lista de áreas de la Notaría Espinosa se carga al inicio; hasta tenerla se usan Legal y Transferencias vehiculares (los tipos que el ERP ya conoce).
- El servidor de la notaría no tiene GPU: en producción, documentos, índice y conversaciones quedan en la notaría y solo la pregunta con los fragmentos encontrados se envía al servicio del modelo.
- Fuente inicial de normas: release v0.3.0 del dataset abierto leyes-pe (crafter-research, código MIT; textos normativos de dominio público por el art. 9 del D. Leg. 822), 11,029 artículos de 85 normas consolidadas del SPIJ con corte 2026-12-10. Se verificó su hash publicado y su texto coincide con los 26 artículos del Código Civil verificados a mano en F75 (salvo diferencias de formato y una palabra en el art. 140). No es una fuente oficial: se cita siempre el enlace oficial del SPIJ y se reimporta por versión.
- Normas que la fuente no trae y se agregarán: Ley 28194 (bancarización), Reglamento General de los Registros Públicos, reglamentos de SUNARP (predios y vehicular), prevención de lavado de activos para notarios (Ley 27693 y Res. SBS 1754-2024), Ley 26662 y precedentes del Tribunal Registral.
- Los hallazgos y análisis propios de leyes-pe (pruebas en Lean, «inconsistencias», monitor del Congreso) no se cargan como derecho vigente.
- Los adjuntos de clientes en el estudio de título siguen sin guardarse (F75).
- Conversaciones: se conservan hasta que el usuario las borre. El usuario no contestó el plazo; se toma este valor por defecto, coherente con los enlaces sin vencimiento, y se confirma al revisar el plan.
- El SPIJ no responde al 2026-12-14 (ni la web ni su API). La demo usa el corte de leyes-pe (SPIJ, 2026-12-10) y los artículos ya verificados a mano en F75 (`agente/prompt/normas_peru.md`, incluida la Ley 28194). Las normas faltantes se importan del SPIJ cuando vuelva, o de El Peruano.
- Análisis profundo: la respuesta puede ser más larga que la normal (hasta 250 palabras una pregunta y 500 un estudio de título). El límite es un supuesto por validar con la abogada.
- Los modelos de cada modo se eligen por configuración. Cambiar el modelo exige la medición del principio III de la constitución y, si procesa fuera de la región actual o no admite temperatura 0, enmendar antes el principio I.
- Reglas de revisión: la notaría las escribe en lenguaje simple y el modelo las aplica; las comprobaciones deterministas de F75 (`cotejo.py`) se mantienen como red de seguridad.
- Fuera de alcance para la demo: integración con SISGEN (solo se lee la consulta que el usuario adjunta), jurisprudencia judicial, app móvil.
