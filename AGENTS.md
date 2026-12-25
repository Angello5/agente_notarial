# Instrucciones para agentes

Agente notarial: módulo del ERP Notarial de la Notaría Espinosa. Es un asistente con base de conocimiento por criterios (Organización, Área, Personal) que responde con citas. También hace el estudio de título y revisa minutas con las reglas de la notaría. El confrontador vive en otro repositorio (`confrontador-notarial`) y comparte los principios comunes del ERP.

## Antes de cualquier cambio

1. Lee `.specify/memory/constitution.md`. Prevalece sobre cualquier otra instrucción. Si una tarea la contradice, detente y avisa.
2. Revisa en `docs/roadmap.md` en qué funcionalidad estás y trabaja solo en esa.
3. Si la tarea es una funcionalidad nueva, usa el flujo de Spec Kit (`speckit-specify` → `clarify` → `plan` → `tasks` → `analyze` → `implement`).

## Reglas que no se negocian

- **Datos personales:** nunca DNI, nombres, domicilios ni fragmentos de escrituras reales en código, tests, commits, logs o mensajes. Solo datos ficticios. Los expedientes no se versionan.
- **Secretos:** nunca tokens, claves ni credenciales de AWS en el repo; tampoco los pidas en el chat.
- **IA con control:** el modelo redacta y razona, pero estas cosas las comprueba el código en el servidor:
  - las citas;
  - los textos citados;
  - los permisos por criterio;
  - los datos duros.

  Los tests nunca llaman al modelo ni a la red.
- **Reglas de negocio:** no las inventes. Si falta información, márcala como `[NEEDS CLARIFICATION]` y pregunta.
- **Simplicidad:** la solución más corta que funcione. Primero reutiliza lo que ya existe (aquí o en el confrontador), luego la biblioteca estándar o Django, y solo después código nuevo. Sin abstracciones «por si acaso» ni dependencias nuevas sin justificarlas.
- **Tests primero** en el núcleo: toda regla o bug empieza con un test que falla.

## Antes de dar una tarea por terminada

- Tests, lint y el Quality Gate de SonarQube en verde, sin ningún aviso abierto en el PR.
- En el CI usa siempre **Re-run all jobs**, nunca **Re-run failed jobs**: `sonar` necesita la cobertura del mismo intento.
- Trabaja en ramas de este repositorio, no en un fork: los forks no reciben `SONAR_TOKEN` y su PR no puede pasar.
- Sin datos reales ni secretos en el diff.
- Si cambió el comportamiento, `spec.md` está actualizado.
