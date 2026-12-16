# Contrato de rutas (interfaz interna, no API pública)

Todo cuelga de `/agente/`. Las vistas exigen login y `AGENTE_ACTIVO`, salvo las marcadas como públicas. Las vistas JSON siguen el patrón de F75: Alpine + `fetch` + CSRF.

`criterio` se envía siempre con uno de estos valores: `org`, `area:<id>` o `personal`. El servidor lo valida con `q_criterio`; un criterio ajeno da 404.

| Método y ruta | Entrega | Entrada | Salida |
|---|---|---|---|
| `GET /agente/` | A | — | Chat con selector de criterio (solo los permitidos) e historial (C) |
| `POST /agente/preguntar/` | A | `pregunta`, `criterio`, `conversacion?`, adjuntos F75 opcionales | `{respuesta, citas:[{n, fragmento_id, titulo, ubicacion}], aviso}`; `respuesta` es texto con marcadores `[F#]` ya validados (la conversación llega en la entrega C) |
| `GET /agente/fragmento/<id>/` | A | — | `{titulo, ubicacion, texto, url_oficial, vigente, revision}`; 404 si no hay permiso |
| `GET /agente/biblioteca/?criterio=` | A | — | Lista de fuentes del criterio con estado, autor, fecha y revisión |
| `POST /agente/biblioteca/subir/` | A | `archivo`, `criterio`, `tipo`, `confirmo_aviso` (FR-025) | Redirige a la biblioteca; la fuente queda pendiente |
| `GET /agente/biblioteca/<id>/estado/` | A | — | `{estado, lectura_deficiente}` |
| `POST /agente/revisar/` | B | `criterio`, documento adjunto (temporal) | `{revision, hallazgos:[{severidad, regla, criterio, cita, explicacion, sustento}]}` |
| `GET/POST /agente/reglas/?criterio=` | B | Formulario de regla | Lista y edición; solo responsables, admin o el dueño |
| `GET /agente/conversaciones/<id>/` | C | — | Mensajes de la conversación del propio usuario |
| `POST /agente/conversaciones/<id>/renombrar/` y `/borrar/` | C | `titulo` | 204 |
| `POST /agente/conversaciones/<id>/compartir/` | C | `confirmo_aviso` (FR-020) | `{url}` |
| `POST /agente/compartido/<token>/revocar/` | C | — | 204; solo el autor |
| `GET /agente/c/<token>/` | C | — | **Pública**, sin login. Copia fija con `noindex`; 410 si está revocada o borrada |
| `POST /agente/biblioteca/<id>/revisado/`, `/retirar/`, `/reportar/` | D | `motivo` (reportar) | Redirige |

## Comandos de gestión

| Comando | Entrega | Efecto |
|---|---|---|
| `cargar_normas <jsonl> --sha256 <hash>` | A | Verifica el hash, carga las normas nacionales más `normas_peru.md`, calcula vectores e informa cuántos artículos son nuevos, modificados y derogados |
| `cargar_reglas_iniciales` | B | `agente/actos/*.md` → reglas de Organización (idempotente) |
| `procesar_fuentes --continuo` | A | Worker: lee e indexa las fuentes pendientes y borra los originales |
