# Referentes: cómo obtienen y guardan la información

Insumo para `/speckit-plan`. Fuentes públicas revisadas el 2026-12-14. **[A]** = afirmado por la fuente, **[I]** = inferido.

## leyes-pe (código abierto MIT, revisado en su repositorio)

**Obtención** (`py/fetch_spij.py`)
- Backend público del SPIJ: `https://spijwsii.minjus.gob.pe/spij-ext-back`.
  - `POST /authenticate` con la credencial de invitado que usa la web pública del SPIJ. Devuelve un token Bearer.
  - `GET /api/detallenorma/{spij_id}` devuelve un JSON con `textoCompleto` (HTML consolidado), `dispositivoLegal`, `fechaPublicacion` y `ruta`.
- El catálogo de normas es manual: `catalog/pilot.json` contiene 85 normas con su `spij_id` (p. ej. Código Civil = `H682684`). No descubren normas automáticamente.
- Guardan el JSON crudo sin tocar y un manifiesto con el SHA-256 de cada descarga y la fecha. Así cada corte es reproducible y se detecta cuándo cambió una norma.
- Descargan en paralelo con 6 hilos.

**Transformación** (`py/parse_spij.py`, sin dependencias, `html.parser`)
- Las convenciones del HTML del SPIJ que hay que resolver:
  - El texto en cursiva es la redacción anterior; va justo antes de `(*) Artículo modificado por…`.
  - Las notas editoriales (`(*)`, `CONCORDANCIAS:`, `JURISPRUDENCIA`) se separan del texto legal, pero se leen para detectar derogaciones.
  - En los decretos que aprueban un Código o un TUO, el envoltorio promulgatorio se separa del cuerpo.
  - Las Disposiciones Complementarias Modificatorias citan artículos de otras leyes; esos artículos no deben mezclarse con los de la norma.
- Resultado: un registro por artículo con estos campos:
  `{law_id, art, heading, text, status (inForce/repealed), spij_id, spij_url, rama, titulo}`.

**Relaciones** (`py/extract_refs.py`)
- Extraen con expresiones regulares las remisiones «artículo N de la Ley X» y las resuelven contra el catálogo.
- Generan un grafo de 2,817 referencias que distingue si la norma citada está vigente o derogada.

**Congreso:** `https://api.congreso.gob.pe/spley-portal-service` (proyectos de ley).

**Defecto conocido:** algunos artículos traen pegado al final el epígrafe del artículo siguiente. Hay que limpiarlo al importar.

## Juztina (juztina.ai, Kontrata Legaltech S.A.C.)

| Tema | Qué publican |
|---|---|
| Fuentes | [A] Solo oficiales: TC, Poder Judicial, Corte Suprema, Tribunal Registral (SUNARP), Congreso, SUNAT, Tribunal Fiscal, SERVIR. Se actualizan a diario. ([fuentes](https://juztina.ai/pe/es/fuentes), [seguridad](https://juztina.ai/pe/es/security)) |
| Cómo las obtienen | **No publicado** (no dicen si es scraping o convenios). |
| Búsqueda | [A] RAG con «similitud semántica»; «no buscamos en internet, buscamos en nuestros servidores» ([Gestión](https://gestion.pe/economia/empresas/juztina-la-legaltech-que-redisena-el-derecho-y-trabajo-de-abogados-con-ia-el-primer-unicornio-peruano-noticia/)) |
| Infraestructura | [A] AWS (procesamiento y *data lake*), Supabase (autenticación y BD), Azure (APIs y orquestación), Vercel (frontend). [I] Supabase es PostgreSQL, así que probablemente usan pgvector; Azure sugiere Azure OpenAI. |
| Modelos | [A] APIs de LLM «aisladas, sin entrenamiento con datos de usuarios»; no nombran proveedor. |
| Documentos propios | [A] Permiten adjuntar documentos; se usan solo para la respuesta pedida. Tienen «repositorios por proyecto» y «entornos aislados por usuario». |
| Compartir | **No publicado.** |
| Retención y ubicación | **No publicado.** La política de privacidad es genérica. |

## Minka AI (useminka.com, MINKA AI S.A.C., Lima)

Producto: revisión de contratos y minutas notariales siguiendo un **Playbook**, que es el manual de criterios del despacho. **No es un chat sobre una base de documentos.**

| Tema | Qué publican |
|---|---|
| Criterio | [A] El Playbook guarda reglas, límites, excepciones y prioridades, y se define una sola vez. Cada regla lleva prioridad (alta/media/baja) y nivel de revisión (estricta/moderada/flexible). |
| Niveles | [A] El plan Essential tiene «criterio personal y reglas propias». El plan Professional agrega «criterio institucional y compuesto», «Playbooks y reglas del equipo» y «colaboración y auditoría». El plan Firma agrega «gobernanza y roles avanzados». [I] «Compuesto» sería la combinación del criterio institucional con el personal. |
| Salida | [A] Hallazgos con severidad. Cada observación trae el texto exacto del contrato, la regla aplicada y la justificación. Además entrega un reporte base para que el equipo lo revise y lo firme. |
| Flujo | [A] Contexto → Criterio → Análisis → Hallazgos → Decisión → Entregables. |
| Alta | [A] Convierten con el cliente sus checklists y lineamientos existentes en un Playbook. |
| Almacenamiento | [A] Repositorio con historial. Almacenamiento compartido por organización (5, 25 o 100 GB según el plan). Cifrado «en tránsito y en reposo cuando corresponda». Registro de quién hizo cada acción. |
| Cobro | [A] Créditos por revisión según la cantidad de páginas: 1 crédito hasta 10 páginas, 15 créditos hasta 400. Guardar documentos no consume créditos. |
| Proveedores, servidores, retención | **No publicado**: los proveedores aparecen solo como «nube y modelos de IA», la región solo es negociable en Enterprise y la conservación se fija «según el acuerdo». [A] No entrenan con los contratos. |

Fuentes: [useminka.com](https://useminka.com/), [privacidad](https://useminka.com/privacidad), [términos](https://useminka.com/terminos).

**Base legal (video público `useminka.com/videos/minka-demo.mp4`, 0:45–0:58)**
- [A] Panel «Sustento legal consultado: 12,480 normas, decretos y precedentes». Lista estas fuentes:
  - Código Civil;
  - Ley General de Sociedades;
  - D. Leg. 1071 (arbitraje);
  - jurisprudencia registral;
  - precedentes vinculantes;
  - ley de arrendamiento.
- [A] Cada hallazgo muestra cuatro cosas:
  - la cláusula citada textualmente;
  - «Por qué lo marcó»;
  - el «Sustento legal», con artículos enlazados (p. ej. «Art. 1697 Código Civil ↗»);
  - la regla del Playbook que lo disparó (p. ej. «Salida injustificada → penalidad rescisoria desproporcionada»).
- [A] Panel «Criterio aplicado» con el nombre del estudio, «Institucional», «v2.1» y «34 reglas». Los criterios están **versionados**.
- **No publicado:** de dónde sacan esa base ni cómo la actualizan.
  - [I] Esas normas solo existen públicamente en el SPIJ y El Peruano.
  - [I] La jurisprudencia registral y los precedentes del Tribunal Registral salen de SUNARP.
  - [I] La cifra (≈12 mil) es del orden del dataset de leyes-pe (11,029 artículos), sumado a los precedentes.
  - Es una pieza de marketing: las cifras pueden ser ilustrativas.

**Hallazgo clave:** en Minka, el «criterio» es un conjunto de **reglas** que se aplican a un documento. No es un repositorio de conocimiento. Juztina, en cambio, es **conocimiento** consultado por chat. El pedido del cliente mezcla ambos. Los `actos/*.md` y `cotejo.py` del agente F75 ya son un Playbook rudimentario.

## Qué aplicar a esta funcionalidad

1. **Normas:** usar el mismo camino que leyes-pe (API pública del SPIJ, JSON crudo, SHA-256 en un manifiesto, un registro por artículo) para agregar lo que falta. Pendiente: buscar el `spij_id` de cada norma.
   - Ley 28194;
   - Reglamento General de los Registros Públicos;
   - Ley 26662;
   - Ley 27693.
2. **Unidad de recuperación = artículo**, con `status` y `spij_url` para que la cita enlace a la fuente oficial. Coincide con FR de citas.
3. **Grafo de remisiones:** al citar un artículo, traer también los artículos a los que remite (reutilizar el enfoque de `extract_refs.py`).
4. **Almacenamiento:** PostgreSQL + vectores, que es la misma decisión de fondo que Juztina (Supabase). Confirma el plan de pgvector y de una sola BD para la demo y para on-premise.
5. **Fuente siguiente de mayor valor para la notaría:** los precedentes del Tribunal Registral, que Juztina sí incluye.
6. **Criterio = documentos + reglas** (pendiente de confirmar con el cliente). Cada criterio (Organización, Área o Personal) tendría:
   - documentos, consultados por chat con citas, como en Juztina;
   - reglas de revisión con prioridad, como en Minka.

   Al revisar una minuta se aplican las reglas compuestas (organización + área + personal). Los hallazgos citan el texto exacto, la regla aplicada y la norma.
7. **Diferenciadores frente a Juztina:**
   - criterios Organización, Área y Personal (Juztina solo ofrece proyectos por usuario);
   - compartir respuestas (no publicado en Juztina);
   - despliegue on-premise.
