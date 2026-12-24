/* Chat del agente. El servidor lee cada adjunto, devuelve su texto y no lo guarda.
   Las preguntas y las respuestas quedan en el historial del usuario (US4). */
(function (raiz) {
  'use strict';
  function escapar(t) {
    return t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function aHtml(texto) {
    let h = escapar(texto);
    h = h.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    h = h.replace(/(^|[\s(])(https?:\/\/[^\s)<]+)/g, '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>');
    h = h.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    h = h.replace(/\[F(\d+)\]/g, '<sup class="cita-marca">$1</sup>');
    h = h.replace(/^\s*[-*] /gm, '• ');
    return h.replace(/\n/g, '<br>');
  }
  function leerJson(id) {
    const nodo = document.getElementById(id);
    return nodo ? JSON.parse(nodo.textContent) : [];
  }
  raiz.agenteChat = function (config) {
    const json = { 'Content-Type': 'application/json' };
    const PASOS = ['en espera', 'paso 1 de 2, estudiando lo recibido', 'paso 2 de 2, revisando la respuesta'];
    const CADA = 3000, FALLOS = 20;  // consulta el avance cada 3 s; se rinde tras un minuto sin red
    return {
      mensajes: [], pregunta: '', documentos: [], leyendo: 0, aviso: '', cargando: false,
      criterio: config.criterio, fuente: null, revision: null,
      // Un análisis profundo a la vez. `hilo` cambia al abrir otra conversación: así se
      // sabe si la respuesta va en la que está en pantalla.
      profundo: false, analisis: null, hilo: 0,
      init() { if (config.analisis) this.seguir(config.analisis, null); },
      get esperaAqui() { return !!this.analisis && !this.analisis.fin && this.analisis.hilo === this.hilo; },
      get ocupado() { return this.cargando || this.esperaAqui; },
      get textoAnalisis() {
        const a = this.analisis;
        if (!a) return '';
        return a.fin || `Análisis profundo: ${PASOS[a.paso] || PASOS[0]}. Al terminar queda en tu historial.`;
      },
      conversaciones: leerJson('agente-conversaciones'), conversacion: null,
      criterios: leerJson('agente-criterios'),
      editando: null, tituloNuevo: '', porBorrar: null, historialAbierto: false, avisoHistorial: '',
      html: aHtml,
      get criterioActual() {
        return this.criterios.find(c => c.valor === this.criterio) || { nombre: 'este criterio', reglas: 0 };
      },
      get notaReglas() {
        const c = this.criterioActual;
        const otras = c.valor === 'org' ? '' : ' Las reglas de Institucional no se suman.';
        if (!c.reglas) return `${c.nombre} aún no tiene reglas de revisión, así que no hay nada que aplicar.${otras}`;
        return `«Revisar» aplicará solo ${c.reglas === 1 ? 'la regla' : `las ${c.reglas} reglas`} de ${c.nombre}.${otras}`;
      },
      urlConversacion(id, accion) { return config.urlConversacion.replace(/0\/$/, `${id}/${accion || ''}`); },
      async retomar(c) {
        if (this.cargando) return;
        this.avisoHistorial = '';
        try {
          const r = await fetch(this.urlConversacion(c.id));
          if (!r.ok) throw new Error();
          const d = await r.json();
          this.mensajes = d.mensajes;
          this.conversacion = d.id;
          this.hilo++;
          this.revision = null;
          this.criterio = d.criterio;
          this.pregunta = ''; this.documentos = []; this.aviso = '';
          this.historialAbierto = false;
          this.bajar();
        } catch (e) {
          this.avisoHistorial = 'No se pudo abrir la conversación.';
        }
      },
      editar(c) { this.editando = c.id; this.tituloNuevo = c.titulo; },
      async renombrar(c) {
        const titulo = this.tituloNuevo.trim();
        if (!titulo) return;
        this.avisoHistorial = '';
        try {
          const r = await fetch(this.urlConversacion(c.id, 'renombrar/'), {
            method: 'POST', headers: { ...json, 'X-CSRFToken': config.csrf() }, body: JSON.stringify({ titulo }),
          });
          if (!r.ok) throw new Error();
          c.titulo = titulo;
          this.editando = null;
        } catch (e) {
          this.avisoHistorial = 'No se pudo renombrar la conversación.';
        }
      },
      pedirBorrar(c) { this.porBorrar = c; this.$refs.borrar.showModal(); },
      async borrar() {
        const c = this.porBorrar;
        this.$refs.borrar.close();
        if (!c) return;
        this.avisoHistorial = '';
        try {
          const r = await fetch(this.urlConversacion(c.id, 'borrar/'), { method: 'POST', headers: { 'X-CSRFToken': config.csrf() } });
          if (!r.ok) throw new Error();
          this.conversaciones = this.conversaciones.filter(x => x.id !== c.id);
          if (this.conversacion === c.id) this.nueva();
        } catch (e) {
          this.avisoHistorial = 'No se pudo borrar la conversación.';
        }
        this.porBorrar = null;
      },
      get total() { return this.documentos.reduce((n, d) => n + d.texto.length, 0); },
      get excede() { return this.total > config.maxContexto; },
      bajar() { this.$nextTick(() => { const c = this.$refs.hilo; c.scrollTop = c.scrollHeight; }); },
      nueva() { if (!this.cargando) { this.hilo++; this.mensajes = []; this.pregunta = ''; this.documentos = []; this.aviso = ''; this.conversacion = null; this.revision = null; } },
      usar(texto) { this.pregunta = texto; this.enviar(); },
      // FR-037: el servidor añade los hallazgos guardados de esa revisión a la pregunta.
      explicar(h, m) {
        this.revision = m.revision;
        this.usar(`Explica el hallazgo de la regla «${h.regla}»: por qué se marcó y qué parte del documento lo sustenta.`);
      },
      quitar(i) { this.documentos.splice(i, 1); },
      async abrir(cita) {
        const r = await fetch(config.urlFragmento.replace(/0\/$/, `${cita.fragmento_id}/`));
        this.fuente = r.ok ? await r.json() : { titulo: cita.titulo, ubicacion: cita.ubicacion, texto: 'No tiene acceso a esta fuente o ya no existe.', revision: '', vigente: true };
        this.$refs.fuente.showModal();
      },
      async adjuntar(evento) {
        const archivos = Array.from(evento.target.files);
        evento.target.value = '';
        this.aviso = '';
        for (const archivo of archivos) {
          if (this.documentos.length + this.leyendo >= config.maximo) { this.aviso = `Máximo ${config.maximo} archivos.`; break; }
          this.leyendo++;
          try {
            const datos = new FormData();
            datos.append('archivo', archivo);
            const r = await fetch(config.urlAdjuntar, { method: 'POST', headers: { 'X-CSRFToken': config.csrf() }, body: datos });
            const d = await r.json().catch(() => ({}));
            if (r.ok) {
              this.documentos.push({ nombre: d.nombre, texto: d.texto, aviso: d.aviso });
              if (d.aviso) this.aviso = `${d.nombre}: ${d.aviso}`;
            }
            else this.aviso = `${archivo.name}: ${d.error || 'no se pudo leer.'}`;
          } catch (e) {
            this.aviso = `${archivo.name}: sin conexión con el servidor.`;
          }
          this.leyendo--;
        }
      },
      async revisar() {
        if (!this.documentos.length || this.ocupado || this.leyendo) return;
        this.mensajes.push({ rol: 'usuario', texto: `Revisar ${this.documentos.map(d => d.nombre).join(', ')} con las reglas del criterio.` });
        this.cargando = true;
        this.bajar();
        try {
          const r = await fetch(config.urlRevisar, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': config.csrf() },
            body: JSON.stringify({ criterio: this.criterio, documentos: this.documentos }),
          });
          const d = await r.json().catch(() => ({}));
          const n = (d.hallazgos || []).length;
          const reglas = `${d.reglas} regla${d.reglas === 1 ? '' : 's'} de ${d.criterio}`;
          this.mensajes.push(r.ok
            ? { rol: 'agente', hallazgos: d.hallazgos, revision: d.revision, texto: n
                ? `${n} hallazgo${n === 1 ? '' : 's'} al aplicar ${reglas}.`
                : `Sin hallazgos: el documento cumple ${reglas}.` }
            : { rol: 'agente', texto: d.error || (r.status === 404 ? 'No tiene acceso a ese criterio.' : 'No se pudo revisar el documento.'), error: true });
        } catch (e) {
          this.mensajes.push({ rol: 'agente', texto: 'Sin conexión con el servidor.', error: true });
        }
        this.cargando = false;
        this.bajar();
      },
      alHistorial(d) {  // la conversación recién usada sube al inicio
        const previa = this.conversaciones.find(c => c.id === d.conversacion);
        this.conversaciones = [previa || { id: d.conversacion, titulo: d.titulo }, ...this.conversaciones.filter(c => c.id !== d.conversacion)];
      },
      recibir(d) {
        this.alHistorial(d);
        this.conversacion = d.conversacion;
        this.mensajes.push({ rol: 'agente', texto: d.respuesta, aviso: d.aviso, citas: d.citas });
      },
      urlAnalisis(accion) { return config.urlAnalisis.replace(/0\/$/, `${this.analisis.id}/${accion || ''}`); },
      async seguir(id, hilo) {
        this.analisis = { id, hilo, paso: 0, fin: '' };
        const vigente = () => this.analisis && this.analisis.id === id && !this.analisis.fin;
        for (let fallos = 0; fallos < FALLOS;) {
          await new Promise(listo => setTimeout(listo, CADA));
          if (!vigente()) return;
          let d;
          try {
            const r = await fetch(this.urlAnalisis());
            if (!r.ok) throw new Error();
            d = await r.json();
            fallos = 0;
          } catch (e) { fallos++; continue; }
          if (!vigente()) return;
          if (d.estado === 'pendiente' || d.estado === 'procesando') { this.analisis.paso = d.paso; continue; }
          this.terminar(d);
          return;
        }
        if (vigente()) this.analisis.fin = 'Sin conexión con el servidor. El análisis sigue: recarga la página para ver cómo va.';
      },
      terminar(d) {
        const aqui = this.esperaAqui;
        if (d.estado === 'lista') {
          if (aqui) { this.analisis = null; this.recibir(d); this.bajar(); return; }
          this.alHistorial(d);
          this.analisis.conversacion = d.conversacion;
          this.analisis.aviso = d.aviso;
          this.analisis.fin = `Análisis profundo listo: «${d.titulo}».`;
          return;
        }
        const error = d.estado === 'cancelado' ? 'Análisis cancelado.' : d.error;
        if (aqui) { this.analisis = null; this.mensajes.push({ rol: 'agente', texto: error, error: true }); this.bajar(); }
        else this.analisis.fin = error;
      },
      async abrirAnalisis() {
        const { conversacion, aviso } = this.analisis;
        await this.retomar({ id: conversacion });
        if (this.conversacion !== conversacion) return;  // no se pudo abrir: el aviso sigue
        this.mensajes[this.mensajes.length - 1].aviso = aviso;
        this.analisis = null;
      },
      async cancelarAnalisis() {
        try {
          const r = await fetch(this.urlAnalisis('cancelar/'), { method: 'POST', headers: { 'X-CSRFToken': config.csrf() } });
          if (!r.ok) throw new Error();
        } catch (e) { return; }  // sigue en curso y la franja lo muestra
        if (this.analisis) this.terminar({ estado: 'cancelado' });
      },
      async enviar() {
        const texto = this.pregunta.trim();
        if (!texto || this.ocupado || this.leyendo) return;
        const historial = this.mensajes.filter(m => !m.error).map(m => ({ rol: m.rol, texto: m.texto }));
        this.mensajes.push({ rol: 'usuario', texto });
        this.pregunta = '';
        this.cargando = true;
        this.bajar();
        try {
          const r = await fetch(config.url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': config.csrf() },
            body: JSON.stringify({ pregunta: texto, criterio: this.criterio, documentos: this.documentos, historial, conversacion: this.conversacion, revision: this.revision, profundo: this.profundo }),
          });
          const d = await r.json().catch(() => ({}));
          if (r.ok && d.analisis) { this.profundo = false; this.seguir(d.analisis, this.hilo); }
          else if (r.ok) this.recibir(d);
          else this.mensajes.push({ rol: 'agente', texto: d.error || (r.status === 404 ? 'No tiene acceso a ese criterio.' : 'No se pudo consultar al agente.'), error: true });
        } catch (e) {
          this.mensajes.push({ rol: 'agente', texto: 'Sin conexión con el servidor.', error: true });
        }
        this.cargando = false;
        this.bajar();
      },
    };
  };
})(window);
