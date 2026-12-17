# Agente notarial

Módulo del ERP Notarial de la Notaría Espinosa. Ofrece:

- **Base de conocimiento por criterios.** Los criterios son Organización, Área y Personal. Incluye normas peruanas precargadas y los documentos que sube la notaría. El chat responde citando cada fuente.
- **Revisión de minutas.** Aplica las reglas que la notaría escribe para cada criterio. Cada hallazgo trae la cláusula literal, la regla aplicada y el artículo que lo sustenta.
- **Estudio de título.** Usa los documentos del cliente y un cotejo determinista.
- **Historial y respuestas compartibles** mediante un enlace.

| Dónde | Estado |
|---|---|
| Demo | AWS (`demo-agente.magosystems.com`) |
| Producción | on-premise, en el servidor de la notaría |

## Ejecutar en local

Copiar `.env.example` a `.env`, completar la base, la marca (`ERP_NOMBRE`, `ERP_ICONO` con el PNG en `static/marca/`) y el perfil de AWS, y ejecutar `scripts/local/servidor.sh`.

## Dentro del ERP (confrontador)

En el ERP, la app `agente/` se instala dentro del confrontador, que es la aplicación principal, con un solo ingreso y el grupo «Agente» en su menú. La app es autocontenida:

- sus plantillas, `agente.css`, `agente.js` y sus íconos;
- sus ajustes en `agente/ajustes.py`;
- el menú en `agente/_menu.html`, más el context processor `agente.contexto.menu`.

El confrontador la activa con `ERP_MODULO_AGENTE=1` y la carpeta `agente/` en su raíz. Su README explica el detalle.

Este repo conserva su propio proyecto Django para desarrollar y probar el módulo solo.

## Ver las consultas

- **Quién consultó y cuándo:** Agente › Registro (solo administradores). Sin contenido.
- **Qué se preguntó y qué respondió el modelo:** registro de invocaciones de Bedrock
  (constitución, principio IV), en la consola de AWS › CloudWatch › Log groups ›
  `/mago/bedrock-invocaciones` (us-east-2). Las consultas de más de 100 KB quedan en el
  bucket `mago-bedrock-registro-<cuenta>`, en `grandes/`. Las dos copias se borran a
  los 30 días.

## Documentación

- Principios: [`.specify/memory/constitution.md`](.specify/memory/constitution.md), derivados de la constitución del ERP.
- Funcionalidades: [`docs/roadmap.md`](docs/roadmap.md) y `specs/`.
- Instrucciones para agentes de código: [`AGENTS.md`](AGENTS.md).

## Origen

El estudio de título (spec 001) se desarrolló como F75 en el repositorio del confrontador, en la rama `feat/f75-agente` (PR #146, borrador). Se trae a este repositorio como primera tarea de la spec 002.
