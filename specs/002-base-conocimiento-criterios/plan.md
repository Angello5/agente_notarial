# Implementation Plan: Base de conocimiento por criterios

**Branch**: `002-base-conocimiento-criterios` (repo `agente_notarial`) | **Date**: 2026-12-14 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-base-conocimiento-criterios/spec.md`. Referentes: [referentes.md](referentes.md).

**Estado**: aprobado en lo funcional por el usuario el 2026-12-14. Se rehízo la estructura para un repositorio propio (`agente_notarial`); falta la confirmación final antes de escribir código.

## Summary

Proyecto Django propio, módulo del ERP Notarial, con estas piezas:

- **Base de conocimiento por criterio.** Organización, Área y Personal, con normas precargadas y documentos de los usuarios. El chat responde con citas validadas en el servidor (estilo Juztina).
- **Reglas de revisión por criterio.** Se aplican a una minuta y dan hallazgos con cita literal, regla y sustento legal (estilo Minka).
- **Historial y enlaces compartidos.**
- **Estudio de título (spec 001).** Viene del confrontador (rama `feat/f75-agente`).

Enfoque mínimo:

- No se reescribe nada que ya funcione. Se copia del confrontador lo necesario:
  - la app `agente/` de F75;
  - la lectura de documentos con OCR;
  - el adaptador de e5;
  - el inicio de sesión con dos roles;
  - la base visual.
- Búsqueda semántica con e5 y vectores en una columna binaria de PostgreSQL, más referencia directa por número de artículo.
- El modelo de lenguaje es Bedrock (GLM 5 por defecto), por el proveedor que ya existe en F75.

## Technical Context

**Language/Version**: Python 3.13, Django (misma versión LTS que el confrontador)

**Primary Dependencies**: el subconjunto del confrontador que se usa; ninguna dependencia que el ERP no tenga ya.
- Django, `psycopg`, `crispy-bootstrap5`, waitress.
- Lectura: PyMuPDF, RapidOCR y ONNX Runtime.
- Búsqueda: `tokenizers` con `multilingual-e5-small`, verificado por SHA-256 con el manifiesto del confrontador.
- Modelo: `aws` CLI para Bedrock, como F75.

**Storage**: PostgreSQL 17 propio del módulo (base y rol propios), vía ORM, sin extensiones.
- **Sin pgvector por ahora:** con unos 12 mil vectores no hace falta, y en el Windows Server habría que compilarlo (research R1). Es el camino de mejora si el banco crece.

**Testing**: pytest con datos ficticios. El modelo y e5 se sustituyen por dobles.

**Target Platform**:
- demo: la EC2 actual (`demo-agente.magosystems.com`), que pasa a desplegar este repositorio;
- producción: Windows Server de la notaría, como el ERP (IIS + waitress, worker en tarea programada).

**Project Type**: monolito web Django (plantillas + Alpine + `fetch` a endpoints JSON internos).

**Performance Goals**:
- respuesta en menos de 15 s (SC-003);
- documento de 20 páginas indexado en menos de 2 min (SC-004).

**Constraints**:
- los permisos se filtran en SQL antes de buscar (FR-004);
- al modelo solo se envía la pregunta más los fragmentos (FR-027);
- los originales se borran tras leerlos;
- interruptor `AGENTE_ACTIVO`.

**Scale/Scope**:
- hasta 10 usuarios;
- unos 10,500 artículos nacionales de leyes-pe más los documentos de la notaría;
- unos 12 mil vectores × 384 (≈18 MB), por fuerza bruta en milisegundos.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Contra la constitución 1.0.0 de este repositorio (derivada de la del ERP).

| Principio | Estado | Detalle |
|---|---|---|
| I. IA generativa con control | Cumple | Las citas y los textos citados se validan en el servidor; los permisos se aplican antes del modelo; recuperación determinista; temperatura 0; interruptor. |
| II. Núcleo puro | Cumple | `busqueda.py`, `citas.py` y `normas.py` son funciones puras sin Django. |
| III. Tests primero | Cumple | Primero los tests de permisos, citas, textos citados, limpieza de normas y composición de reglas; sin red ni modelo. |
| IV. Privacidad | Cumple | Conserva lo que el principio IV permite (texto del banco, conversaciones, copias compartidas) con supresión; los originales son temporales; hay avisos al subir y al compartir. |
| V. Simplicidad | Cumple | Un proyecto, una app de negocio (`agente`); sin SPA, REST, HTMX, Redis ni frameworks de agentes. |
| VI. Seguridad | Cumple | Única vista sin login: el enlace compartido (excepción prevista). Dos roles; el responsable de área es una marca por área. |
| VII. DevSecOps | Cumple | El CI (lint, tests, pip-audit, gitleaks) va en el primer PR con código; Sonar en el siguiente. |
| VIII. Usabilidad | Cumple | Se reutiliza la interfaz del chat F75. |
| Restricciones | Cumple | PostgreSQL 17 sin extensiones; IIS + waitress en producción. |

**Resultado del gate**: pasa. **Re-check post-diseño**: sin violaciones.

## Project Structure

### Documentation (this feature)

```text
specs/002-base-conocimiento-criterios/
├── spec.md, referentes.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/rutas.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
config/            # settings, urls, wsgi (copiados y recortados del confrontador)
accounts/          # login, cambio de contraseña obligatorio, dos roles (copiado)
adaptadores/
├── extraccion.py         # lectura PDF/Word/imagen + OCR (copiado, con el arreglo de páginas escaneadas)
└── modelos_sentido.py    # solo la carga de e5 y embeber (recortado) + su manifiesto .toml
agente/            # app de F75 (copiada) + lo nuevo:
├── models.py            # Area, Membresia, Fuente, Fragmento, Conversacion, Mensaje,
│                        #   EnlaceCompartido, Regla, Revision, Hallazgo, Reporte
├── busqueda.py          # NUEVO, puro: ranking por coseno, «art. N del Código X», vigencia
├── citas.py             # NUEVO, puro: valida [F#] y la cita literal de cada hallazgo
├── normas.py            # NUEVO, puro: JSONL leyes-pe + normas_peru.md, epígrafes pegados, diferencias
├── cotejo.py, actos/, prompt/   # F75 (copiados) + prompt/conocimiento.md y prompt/revision.md
├── services.py, views.py, urls.py, admin.py
└── management/commands/  # cargar_normas, cargar_reglas_iniciales, procesar_fuentes (worker)
templates/, static/     # base visual del ERP con marca Notaría Espinosa (copiada)
scripts/postgresql/crear_base.sql, scripts/windows/iniciar.ps1   # copiados y adaptados
tests/
.github/workflows/ci.yml  # recortado del confrontador
```

**Structure Decision**: un proyecto Django propio con una sola app de negocio (`agente`). Lo común del ERP se **copia** del confrontador y no se comparte como paquete: con dos repositorios, un paquete común sería una abstracción sin necesidad real (principio V). `ponytail:` si un tercer módulo necesita lo mismo, se extrae un paquete `erp-comun`.

## Entregas (orden de implementación tras aprobar)

| Entrega | Historias | Resultado visible |
|---|---|---|
| **0. Base del repo** | — | Proyecto Django con login, OCR, e5, CI y el agente F75 funcionando igual que hoy en la demo. |
| **A. Demo mínima** | US1, US2, US6 | Elegir criterio, preguntar y recibir una respuesta con citas que abren el artículo. Subir un PDF o escaneo a un área. Normas precargadas. |
| **B. Playbook** | US7 | Reglas por criterio, «Revisar minuta» y hallazgos con cita, regla y sustento. Reglas iniciales desde `actos/compraventa.md`. Se mide con los casos 1 a 13 (SC-008). |
| **C. Historial y compartir** | US4, US3 | Barra lateral de conversaciones; enlace público revocable y sin vencimiento. |
| **D. Curación** | US5, FR-010, FR-021 | Revisado, reportado y retirado; actualización del banco con informe; exportar. |

Cada entrega se despliega en la demo de EC2 antes de pasar a la siguiente.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Código copiado del confrontador (OCR, e5, login, base visual) | El módulo vive en otro repositorio por decisión del usuario. | Paquete común: abstracción con un solo consumidor nuevo; se extrae cuando haya un tercero. |
