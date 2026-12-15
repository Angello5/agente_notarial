# Quickstart: validar la base de conocimiento de punta a punta

## Requisitos

- Python 3.13, PostgreSQL 17 y `pip install --require-hashes -r requirements.txt`.
- Modelos e5 verificados: `python manage.py verificar_modelos` (OCR y e5 contra su SHA-256).
- Release v0.3.0 de leyes-pe: `leyes-pe-articulos.jsonl` y su hash de `SHA256SUMS.txt`.
- `AGENTE_ACTIVO=1`, `AGENTE_PROVEEDOR=bedrock`, `AGENTE_BEDROCK_MODELO=zai.glm-5` y credenciales AWS fuera del repo.
- Solo datos ficticios (casos 1 a 13 de `casos-estudio-ficticios/`).

## Entrega A

1. `python manage.py migrate`
2. `python manage.py cargar_normas <ruta>/leyes-pe-articulos.jsonl --sha256 <hash> --etiqueta "leyes-pe v0.3.0"` → informa unos 10,826 artículos nacionales más los verificados de F75. Repetirlo no cambia nada (0 nuevos, 0 modificados).
3. En `/admin`, crear las áreas Legal y Transferencias vehiculares y dos usuarios ficticios en áreas distintas.
4. Arrancar el worker: `python manage.py procesar_fuentes --continuo`.
5. **US6/US1.** En Organización, preguntar «¿quién debe intervenir para vender un bien social?».
   - Esperado: la respuesta cita el art. 315 del Código Civil y la cita abre el texto, sin el epígrafe del artículo siguiente.
6. **FR-013.** Preguntar algo sin respaldo, por ejemplo una receta.
   - Esperado: «no lo encuentro en este criterio» y ninguna cita.
7. **US2.** Subir el checklist ficticio al área Legal (usuario A).
   - Esperado: en menos de 2 minutos aparece como «lista», y el original no queda en el directorio temporal.
   - Esperado: el usuario B, de Vehicular, no lo ve ni lo cita.
8. **Escaneo.** Subir `caso12-partida-escaneada-sunarp/partida.pdf`.
   - Esperado: las páginas 2 a 6 se leen con OCR.

## Entrega B

1. `python manage.py cargar_reglas_iniciales` → crea reglas de Organización a partir de `actos/compraventa.md`.
2. Revisar la minuta del caso 9 (precio impreciso).
   - Esperado: un hallazgo de severidad alta con la cláusula literal, la regla y el sustento legal enlazado.
3. Correr los casos 1 a 13 (SC-008).
   - Esperado: al menos los 13 defectos que detectó F75 y ningún hallazgo con cita inexistente.
4. Editar una regla y revisar de nuevo.
   - Esperado: la revisión anterior conserva sus reglas originales.

## Entrega C

1. Cerrar sesión y volver.
   - Esperado: la conversación sigue en la barra lateral.
2. Compartir.
   - Esperado: aparece el aviso; el enlace abre en una ventana privada sin sesión, pero no deja abrir el texto de fuentes privadas.
   - Esperado: la respuesta incluye la cabecera `X-Robots-Tag: noindex`.
3. Revocar el enlace.
   - Esperado: el enlace devuelve 410.

## Tests automáticos

```bash
python -m pytest tests/test_conocimiento_*.py -q
python -m ruff check . && python -m ruff format --check .
```

**Tests mínimos que deben fallar antes de implementar:**

- `q_criterio`: aislamiento entre áreas y espacios personales (SC-002).
- `citas.py`: marcadores inexistentes eliminados; un hallazgo con cita que no está en el documento se descarta.
- `normas.py`: epígrafe pegado eliminado (art. 1 de la Constitución, art. 315 del Código Civil) y diferencias nuevo, modificado y derogado.
- `busqueda.py`: «art. 315 del Código Civil» devuelve ese artículo primero; los derogados se excluyen por defecto.
