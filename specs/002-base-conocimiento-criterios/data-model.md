# Data Model: base de conocimiento por criterios

Todo va en `agente/models.py`. PostgreSQL 17 vía ORM, sin extensiones: `BinaryField`, `JSONField`, `TextField` y llaves foráneas.

## Criterio (sin tabla)

Un criterio es una de cuatro formas, según dos columnas en cada objeto que pertenece a un criterio (`Fuente`, `Regla`, `Conversacion`, `Revision`):

| Criterio | `area` | `dueno` |
|---|---|---|
| Organización | null | null |
| Área o Compuesto X | X | null |
| Personal de U | null | U |

Una restricción `CheckConstraint` impide que `area` y `dueno` estén llenos a la vez. Una sola función, `services.q_criterio(usuario, criterio)`, devuelve el `Q` permitido:

- **Organización:** solo Organización.
- **Un área o compuesto:** Institucional más ese criterio, si el usuario es miembro.
- **Personal:** Institucional más lo del propio usuario.

Esto vale para los documentos (chat). Las reglas de una revisión salen solo del criterio elegido (`services.reglas_para`, FR-030). En la interfaz, Organización se llama «Institucional»; en el código sigue siendo `org`.

Se usa en todas las lecturas (FR-003, FR-004).

## Entidades

**Area**
- Campos: `nombre` (único), `activa`, `tipo` (`area` o `compuesto`, FR-001).
- Se administra en el Django admin.

**Membresia**
- Campos: `usuario` (FK), `area` (FK), `responsable` (bool).
- `unique(usuario, area)`.
- `responsable` permite marcar documentos como revisados, retirarlos y editar las reglas del área (FR-022). Es una marca por área, no un rol global.

**Fuente**
- Es una norma completa (p. ej. el Código Civil) o un documento subido.
- Campos:
  - `titulo`;
  - `tipo`: norma, interno, modelo, checklist u otro;
  - `area`, `dueno`;
  - `autor` (FK usuario, null para las cargadas por comando);
  - `creada_el`;
  - `sha256` del archivo o del JSONL;
  - `estado`: pendiente, procesando, lista o error;
  - `revision`: sin revisar, revisado o retirado;
  - `revisada_por`, `revisada_el`;
  - `lectura_deficiente` (bool);
  - `ruta_temporal`: se vacía al indexar;
  - `norma_id`: p. ej. `DL-295`, solo para normas;
  - `version_fuente`: p. ej. `leyes-pe v0.3.0` o `verificado F75`.
- Restricciones:
  - `unique(sha256, area, dueno)` para los duplicados (FR-011);
  - `unique(norma_id)` cuando no es null.
- Transiciones: `pendiente → procesando → lista | error`. `revision` cambia solo por un responsable o un administrador. `retirado` saca la fuente de la búsqueda, pero se conserva (FR-023).

**Fragmento**
- Es la unidad que se busca y se cita.
- Campos:
  - `fuente` (FK, CASCADE);
  - `orden`;
  - `ubicacion`: «Art. 315» o «pág. 3»;
  - `texto`;
  - `vigente` (bool; los derogados no se usan salvo que se pidan, FR-014);
  - `url_oficial`: el enlace del SPIJ por artículo de norma;
  - `hash_texto`, para las diferencias al actualizar (FR-010);
  - `vector` (`BinaryField`, 384 `float32`).
- Índice `(fuente, orden)`.

**Conversacion**
- Campos: `usuario` (FK), `area`, `dueno` (el criterio elegido), `titulo`, `creada_el`, `actualizada_el`.
- Solo la ve su usuario.
- Se conserva hasta que el usuario la borra (FR-018, por defecto).

**Mensaje**
- Campos: `conversacion` (FK, CASCADE), `rol` (usuario o agente), `texto`, `citas` y `creado_el`.
- `citas` es un JSON `[{n, fragmento_id, titulo, ubicacion}]`.

**Analisis** (FR-038 a FR-040)
- Campos:
  - `usuario` (FK, CASCADE);
  - `conversacion` (FK, CASCADE, null): la conversación que continúa; null si empieza una nueva;
  - `mensaje` (FK, CASCADE, null): la respuesta, al terminar;
  - `estado`: pendiente, procesando, lista, error o cancelado;
  - `paso`: 0 en cola, 1 estudio, 2 revisión del borrador;
  - `ruta_temporal`: JSON con la pregunta y los adjuntos, solo legible por el servicio; se vacía al terminar;
  - `aviso`, `detalle_error`, `creado_el`.
- Restricción: un solo análisis pendiente o procesando por usuario.
- Transiciones: `pendiente → procesando → lista | error`; `cancelado` desde los dos primeros.

**EnlaceCompartido**
- Campos: `conversacion` (FK, CASCADE), `token` (único, 43 caracteres), `copia`, `creado_el`, `revocado_el` (null = activo).
- `copia` es un JSON con los mensajes y los títulos de las citas, sin texto de fuentes.
- Sin vencimiento (FR-019).

**Regla**
- Campos:
  - `area`, `dueno`;
  - `titulo`;
  - `descripcion`: lenguaje simple;
  - `severidad`: alta, media o baja;
  - `tipos_documento`: JSON con una lista, vacía = todos;
  - `normas`: JSON con referencias, p. ej. `["Ley 28194 art. 5-A"]`;
  - `activa`;
  - `creada_por`, `creada_el`;
  - `reemplaza` (FK a sí misma, null);
  - `copiada_de` (FK a sí misma, null, SET_NULL): la regla personal de la que salió la copia de un compuesto (FR-034).
- Editar crea una fila nueva con `reemplaza` = la anterior, y la anterior queda `activa=False` (FR-032).

**Revision**
- Campos:
  - `usuario`, `area`, `dueno`;
  - `documento_titulo`, `documento_sha256`: el documento no se guarda;
  - `reglas`: JSON con los ids usados, que son la versión;
  - `creada_el`. Se guarda al terminar; si el modelo falla no queda revisión.

**Hallazgo**
- Campos:
  - `revision` (FK, CASCADE);
  - `regla` (FK, SET_NULL);
  - `severidad`;
  - `cita`: texto literal validado;
  - `explicacion`;
  - `sustento`: JSON `[{fragmento_id, ubicacion, url_oficial}]`.

**Reporte** (entrega D)
- Campos: `fuente`, `usuario`, `motivo`, `creado_el`, `resuelto_por`, `resuelto_el`.

## Auditoría (FR-024)

No hay una tabla de eventos nueva:

- **Quién subió o revisó:** columnas de `Fuente`.
- **Quién compartió:** `EnlaceCompartido` y su conversación.
- **Quién consultó:** `ConsultaAgente`, el registro de F75 sin contenido. Incluye el modelo y si fue un análisis profundo (FR-041).
- **Quién revisó un documento:** `Revision`.

## Supresión (Ley 29733)

- **Borrar una conversación** borra sus mensajes y enlaces. También cancela su análisis en curso y borra el temporal.
- **Borrar una fuente** borra sus fragmentos.
- **Retirar una fuente** no borra nada; la supresión a pedido es borrar.
