# Research: Base de conocimiento por criterios

Cada decisión elige la opción más simple que cumple la spec y la constitución.

## R1. Dónde guardar y cómo buscar los vectores

- **Decision**: guardar el vector de cada fragmento (e5, 384 `float32`) en un `BinaryField` y comparar por coseno con numpy, por fuerza bruta. Los permisos se filtran antes, en SQL.
- **Rationale**:
  - Con unos 12 mil fragmentos, la fuerza bruta tarda milisegundos y no necesita índice.
  - No requiere instalar extensiones en el PostgreSQL 17 del Windows Server (pgvector allí se compila a mano).
- **Alternatives considered**:
  - pgvector: es la mejora natural cuando el banco supere unos 200 mil fragmentos; hoy añade un paso de instalación en Windows sin beneficio medible.
  - Chroma o FAISS: dependencia y proceso nuevos; la constitución prohíbe Redis y capas de caché.
- `ponytail:` se lee la matriz de la base en cada consulta (unos 18 MB). Si se mide más de 1 s, se agrega una matriz en memoria por proceso, invalidada por la última fecha de cambio de `Fragmento`.

## R2. Modelo de embeddings

- **Decision**: `intfloat/multilingual-e5-small`, que ya está en `adaptadores/modelos_sentido.toml` con su SHA-256 (se copia el manifiesto del confrontador) y se verifica al cargar. Se usan los prefijos `query:` para la pregunta y `passage:` para el fragmento.
- **Rationale**: ya está aprobado por la constitución (F61), corre en CPU sin red y es multilingüe. Ninguna dependencia que el ERP no tenga ya: `tokenizers` está en el `requirements-sentido.txt` del confrontador.
- **Alternatives considered**:
  - Embeddings de Bedrock (Titan, Cohere): sacarían el texto del banco fuera de la notaría, contra FR-027.
  - Modelos más grandes (e5-base, bge-m3): más lentos en CPU y sin medición previa.
- Límite: e5 lee 512 tokens. Los artículos largos se truncan solo para el vector; el texto completo se guarda y se cita.

## R3. Búsqueda léxica

- **Decision**: no hay BM25 en la entrega A. Se combinan dos cosas:
  1. **referencia directa**: un patrón para «art./artículo N del/de la <norma o alias>», con los alias del catálogo de leyes-pe, va primero;
  2. **similitud e5**: los 8 fragmentos más parecidos.
- **Rationale**: la mayoría de consultas notariales citan el artículo o describen el supuesto. La referencia directa cubre lo que e5 hace peor (números exactos).
- **Alternatives considered**:
  - Búsqueda de texto completo de PostgreSQL (`SearchVector` en español): es la primera opción si hace falta, sin dependencias.
  - BM25 en Python: código extra sin medición que lo pida.
- `ponytail:` si el set de 50 preguntas (SC-001) queda por debajo del 85 %, se agrega la búsqueda de texto completo de PostgreSQL y se combinan los rankings.

## R4. Fuente inicial de normas (SPIJ caído)

- **Decision**: cargar la release v0.3.0 de leyes-pe (`leyes-pe-articulos.jsonl`), verificando el SHA-256 contra `SHA256SUMS.txt`. Se cargan solo las normas nacionales (se excluyen las 25 ordenanzas regionales, `law_id` `OR-*`): 60 normas, 10,826 artículos, 641 de ellos derogados. Incluye las leyes orgánicas de Municipalidades y de Gobiernos Regionales, que son nacionales aunque leyes-pe las clasifique en la rama «descentralizacion».
- Además se cargan los artículos verificados a mano en F75 (`agente/prompt/normas_peru.md`, que incluye la Ley 28194). Si un artículo está en ambos, prevalece el verificado a mano.
- El enlace citado es siempre el oficial del SPIJ (`spij_url`).
- **Rationale**: el 2026-12-14 el SPIJ no responde, ni la web ni su API (comprobado). leyes-pe es el corte del SPIJ del 2026-12-10, con licencia MIT, y su texto coincide con los 26 artículos verificados.
- **Limpieza**: si la última línea de un artículo es corta, no termina en puntuación y no es un inciso, se descarta (es el epígrafe del artículo siguiente, p. ej. «Derechos fundamentales de la persona» al final del art. 1 de la Constitución). Lo cubre un test con casos reales del dataset.
- **Actualización (FR-010)**: se compara por `(norma, artículo)` y hash del texto, y se informa cuántos artículos son nuevos, modificados y derogados.
- **Pendiente** (cuando vuelva el SPIJ o desde El Peruano), con el mismo formato por artículo:
  - Reglamento General de los Registros Públicos;
  - reglamentos SUNARP;
  - Ley 26662;
  - Ley 27693;
  - precedentes del Tribunal Registral.

## R5. Ingesta de documentos subidos

- **Decision**: la subida guarda el archivo en el directorio temporal y crea una `Fuente` pendiente. El comando `procesar_fuentes --continuo` es el worker: toma la siguiente pendiente con `select_for_update(skip_locked)`, el mismo patrón que la cola del confrontador. En cada fuente:
  - extrae el texto con `adaptadores/extraccion.py` (OCR incluido, con el arreglo de páginas escaneadas);
  - lo divide por página, o por artículo si el documento lo tiene;
  - calcula los vectores;
  - **borra el original en `finally`**.
- **Rationale**: reutiliza la cola, el OCR y la política de temporales del ERP (principio IV). Sin cola nueva.
- **Duplicados (FR-011)**: el SHA-256 del archivo es único por criterio.

## R6. Respuesta con citas

- **Decision**: el servidor arma el prompt con los fragmentos numerados `[F1]…[F8]` y `prompt/conocimiento.md` pide citar solo esos marcadores. Al volver la respuesta, `citas.py`:
  - convierte `[F#]` en enlaces al fragmento;
  - **elimina los marcadores inexistentes**;
  - si no queda ninguna cita y había fragmentos, añade el aviso «sin respaldo en el criterio».
- **Rationale**: FR-012 y FR-013 se cumplen por código y no dependen de que el modelo obedezca.
- **Alternatives considered**: tool use o agentes con búsqueda propia. Son más llamadas y más lentas, y el control de acceso pasaría por el modelo (FR-004).

## R7. Reglas y revisión (Playbook)

- **Decision**: una revisión es una llamada al modelo con:
  - el texto del documento (temporal, como en F75);
  - las reglas del criterio elegido más las de Organización;
  - por cada regla, los fragmentos de normas más afines (R1/R3).

  `prompt/revision.md` pide un JSON `[{regla, cita, explicacion, sustento:[F#]}]`. Validación en el servidor (`citas.py`):
  - la `cita` debe aparecer **literal** en el documento, comparando sin distinguir espacios ni mayúsculas;
  - `regla` debe ser una de las enviadas;
  - el `sustento` debe estar entre los `F#` enviados.

  Lo que no pasa la validación se descarta (FR-031). Las señales deterministas de `cotejo.py` se agregan como hallazgos de origen «detector».
- **Versionado (FR-032)**: editar una regla crea una fila nueva que `reemplaza` la anterior y desactiva la vieja. La revisión guarda los ids de las reglas usadas. No hace falta una tabla de versiones.
- **Reglas iniciales (FR-033)**: cada ítem numerado de `agente/actos/*.md` se convierte en una `Regla` de Organización.
- **Alternatives considered**: un motor de reglas con condiciones estructuradas. La notaría escribe en lenguaje natural, como en Minka, y las reglas duras ya están en `cotejo.py`.

## R8. Enlace compartido

- **Decision**:
  - el token es `secrets.token_urlsafe(32)`;
  - se guarda una copia fija en JSON (mensajes y títulos de citas, sin el texto de fuentes privadas);
  - la vista no exige login, como excepción única;
  - lleva `X-Robots-Tag: noindex` y `<meta name="robots" content="noindex">`;
  - la revocación pone `revocado_el`;
  - borrar la conversación borra sus enlaces (`CASCADE`).
- Los fragmentos citados solo se abren desde la copia si quien la ve tiene sesión y permiso sobre el criterio, con la misma función de permisos.

## R9. Exportar (FR-021)

- **Decision**: el PDF se obtiene desde el navegador con una hoja de estilos de impresión (`@media print`) en la vista de la conversación.
- Word se genera con `adaptadores/docx_corregido.py` si su escritor admite párrafos simples; si no, se pospone. La exportación va en la entrega D.
- `ponytail:` no hay generador de PDF en el servidor; se agrega si la notaría necesita archivarlos sin navegador.

## Decisiones tomadas por defecto (confirmar al revisar el plan)

- Las conversaciones se conservan hasta que el usuario las borre (FR-018).
- La carga inicial incluye todas las normas nacionales de leyes-pe, no solo las notariales, para que cualquier área tenga respaldo.
- Áreas iniciales: Legal y Transferencias vehiculares, hasta recibir la lista de la notaría.
