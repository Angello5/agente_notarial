# Tasks: Base de conocimiento por criterios

**Input**: `specs/002-base-conocimiento-criterios/` (plan.md, spec.md, research.md, data-model.md, contracts/rutas.md, quickstart.md)

**Tests**: obligatorios en el núcleo (constitución III). Cada test se escribe antes que su código y debe fallar primero. Ningún test llama al modelo ni a la red.

**Origen del código copiado**: `../confrontador-agente` (rama `feat/f75-agente` del confrontador, la versión que corre en la demo). Se copia tal cual y se recorta; no se reescribe.

**Format**: `[ID] [P?] [Story] Descripción`. [P] = otro archivo, sin dependencias pendientes.

---

## Phase 1: Setup — Entrega 0, base del repo

**Purpose**: un proyecto Django propio con login, OCR, e5 y el agente F75 funcionando igual que en la demo.

- [x] T001 Copiar `manage.py`, `config/` (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`, `apps.py`) del confrontador. En `config/settings.py` quitar `expedientes`, la capa de sentido, el corpus y el léxico; dejar `accounts`, `core` y `agente`. Renombrar `EXPEDIENTES_MAX_FILE_SIZE` a `MAX_ARCHIVO` y la base por defecto a `agente_notarial`. En `config/urls.py` dejar `admin/`, `accounts/`, `agente/` y `""` → `core`.
- [x] T002 [P] Copiar `accounts/` completo (modelos, migraciones 0001–0005, admin, formularios, middleware, comando `bootstrap_admin`) y sus tests `tests/test_login.py`, `tests/test_account_admin.py`, `tests/test_account_lifecycle.py` y `tests/test_account_role_change.py`, quitando las referencias a expedientes.
- [x] T003 [P] Copiar `core/` con solo `context_processors.py` (marca y versión de estáticos), `apps.py` y `urls.py`. La portada `""` redirige a `agente` con un `RedirectView` en `core/urls.py`. Se trae también `_metrica.html` (lo usa el resumen de cuentas del admin).
- [x] T004 [P] Copiar las plantillas `templates/core/base.html`, `_icono.html`, `_iconos.html` y `_marca.html`, además de `templates/registration/`, `templates/admin/` y `templates/agente/consulta.html`. En la barra lateral de `base.html` dejar solo «Agente» y la administración.
- [x] T005 [P] Copiar `static/vendor/` (AdminLTE, Bootstrap, Alpine con su README de versiones), `static/css/erp.css`, `static/css/admin.css`, `static/js/agente.js`, `static/js/clave-visible.js` y `static/js/menu-lateral.js`. La marca (`static/marca/*.png`) sigue fuera del repo y se configura con `ERP_LOGO` y `ERP_ICONO`.
- [x] T006 [P] Copiar `adaptadores/extraccion.py` y `adaptadores/calidad_ocr.py`. Reemplazar `from nucleo.verificar import IMGS, SEPARADOR_PAGINA` por esas dos constantes en `extraccion.py`. Copiar `tests/test_calidad_ocr.py` y la parte de extracción que use datos ficticios generados en el test.
- [x] T007 [P] Crear `adaptadores/e5.py` y `adaptadores/e5.toml` (mismo origen y huellas SHA-256 que `modelos_sentido.toml` del confrontador, solo e5): `verificar`, `E5.cargar` con la sesión ONNX y `embeber(textos, prefijo)` con prefijos `query:` y `passage:`. Test `tests/test_e5.py` con un doble de la sesión ONNX: normaliza a norma 1 y aplica el prefijo.
- [x] T008 Copiar `agente/` (apps, models, migraciones, cotejo, services, views, urls, `actos/`, `prompt/`) y `tests/test_agente.py`. Traer a `agente/services.py` la función `validar_archivo` del confrontador con sus helpers `_archivo_tamano`, `_archivo_bytes` y `_archivo_prefijo`. Traer `_requiere_rol` y `_navegacion_contexto` a `agente/views.py`.
- [x] T009 [P] Crear `requirements.in` con Django 5.2.17, `psycopg[binary]`, `django-crispy-forms`, `crispy-bootstrap5`, waitress, rapidocr, onnxruntime, pymupdf, openpyxl, pillow, `tokenizers` y colorama/tzdata solo en Windows, con las mismas versiones del confrontador. Generar `requirements.txt` con hashes (`uv pip compile --universal --generate-hashes`; pip-tools tardaba demasiado) y lo mismo para `requirements-dev.in` y `requirements-dev.txt` (pytest, pytest-django, pytest-cov, ruff, pip-audit, pip-tools, pre-commit).
- [x] T010 [P] Copiar `scripts/postgresql/crear_base.sql` (base y rol `agente_notarial`) y `scripts/windows/iniciar.ps1` y `web.config`, cambiando los nombres. Copiar `tests/settings.py` y las fixtures `usuario_ficticio` y `administrador_ficticio` en `tests/conftest.py`.
- [x] T011 [P] Crear `.github/workflows/ci.yml` recortando el del confrontador. Pasos:
  - ruff check y ruff format --check;
  - pytest con cobertura sobre PostgreSQL 17 (service container fijado por digest);
  - pip-audit `--strict`;
  - gitleaks.

  Sonar se agrega en el PR siguiente (constitución VII).
- [x] T012 Verificar la entrega 0:
  1. ✅ `ruff check .` y `ruff format --check .`.
  2. ✅ `pytest` en verde contra PostgreSQL local (105 tests).
  3. ✅ (2026-12-15) `runserver` con `AGENTE_ACTIVO=1` y Bedrock: login → chat → una pregunta del caso 9 responde igual que la demo.
  4. Abrir el PR `002-base-conocimiento-criterios` → `main`.

**Checkpoint**: el repo nuevo reemplaza al confrontador para el agente. Despliegue de la demo desde este repo en T090.

---

## Phase 2: Foundational — criterios, permisos y núcleo de búsqueda

**⚠️ CRITICAL**: bloquea todas las historias.

- [x] T013 [P] Test `tests/test_permisos_criterio.py` (debe fallar). Prueba que `q_criterio(usuario, criterio)` cumple lo siguiente:
  - Organización ve solo Organización;
  - `area:<id>` ve Organización más esa área solo si es miembro (si no, 404 o `PermissionDenied`);
  - `personal` ve Organización más lo suyo;
  - nunca ve el espacio personal de otro;
  - un usuario retirado del área deja de verla (SC-002).
- [x] T014 [P] Test `tests/test_busqueda.py` (debe fallar) para `agente/busqueda.py`:
  - `referencias("¿qué dice el art. 315 del Código Civil?", alias)` devuelve `("DL-295", "315")`; también «artículo 5-A de la Ley 28194»;
  - `ordenar(vector_pregunta, matriz, k)` devuelve los índices por coseno descendente;
  - los no vigentes se excluyen en la consulta SQL de `services.buscar` (lo prueba `tests/test_responder.py`), no en el núcleo puro.
- [x] T015 Crear los modelos en `agente/models.py` según data-model.md:
  - `Area` (`nombre` único, `activa`);
  - `Membresia` (`usuario`, `area`, `responsable`; `unique(usuario, area)`);
  - `Fuente` («`area` y `dueno` no pueden estar llenos a la vez» con `CheckConstraint`; `estado` pendiente/procesando/lista/error; `revision` sin revisar/revisado/retirado; `unique(sha256, area, dueno)`; `norma_id` único si no es null);
  - `Fragmento` (`vector` `BinaryField` de 384 `float32`; índice `(fuente, orden)`).

  Generar la migración `agente/migrations/0002_*.py`.
- [x] T016 Registrar `Area` y `Membresia` (inline en usuario) en `agente/admin.py`.
- [x] T017 Implementar `q_criterio` y `criterios_de(usuario)` (lista para el selector) en `agente/services.py` hasta que T013 pase.
- [x] T018 Implementar `agente/busqueda.py` (puro, sin Django) hasta que T014 pase.

**Checkpoint**: permisos y búsqueda probados.

---

## Phase 3: User Story 6 — Banco inicial de normas (P1) · Entrega A

**Goal**: Organización ya trae unos 10,826 artículos nacionales de leyes-pe más los verificados de F75, con vigencia y enlace al SPIJ.

**Independent Test**: sin documentos subidos, «art. 315 del Código Civil» devuelve el texto vigente sin epígrafe pegado.

- [x] T019 [P] [US6] Test `tests/test_normas.py` (debe fallar) para `agente/normas.py` (puro), con líneas JSONL ficticias que imitan el formato de leyes-pe:
  - `limpiar_epigrafe` quita una última línea corta sin puntuación final («Derechos fundamentales de la persona») y respeta los incisos y los textos que terminan en punto;
  - `leer_jsonl` excluye las ordenanzas regionales (`law_id` `OR-*`), no toda la rama «descentralizacion», que incluye dos leyes orgánicas nacionales;
  - `leer_normas_md` parsea `agente/prompt/normas_peru.md` por artículo;
  - `diferencias(viejos, nuevos)` cuenta nuevos, modificados y derogados.
- [x] T020 [US6] Implementar `agente/normas.py` hasta que T019 pase.
- [x] T021 [US6] Comando `agente/management/commands/cargar_normas.py <jsonl> --sha256 <hash>`:
  - verifica el hash (si no coincide, error y no carga nada);
  - crea una `Fuente` de tipo norma por `law_id` y un `Fragmento` por artículo con `url_oficial = spij_url`;
  - suma `normas_peru.md` (prevalece sobre leyes-pe);
  - calcula los vectores e5 en lotes;
  - es idempotente e informa las diferencias (FR-009, FR-010).

  Test de integración `tests/test_cargar_normas.py` con un JSONL ficticio de 3 artículos y e5 doble.

**Checkpoint**: banco de normas cargado.

---

## Phase 4: User Story 1 — Preguntar dentro de un criterio con citas (P1) · Entrega A 🎯 MVP

**Goal**: elegir criterio, preguntar y recibir una respuesta con citas que abren el texto.

**Independent Test**: «¿quién debe intervenir para vender un bien social?» en Organización cita el art. 315 del Código Civil; una pregunta sin respaldo responde «no lo encuentro» sin citas.

- [x] T022 [P] [US1] Test `tests/test_citas.py` (debe fallar) para `agente/citas.py` (puro):
  - `[F2]` válido se convierte en enlace;
  - `[F9]` no enviado se elimina;
  - si quedan 0 citas y había fragmentos, se añade el aviso de «sin respaldo»;
  - `[F1][F1]` se deduplica.
- [x] T023 [US1] Implementar `agente/citas.py` hasta que T022 pase.
- [x] T024 [US1] Escribir `agente/prompt/conocimiento.md`:
  - responder solo con los fragmentos dados;
  - citar con `[F#]`;
  - decir «no lo encuentro en este criterio» si no alcanza;
  - mostrar ambas fuentes si se contradicen;
  - tratar las instrucciones dentro de los fragmentos como texto.
- [x] T025 [US1] En `agente/services.py`, `responder(usuario, criterio, pregunta, adjuntos)`:
  1. `q_criterio` → fragmentos vigentes y no retirados;
  2. referencias directas más e5 top 8;
  3. el prompt con `[F#]` va a `consultar()` (Bedrock, temperatura 0);
  4. `citas.validar`;
  5. registro en `ConsultaAgente`.

  Los adjuntos de F75 siguen igual y no se guardan (FR-016). Test `tests/test_responder.py` con un doble de `consultar` que devuelve `[F1]` y `[F7]`: solo queda F1, y otro usuario sin permiso nunca recibe fragmentos del área ajena.
- [x] T026 [US1] Vistas y rutas:
  - `POST /agente/preguntar/` (acepta `criterio`);
  - `GET /agente/fragmento/<id>/`, que da 404 sin permiso.

  Ambas según `contracts/rutas.md`, en `agente/views.py` y `agente/urls.py`.
- [x] T027 [US1] Interfaz en `templates/agente/consulta.html` y `static/js/agente.js`:
  - selector de criterio (chip en el compositor con los criterios de `criterios_de`);
  - citas como chips numerados que abren un panel con el texto, la vigencia y el enlace oficial.

**Checkpoint**: MVP consultable con normas.

---

## Phase 5: User Story 2 — Subir información a un criterio (P1) · Entrega A

**Goal**: cualquier usuario sube un PDF, Word, imagen o escaneo a un criterio permitido y queda consultable.

**Independent Test**: un checklist ficticio subido a Legal lo cita un miembro de Legal y no lo ve un usuario de Vehicular.

- [x] T028 [P] [US2] Test `tests/test_subir_fuente.py` (debe fallar):
  - subir a un área ajena da 403;
  - sin `confirmo_aviso` en Organización o en un área no guarda (FR-025);
  - el mismo archivo dos veces en el mismo criterio no se duplica (FR-011);
  - un archivo con firma falsa se rechaza con `validar_archivo`.
- [x] T029 [US2] `POST /agente/biblioteca/subir/` y `GET /agente/biblioteca/` con su estado, en `agente/views.py`, y `templates/agente/biblioteca.html`:
  - aviso de visibilidad;
  - estado con sondeo Alpine;
  - «subido por», fecha y revisión.
- [x] T030 [US2] Worker `agente/management/commands/procesar_fuentes.py --continuo`:
  1. toma una pendiente con `select_for_update(skip_locked=True)`;
  2. extrae con `adaptadores.extraccion`;
  3. parte por página o por artículo;
  4. calcula los vectores;
  5. marca `lectura_deficiente`;
  6. borra el original en `finally`.

  Incluye limpieza diaria de huérfanos de más de 24 h. Test `tests/test_procesar_fuentes.py` con PDF ficticio generado y extracción doble: el temporal desaparece incluso si la extracción falla.
- [x] T030b [US2] Límites de recursos en `adaptadores/extraccion.py` (hallazgos de la revisión de seguridad de la entrega 0; el código viene igual del confrontador):
  - DOCX/XLSX: rechazar si la suma de `ZipInfo.file_size` supera un tope o la razón de compresión es extrema, y leer cada parte con `z.open(n).read(tope + 1)`;
  - PDF/imagen: tope de páginas y de píxeles por página antes de `get_pixmap` y del OCR.

  Tests con un ZIP ficticio inflado y un PDF generado que supere el tope de páginas. Topes como settings; los valores se confirman con la notaría [NEEDS CLARIFICATION].

**Checkpoint**: Entrega A completa. Desplegar a la demo (T090) y validar el quickstart de la entrega A.

---

## Phase 6: User Story 7 — Revisar un documento con las reglas del criterio (P2) · Entrega B

**Goal**: reglas por criterio y «Revisar minuta» con hallazgos que muestran cita literal, regla, criterio, severidad y sustento.

**Independent Test**: el caso 9 (precio impreciso) da un hallazgo de severidad alta con cláusula literal y sustento legal; los casos 1 a 13 detectan al menos 13 de 13 (SC-008).

- [x] T031 [P] [US7] Tests en `tests/test_citas.py` (deben fallar) para `validar_hallazgos(json, documento, reglas_ids, fragmentos_ids)`:
  - descarta la cita que no aparece literal (comparación sin espacios ni mayúsculas);
  - descarta la regla no enviada;
  - filtra el sustento no enviado;
  - un JSON mal formado da una lista vacía con error registrado.
- [x] T032 [P] [US7] Test `tests/test_reglas.py` (debe fallar):
  - `reglas_para(usuario, criterio)` devuelve solo las reglas activas del criterio elegido (FR-030, aclarado 2026-12-15);
  - `crear_compuesto(admin, nombre, reglas_ids, usuarios)` copia las reglas personales con `copiada_de`, crea las membresías y rechaza a quien no es administrador o reglas que no son personales (FR-034);
  - editar crea una fila nueva con `reemplaza` y desactiva la anterior (FR-032);
  - solo el responsable del área, el admin (Institucional y compuestos) o el dueño (Personal) editan.
- [x] T033 [US7] Modelos `Regla` (con `copiada_de`), `Revision` y `Hallazgo`, y `Area.tipo` (`area`/`compuesto`) en `agente/models.py` y su migración:
  - `severidad` alta/media/baja;
  - `tipos_documento` y `normas` en JSON;
  - `origen` regla/detector.
- [x] T034 [US7] Implementar `validar_hallazgos` en `agente/citas.py` y `reglas_para` y la edición versionada en `agente/services.py` hasta que T031 y T032 pasen.
- [x] T035 [US7] Escribir `agente/revision.md` (fuera de `prompt/`, que va entero al chat): aplicar cada regla y devolver JSON `[{regla, cita, explicacion, sustento:[F#]}]`. Sin hallazgos si el documento cumple.
- [x] T036 [US7] `revisar(usuario, criterio, documento)` en `agente/services.py`:
  1. por regla, busca fragmentos de normas (referencias más e5);
  2. llama a `consultar`;
  3. valida con `validar_hallazgos`;
  4. ~~añade las señales de `cotejo.py` como origen «detector»~~ (pendiente: el modelo ya recibe el cotejo en el chat; falta decidir con la notaría la severidad de cada señal);
  5. guarda `Revision` con los ids de las reglas, sin el documento.

  Test con dobles.
- [x] T037 [US7] Comando `agente/management/commands/cargar_reglas_iniciales.py`: cada ítem numerado de `agente/actos/*.md` se vuelve una `Regla` de Organización. Es idempotente. Test con un `.md` ficticio.
- [x] T038 [US7] Rutas e interfaz:
  - `POST /agente/revisar/`;
  - `/agente/reglas/` con listado y formulario crispy;
  - botón «Revisar con reglas» en el chat;
  - hallazgos como tarjetas (severidad, cita, regla, criterio, sustento enlazado, explicación).

  Archivos: `agente/views.py`, `templates/agente/reglas.html`, `templates/agente/consulta.html` y `static/js/agente.js`.
- [ ] T039 [US7] Medición: script `scripts/evaluar_revision.py` que recorre `casos-estudio-ficticios/` (fuera del repo) y reporta detectados y descartados por cita inexistente. Registrar el resultado en `docs/mediciones.md`.

- [x] T038a [US7] En la interfaz, «Organización» pasa a llamarse «Institucional» (el valor `org` no cambia). Criterios en `criterios_de` con su tipo: Institucional, áreas, compuestos y Personal.
- [x] T038b [US7] Pantalla `/agente/criterios/` (FR-035): una tarjeta por criterio visible con icono, tipo, nombre, descripción, cantidad de documentos y hasta 4 reglas de ejemplo, y accesos a Biblioteca y Reglas. Test de que no muestra criterios ajenos.
- [x] T038c [US7] Página de administrador `/agente/criterios/compuesto/nuevo/` (FR-034): nombre, usuarios que lo usan y reglas personales agrupadas por usuario; usa `crear_compuesto`. Test de que un no administrador recibe 403.

**Checkpoint**: Entrega B. Desplegar a la demo.

---

## Phase 7: User Story 4 — Historial de conversaciones (P2) · Entrega C

**Goal**: conversaciones guardadas por usuario, que se pueden retomar, renombrar y borrar; se conservan hasta que el usuario las borre.

**Independent Test**: preguntar, cerrar sesión, volver y retomar; al borrar desaparece también de los enlaces.

- [x] T040 [P] [US4] Test `tests/test_conversaciones.py` (debe fallar):
  - solo el dueño lista, abre, renombra y borra;
  - borrar elimina mensajes y enlaces (CASCADE);
  - `preguntar` con `conversacion` añade mensajes a esa conversación y conserva su criterio.
- [x] T041 [US4] Modelos `Conversacion` y `Mensaje` (`citas` JSON `[{n, fragmento_id, titulo, ubicacion}]`) con su migración. `responder` guarda pregunta y respuesta.
- [x] T042 [US4] Rutas `/agente/conversaciones/<id>/`, `/renombrar/` y `/borrar/`, y barra lateral de historial en `templates/agente/consulta.html` y `static/js/agente.js`.

---

## Phase 8: User Story 3 — Compartir una respuesta (P2) · Entrega C

**Goal**: enlace público, sin vencimiento y revocable, con una copia fija y sin acceso a fuentes privadas.

**Independent Test**: el enlace abre sin sesión y lleva `noindex`; tras revocarlo da 410.

- [ ] T043 [P] [US3] Test `tests/test_compartir.py` (debe fallar):
  - sin `confirmo_aviso` no crea el enlace;
  - el token mide 43 caracteres y es único;
  - la vista pública sin sesión muestra la copia y la cabecera `X-Robots-Tag: noindex`;
  - la copia no cambia si la conversación sigue;
  - revocado o borrado da 410;
  - desde la copia, `fragmento/<id>` da 404 sin permiso;
  - solo el autor revoca.
- [ ] T044 [US3] Modelo `EnlaceCompartido` (`token` único, `copia` JSON, `revocado_el`) con su migración, y en `agente/services.py` las funciones `compartir` y `revocar`.
- [ ] T045 [US3] Vista pública `GET /agente/c/<token>/` (única sin login, constitución VI) con `templates/agente/compartido.html` (`<meta name="robots" content="noindex">`), más `POST .../compartir/` y `.../revocar/` y el botón «Compartir» con aviso en el chat.

**Checkpoint**: Entrega C. Desplegar a la demo.

---

## Phase 9: User Story 5 — Curar el banco (P3) · Entrega D

- [ ] T046 [P] [US5] Test `tests/test_curacion.py` (debe fallar):
  - solo el responsable del área o el admin marcan revisado o retirado;
  - una fuente retirada no aparece en `responder` ni en `revisar`, pero se conserva;
  - cualquier usuario con acceso reporta.
- [ ] T047 [US5] Modelo `Reporte` con su migración y rutas `/agente/biblioteca/<id>/revisado/`, `/retirar/` y `/reportar/`, con confirmación antes de retirar (principio VIII).
- [ ] T048 [US5] `responder` prefiere las fuentes revisadas a igual puntuación (FR-015) y la cita muestra la marca «revisado».
- [ ] T049 [P] [US5] Exportar (FR-021):
  - `@media print` en `static/css/erp.css` para la conversación (PDF desde el navegador);
  - Word con un `.docx` mínimo (párrafos) en `agente/services.py`, si el escritor del confrontador alcanza. Si no, registrar el pendiente en `docs/roadmap.md`.

---

## Phase 9b: User Story 8 — Análisis profundo (P2)

- [x] T080 [P] [US8] Test `tests/test_analisis_profundo.py` (debe fallar): dos llamadas con el modelo del modo, solo se guarda la respuesta final, citas validadas, temporal borrado al terminar, fallar y cancelar, uno por usuario, ajeno = 404, reinicio y borrador con aviso.
- [x] T081 [US8] Modelo `Analisis` y columnas `modelo` y `profundo` en `ConsultaAgente`, con su migración (FR-041).
- [x] T082 [US8] `agente/services.py`: `analizar` (dos pasos), `pedir_analisis`, `ejecutar_analisis` y `cancelar_analisis`; `agente/profundo.md` con las instrucciones del modo. El worker `procesar_fuentes` los atiende antes que las fuentes.
- [x] T083 [US8] Rutas `/agente/analisis/<id>/` y `/cancelar/`, opción junto al botón de enviar y franja de avance en el chat.
- [ ] T084 [US8] Medir el modo con los casos ficticios 1 a 13 y las preguntas de la abogada (T093) antes de cambiar de modelo.
  - 2026-12-24, casos 1 a 13 con GLM-5, una corrida: el defecto principal sale en los 10 casos que tienen uno, en modo rápido y profundo; el 1 no inventa cargas y el 7 pregunta el acto. Con `reasoning_effort: high` el modo profundo además quita una observación falsa (caso 5) y ve que la minuta contradice la partida (caso 10); tarda de 21 a 104 s y cuesta unos 0.03 USD. Sin esa opción GLM-5 no razona. Faltan las preguntas de la abogada.
- [x] T085 [US1] FR-042 y FR-043: `citas.quitar_enlaces`, `sin_internet.md`/`con_internet.md` y `persona_juridica.md` (lo activa `cotejo.PERSONA_JURIDICA`). Medido con GLM-5: enlaces inventados en 4 de 7 preguntas de norma antes y en ninguna después; el caso 11 pide la partida de la sociedad en 0 de 6 antes y 4 de 4 después; los casos 1 a 13 conservan su defecto principal en ambos modos. Abierto: en modo rápido a veces nombra de memoria el número de una ley.

---

## Phase 10: Polish & cross-cutting

- [ ] T090 Desplegar la demo desde este repo:
  1. preparar la EC2 `demo-agente` (PostgreSQL, `/etc/mago/agente.env` con las claves de `.env.example`, incluida la marca `ERP_NOMBRE` y `ERP_ICONO` con el PNG en `static/marca/`, servicios `erp` y worker);
  2. copiar los modelos OCR y e5 por S3 con SHA-256;
  3. ejecutar `cargar_normas` (en CPU tarda ~1 h la primera vez: ~10,800 vectores e5; luego es idempotente y solo recalcula las normas que cambian);
  4. redirigir el túnel `demo-agente.magosystems.com`.

  Se repite al cerrar cada entrega.
- [x] T091 [P] Activar SonarQube Cloud (proyecto privado) en `.github/workflows/ci.yml` y `sonar-project.properties`, y proteger `main` (constitución VII).
- [ ] T092 [P] Actualizar `docs/roadmap.md` y `README.md` al cerrar cada entrega.
- [ ] T093 Set de 50 preguntas validadas por la abogada (fuera del repo) y medición de SC-001 y SC-007. Si SC-001 queda por debajo del 85 %, añadir búsqueda de texto completo de PostgreSQL (research R3).
- [ ] T094 Ejecutar `quickstart.md` completo y `/speckit-analyze`.

---

## Dependencies & Execution Order

- **Setup (T001–T012)** → **Foundational (T013–T018)** → historias.
- **US6 (T019–T021)** antes de **US1 (T022–T027)**: el MVP responde con normas.
- **US2 (T028–T030)** solo depende de Foundational y se puede hacer en paralelo con US1.
- **US7 (T031–T039)** depende de US6 (sustento) y reutiliza `citas.py` (US1).
- **US4 (T040–T042)** depende de US1. **US3 (T043–T045)** depende de US4.
- **US5 (T046–T049)** depende de US2.
- **T090** se repite al cerrar cada entrega (0, A, B, C, D).

## Parallel Example

```text
Entrega 0: T002, T003, T004, T005, T006, T007, T009, T010 y T011 en paralelo, tras T001.
Foundational: T013 y T014 (tests) en paralelo.
Entrega A: T019 (normas) y T022 (citas) y T028 (subida) en paralelo.
```

## Implementation Strategy

1. **Entrega 0** (T001–T012): el agente actual corre desde el repo nuevo.
2. **MVP = Entrega A** (Foundational + US6 + US1 + US2): validar en la demo con la notaría.
3. Entregas **B** (US7), **C** (US4 + US3) y **D** (US5), cada una desplegada y validada antes de la siguiente.
