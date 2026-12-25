import hashlib
import json
import time
import uuid
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from adaptadores import extraccion

from .models import (
    Analisis,
    Area,
    ConsultaAgente,
    Conversacion,
    Fragmento,
    Fuente,
    Regla,
    Revision,
)
from .services import (
    LARGO_TITULO,
    AgenteError,
    auditar,
    bloque_fragmentos,
    bloque_hallazgos,
    buscar,
    cancelar_analisis,
    consultar,
    crear_compuesto,
    criterios_de,
    desactivar_regla,
    destino,
    es_administrador,
    guardar_regla,
    guardar_turno,
    pedir_analisis,
    puede_editar_reglas,
    leer_adjunto,
    q_visible,
    validar_archivo,
)
from .services import revisar as services_revisar

ROLES = ("Administrador", "Usuario")


def _requiere_rol(request):
    if (
        not request.user.is_authenticated
        or not request.user.groups.filter(name__in=ROLES).exists()
    ):
        raise PermissionDenied


def _navegacion_contexto(request):
    grupos = request.user.groups
    return {
        "es_administrador": es_administrador(request.user),
        "es_usuario": grupos.filter(name="Usuario").exists(),
    }


MAX_PREGUNTA = 20_000  # también se pega aquí texto del cliente
MAX_TURNOS = 6  # mensajes previos que se envían al modelo en cada pregunta
MAX_HISTORIAL = 100  # conversaciones en la barra lateral
MAX_ADJUNTOS = 8


def _habilitado(request):
    if not settings.AGENTE_ACTIVO:
        raise Http404
    _requiere_rol(request)


def _historial(crudo):
    return [
        (t["rol"], t["texto"][:20_000])
        for t in (crudo if isinstance(crudo, list) else [])[-MAX_TURNOS:]
        if isinstance(t, dict)
        and t.get("rol") in ("usuario", "agente")
        and isinstance(t.get("texto"), str)
    ]


def _limpio(texto):
    """Sin lo que PostgreSQL no puede guardar: nulos y medios caracteres Unicode."""
    return texto.replace("\0", "").encode("utf-8", "ignore").decode("utf-8")


def _documentos(crudo):
    return [
        {
            "nombre": _limpio(str(d.get("nombre", "documento")))[:120],
            "texto": _limpio(d["texto"]),
            "aviso": _limpio(str(d.get("aviso", "")))[:300],
        }
        for d in (crudo if isinstance(crudo, list) else [])[:MAX_ADJUNTOS]
        if isinstance(d, dict) and isinstance(d.get("texto"), str)
    ]


@login_required
@require_GET
def consulta(request):
    _habilitado(request)
    criterios = criterios_de(request.user)
    inicial = request.GET.get("criterio", "org")
    contexto = {
        **_navegacion_contexto(request),
        "max_contexto": settings.AGENTE_MAX_CONTEXTO,
        "criterios": criterios,
        # Una revisión aplica solo las reglas del criterio elegido (FR-030).
        "criterios_datos": [
            {
                "valor": valor,
                "nombre": nombre,
                "reglas": Regla.objects.filter(
                    activa=True, **destino(request.user, valor)
                ).count(),
            }
            for valor, nombre, _ in criterios
        ],
        "conversaciones": list(
            Conversacion.objects.filter(usuario=request.user)
            .order_by("-actualizada_el")
            .values("id", "titulo")[:MAX_HISTORIAL]
        ),
        "analisis_en_curso": Analisis.objects.filter(
            usuario=request.user, estado__in=Analisis.EN_CURSO
        ).first(),
        "criterio_inicial": inicial if inicial in {c[0] for c in criterios} else "org",
        "n_normas": Fuente.objects.filter(norma_id__isnull=False).count(),
        "n_articulos": Fragmento.objects.filter(
            fuente__norma_id__isnull=False, vigente=True
        ).count(),
    }
    return render(request, "agente/consulta.html", contexto)


@login_required
@require_POST
def adjuntar(request):
    """Lee un archivo y devuelve su texto al navegador; el servidor no lo guarda."""
    _habilitado(request)
    archivo = request.FILES.get("archivo")
    if not archivo:
        return JsonResponse({"error": "Elija un archivo."}, status=400)
    try:
        leido = leer_adjunto(archivo)
    except AgenteError as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"nombre": archivo.name[:120], **leido})


@login_required
@require_POST
def preguntar(request):
    _habilitado(request)
    try:
        datos = json.loads(request.body)
        pregunta = _limpio(str(datos.get("pregunta", ""))).strip()[:MAX_PREGUNTA]
    except (ValueError, AttributeError):
        return JsonResponse({"error": "Consulta no válida."}, status=400)
    if not pregunta:
        return JsonResponse({"error": "Escriba una pregunta."}, status=400)
    documentos = _documentos(datos.get("documentos"))
    criterio = str(datos.get("criterio") or "org")
    conversacion = None
    if datos.get("conversacion"):
        # Retomar: el criterio y el historial los pone el servidor, no el navegador.
        conversacion = get_object_or_404(
            Conversacion, pk=_entero(datos["conversacion"]), usuario=request.user
        )
        criterio = conversacion.criterio
        previos = list(conversacion.mensajes.order_by("-id")[:MAX_TURNOS])[::-1]
        historial = [(m.rol, m.texto[:20_000]) for m in previos]
    else:
        historial = _historial(datos.get("historial"))
    hallazgos = ""
    if datos.get("revision"):
        # FR-037: solo una revisión propia; sus hallazgos ya están guardados.
        hallazgos = bloque_hallazgos(
            get_object_or_404(
                Revision, pk=_entero(datos["revision"]), usuario=request.user
            )
        )
    if datos.get("profundo") is True:
        destino(request.user, criterio)  # un criterio ajeno es 404 antes de encolar
        peticion = {
            "pregunta": pregunta,
            "criterio": criterio,
            "documentos": documentos,
            "historial": historial,
            "hallazgos": hallazgos,
        }
        try:
            analisis = pedir_analisis(request.user, conversacion, peticion)
        except AgenteError as e:
            return JsonResponse({"error": str(e)}, status=409)
        return JsonResponse({"analisis": analisis.pk}, status=202)
    fragmentos = buscar(request.user, criterio, pregunta)
    inicio = time.monotonic()
    try:
        respuesta, recortados = consultar(
            pregunta,
            documentos,
            historial,
            fragmentos=bloque_fragmentos(fragmentos),
            hallazgos=hallazgos,
        )
        error = None
    except AgenteError as e:
        respuesta, recortados, error = None, [], str(e)
    auditar(request.user, len(documentos), inicio, error is None)
    if error:
        return JsonResponse({"error": error}, status=503)
    mensaje, aviso = guardar_turno(
        request.user, conversacion, criterio, pregunta, documentos, fragmentos,
        respuesta, recortados,
    )  # fmt: skip
    return JsonResponse(_turno(mensaje, aviso))


def _turno(mensaje, aviso):
    """Lo que el chat necesita para mostrar una respuesta ya guardada."""
    return {
        "respuesta": mensaje.texto,
        "citas": mensaje.citas,
        "aviso": aviso,
        "conversacion": mensaje.conversacion_id,
        "titulo": mensaje.conversacion.titulo,
    }


def _analisis(request, pk):
    _habilitado(request)
    return get_object_or_404(Analisis, pk=pk, usuario=request.user)


@login_required
@require_GET
def analisis_estado(request, pk):
    """US8: en qué paso va un análisis propio y, al terminar, su respuesta."""
    a = _analisis(request, pk)
    return JsonResponse(
        {
            "estado": a.estado,
            "paso": a.paso,
            "error": a.detalle_error,
            **(_turno(a.mensaje, a.aviso) if a.mensaje else {}),
        }
    )


@login_required
@require_POST
def analisis_cancelar(request, pk):
    cancelar_analisis(_analisis(request, pk))
    return HttpResponse(status=204)


def _entero(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise Http404 from None


def _conversacion(request, pk):
    _habilitado(request)
    return get_object_or_404(Conversacion, pk=pk, usuario=request.user)


@login_required
@require_GET
def conversacion(request, pk):
    """US4: los mensajes de una conversación propia; 404 si es de otra persona."""
    c = _conversacion(request, pk)
    return JsonResponse(
        {
            "id": c.id,
            "titulo": c.titulo,
            "criterio": c.criterio,
            "mensajes": list(c.mensajes.values("rol", "texto", "citas")),
        }
    )


@login_required
@require_POST
def conversacion_renombrar(request, pk):
    c = _conversacion(request, pk)
    try:
        titulo = " ".join(str(json.loads(request.body).get("titulo", "")).split())
    except (ValueError, AttributeError):
        titulo = ""
    if not titulo:
        return JsonResponse({"error": "Escriba un título."}, status=400)
    c.titulo = titulo[:LARGO_TITULO]
    c.save(update_fields=["titulo"])  # renombrar no la sube en el historial
    return HttpResponse(status=204)


@login_required
@require_POST
def conversacion_borrar(request, pk):
    c = _conversacion(request, pk)
    for a in c.analisis.filter(estado__in=Analisis.EN_CURSO):
        cancelar_analisis(a)  # borra también sus adjuntos temporales
    c.delete()
    return HttpResponse(status=204)


@login_required
@require_GET
def fragmento(request, pk):
    """Texto citado; 404 si el usuario no puede ver su criterio (FR-012)."""
    _habilitado(request)
    f = get_object_or_404(
        Fragmento.objects.select_related("fuente").filter(
            q_visible(request.user, "fuente__")
        ),
        pk=pk,
    )
    return JsonResponse(
        {
            "titulo": f.fuente.titulo,
            "ubicacion": f.ubicacion,
            "texto": f.texto,
            "url_oficial": f.url_oficial,
            "vigente": f.vigente,
            "revision": f.fuente.get_revision_display(),
        }
    )


SEVERIDAD_ORDEN = {"alta": 0, "media": 1, "baja": 2}


@login_required
@require_POST
def revisar(request):
    """US7: revisa los documentos adjuntos con las reglas del criterio elegido."""
    _habilitado(request)
    try:
        datos = json.loads(request.body)
        criterio = str(datos.get("criterio") or "org")
    except (ValueError, AttributeError):
        return JsonResponse({"error": "Revisión no válida."}, status=400)
    documentos = _documentos(datos.get("documentos"))
    if not documentos:
        return JsonResponse({"error": "Adjunte el documento a revisar."}, status=400)
    _, nombre = _criterio(request, criterio)
    inicio = time.monotonic()
    try:
        revision = services_revisar(request.user, criterio, documentos)
        error = None
    except AgenteError as e:
        error = str(e)
    auditar(request.user, len(documentos), inicio, error is None)
    if error:
        return JsonResponse({"error": error}, status=503)
    hallazgos = sorted(
        revision.hallazgos.select_related("regla"),
        key=lambda h: SEVERIDAD_ORDEN[h.severidad],
    )
    return JsonResponse(
        {
            "revision": revision.id,
            "criterio": nombre,
            "reglas": len(revision.reglas),
            "hallazgos": [
                {
                    "regla": h.regla.titulo if h.regla else "",
                    "criterio": nombre,
                    "severidad": h.severidad,
                    "cita": h.cita,
                    "explicacion": h.explicacion,
                    "sustento": h.sustento,
                }
                for h in hallazgos
            ],
        }
    )


# --- Biblioteca: subir documentos a un criterio (US2) -------------------------------


def _criterio(request, valor):
    criterios = {v: n for v, n, _ in criterios_de(request.user)}
    if valor not in criterios:
        raise Http404
    return valor, criterios[valor]


POR_PAGINA = 50


@login_required
@require_GET
def biblioteca(request):
    """FR-036: documentos del criterio elegido y, en Institucional, sus normas."""
    _habilitado(request)
    criterio, _ = _criterio(request, request.GET.get("criterio", "org"))
    lista = _lista_criterios(request)
    propias = Fuente.objects.filter(**destino(request.user, criterio))
    documentos = propias.exclude(tipo=Fuente.NORMA)
    normas = propias.filter(tipo=Fuente.NORMA)
    if criterio == "org" and request.GET.get("pestana") == "normas":
        pestana = "normas"
        filas = _con_articulos(normas)
    else:
        pestana = "documentos"
        filas = documentos.select_related("autor").order_by("-creada_el")
    buscado = request.GET.get("q", "").strip()[:100]
    if buscado:
        filas = filas.filter(titulo__icontains=buscado)
    contexto = {
        **_navegacion_contexto(request),
        "lista": lista,
        "actual": next(c for c in lista if c["valor"] == criterio),
        "institucional": lista[0],
        "pestana": pestana,
        "buscado": buscado,
        "pagina": Paginator(filas, POR_PAGINA).get_page(request.GET.get("pagina")),
        "total_documentos": documentos.count(),
        "total_normas": normas.count(),
        "subir": "subir" in request.GET,
        "tipos": [t for t in Fuente.TIPOS if t[0] != Fuente.NORMA],
        "extensiones": ",".join(sorted(extraccion.DOCS)),
    }
    return render(request, "agente/biblioteca.html", contexto)


@login_required
@require_GET
def registro(request):
    """Quién usó el agente y cuándo; nunca la pregunta ni la respuesta (principio IV)."""
    _habilitado(request)
    if not es_administrador(request.user):
        raise PermissionDenied
    consultas = ConsultaAgente.objects.select_related("usuario").order_by("-id")[:500]
    return render(
        request,
        "agente/registro.html",
        {**_navegacion_contexto(request), "consultas": consultas},
    )


@login_required
@require_POST
def subir(request):
    """Guarda el archivo en el temporal y deja la fuente pendiente para el worker."""
    _habilitado(request)
    criterio, _ = _criterio(request, request.POST.get("criterio", ""))
    volver = f"{reverse('agente_biblioteca')}?criterio={criterio}"
    archivo = request.FILES.get("archivo")
    tipo = request.POST.get("tipo", Fuente.OTRO)
    if tipo not in dict(Fuente.TIPOS) or tipo == Fuente.NORMA:
        tipo = Fuente.OTRO
    if not archivo:
        messages.error(request, "Elija un archivo.")
        return redirect(f"{volver}&subir=1")
    if criterio != "personal" and not request.POST.get("confirmo_aviso"):
        messages.error(
            request,
            "Confirme que el documento será visible para todo el criterio (FR-025).",
        )
        return redirect(f"{volver}&subir=1")
    try:
        validar_archivo(archivo)
    except ValueError as e:
        messages.error(request, str(e))
        return redirect(f"{volver}&subir=1")
    archivo.seek(0)
    contenido = archivo.read()
    sufijo = next(
        (e for e in extraccion.DOCS if e == Path(archivo.name).suffix.lower()), ""
    )
    carpeta = settings.AGENTE_TEMP_DIR / "fuentes"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{uuid.uuid4().hex}{sufijo}"
    try:
        with transaction.atomic():
            fuente = Fuente.objects.create(
                titulo=Path(archivo.name).name[:300],
                tipo=tipo,
                autor=request.user,
                sha256=hashlib.sha256(contenido).hexdigest(),
                ruta_temporal=str(ruta),
                **destino(request.user, criterio),
            )
            ruta.write_bytes(contenido)
    except IntegrityError:
        messages.error(request, "Ese archivo ya está en este criterio.")
        return redirect(f"{volver}&subir=1")
    messages.success(
        request,
        f"«{fuente.titulo}» se está leyendo; estará disponible en unos minutos.",
    )
    return redirect(volver)


@login_required
@require_GET
def estado(request, pk):
    _habilitado(request)
    f = get_object_or_404(Fuente.objects.filter(q_visible(request.user)), pk=pk)
    return JsonResponse(
        {
            "estado": f.estado,
            "estado_texto": f.get_estado_display(),
            "lectura_deficiente": f.lectura_deficiente,
        }
    )


# --- Criterios y reglas (US7, entrega B) --------------------------------------------

DESCRIPCIONES = {
    "institucional": "El estándar de la notaría: normas, documentos y reglas comunes. "
    "Es el criterio por defecto.",
    "area": "Documentos y reglas propios del área. Lo usan sus miembros.",
    "compuesto": "Reglas que un administrador tomó de los criterios personales de "
    "varios miembros y unió en uno nuevo.",
    "personal": "Tus propios documentos y reglas. Solo tú los ves y los usas.",
}
TIPO_NOMBRE = {
    "institucional": "Institucional",
    "area": "Área",
    "compuesto": "Compuesto",
    "personal": "Personal",
}
GRUPOS = {
    "institucional": "Institucional",
    "area": "Áreas",
    "compuesto": "Compuestos",
    "personal": "Personal",
}
QUIEN_EDITA = {
    "institucional": "Solo un administrador puede editar sus reglas.",
    "compuesto": "Solo un administrador puede editar sus reglas.",
    "area": "Solo el responsable del área o un administrador puede editar sus reglas.",
}
ORDEN_SEVERIDAD = {Regla.ALTA: 0, Regla.MEDIA: 1, Regla.BAJA: 2}


def _lista_criterios(request):
    """Los criterios del usuario con sus conteos, para la lista de la izquierda."""
    lista = []
    for valor, nombre, tipo in criterios_de(request.user):
        lugar = destino(request.user, valor)
        fuentes = Fuente.objects.filter(**lugar, estado=Fuente.LISTA)
        lista.append(
            {
                "valor": valor,
                "nombre": nombre,
                "tipo": tipo,
                "grupo": GRUPOS[tipo],
                "tipo_nombre": TIPO_NOMBRE[tipo],
                "descripcion": DESCRIPCIONES[tipo],
                "quien_edita": QUIEN_EDITA.get(tipo, ""),
                "editable": puede_editar_reglas(request.user, valor),
                "documentos": fuentes.exclude(tipo=Fuente.NORMA).count(),
                "normas": fuentes.filter(tipo=Fuente.NORMA).count(),
                "reglas": Regla.objects.filter(activa=True, **lugar).count(),
            }
        )
    return lista


def _con_articulos(normas):
    """Las normas por título, con sus artículos y cuántos siguen vigentes."""
    return normas.annotate(
        articulos=Count("fragmentos"),
        vigentes=Count("fragmentos", filter=Q(fragmentos__vigente=True)),
    ).order_by("titulo")


def _pantalla_criterios(request, criterio, form=None, anterior=None):
    """FR-035: a la izquierda la lista de criterios; a la derecha, el elegido con
    sus reglas, sus documentos o (en Institucional) sus normas."""
    lista = _lista_criterios(request)
    actual = next(c for c in lista if c["valor"] == criterio)
    lugar = destino(request.user, criterio)
    contexto = {
        **_navegacion_contexto(request),
        "lista": lista,
        "actual": actual,
        "pestana": "reglas",
    }
    pedida = request.GET.get("pestana")
    if pedida == "normas" and criterio == "org":
        contexto["pestana"] = "normas"
        contexto["fuentes"] = _con_articulos(
            Fuente.objects.filter(**lugar, tipo=Fuente.NORMA)
        )
    elif pedida == "documentos":
        contexto["pestana"] = "documentos"
        contexto["fuentes"] = (
            Fuente.objects.filter(**lugar)
            .exclude(tipo=Fuente.NORMA)
            .order_by("-creada_el")
        )
    else:
        reglas = sorted(
            Regla.objects.filter(activa=True, **lugar).select_related(
                "copiada_de__dueno"
            ),
            key=lambda r: (ORDEN_SEVERIDAD[r.severidad], r.id),
        )
        form = form or ReglaForm()
        form.fields["titulo"].widget.attrs["autofocus"] = True
        contexto |= {
            "reglas": reglas,
            "severidades": [
                (valor, nombre, sum(r.severidad == valor for r in reglas))
                for valor, nombre in Regla.SEVERIDADES
            ],
            "form": form,
            "anterior": anterior,
            # Editor de regla nueva: lo pidió con ?nueva=1 o volvió con errores.
            "nueva": actual["editable"]
            and not anterior
            and ("nueva" in request.GET or form.is_bound),
        }
    return render(request, "agente/criterios.html", contexto)


@login_required
@require_GET
def criterios(request):
    _habilitado(request)
    criterio, _ = _criterio(request, request.GET.get("criterio", "org"))
    return _pantalla_criterios(request, criterio)


class ReglaForm(forms.ModelForm):
    normas = forms.CharField(
        required=False,
        max_length=500,
        help_text="Opcional, separadas por punto y coma. Ej.: Ley 28194 art. 5-A",
    )

    class Meta:
        model = Regla
        fields = ["titulo", "descripcion", "severidad"]
        labels = {"titulo": "Título", "descripcion": "Qué debe revisar"}
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}

    def clean_normas(self):
        return [n.strip() for n in self.cleaned_data["normas"].split(";") if n.strip()]


@login_required
def reglas(request):
    """FR-029: reglas activas de un criterio; quien puede, las crea y edita."""
    _habilitado(request)
    fuente_datos = request.POST if request.method == "POST" else request.GET
    criterio, _ = _criterio(request, fuente_datos.get("criterio", "org"))
    editable = puede_editar_reglas(request.user, criterio)
    lugar = destino(request.user, criterio)
    activas = Regla.objects.filter(activa=True, **lugar).select_related(
        "copiada_de__dueno"
    )
    anterior = None
    if fuente_datos.get("anterior", "").isdigit():
        anterior = get_object_or_404(activas, pk=int(fuente_datos["anterior"]))
    if request.method == "POST":
        if not editable:
            raise PermissionDenied
        form = ReglaForm(request.POST)
        if form.is_valid():
            guardar_regla(
                request.user, criterio, {**form.cleaned_data}, anterior=anterior
            )
            messages.success(request, "Regla guardada.")
            return redirect(f"{reverse('agente_reglas')}?criterio={criterio}")
    else:
        inicial = {}
        if anterior:
            inicial = {
                "titulo": anterior.titulo,
                "descripcion": anterior.descripcion,
                "severidad": anterior.severidad,
                "normas": "; ".join(anterior.normas),
            }
        form = ReglaForm(initial=inicial)
    return _pantalla_criterios(request, criterio, form, anterior)


@login_required
@require_POST
def regla_desactivar(request, pk):
    _habilitado(request)
    criterio, _ = _criterio(request, request.POST.get("criterio", ""))
    desactivar_regla(request.user, criterio, pk)
    messages.success(
        request, "Regla desactivada. Las revisiones anteriores la conservan."
    )
    return redirect(f"{reverse('agente_reglas')}?criterio={criterio}")


@login_required
def compuesto_nuevo(request):
    """FR-034: el administrador une reglas personales de varios miembros."""
    _habilitado(request)
    if not es_administrador(request.user):
        raise PermissionDenied
    personales = (
        Regla.objects.filter(activa=True, dueno__isnull=False, dueno__is_active=True)
        .select_related("dueno")
        .order_by("dueno__username", "id")
    )
    usuarios = (
        get_user_model()
        .objects.filter(is_active=True, groups__name__in=ROLES)
        .distinct()
        .order_by("username")
    )
    error = ""
    if request.method == "POST":
        nombre = request.POST.get("nombre", "").strip()[:80]
        elegidos = usuarios.filter(id__in=request.POST.getlist("usuarios"))
        ids = [int(i) for i in request.POST.getlist("reglas") if i.isdigit()]
        if not nombre:
            error = "Escriba un nombre."
        elif Area.objects.filter(nombre__iexact=nombre).exists():
            error = "Ya existe un área o compuesto con ese nombre."
        else:
            try:
                crear_compuesto(request.user, nombre, ids, list(elegidos))
            except ValueError as e:
                error = str(e)
            else:
                messages.success(request, f"Compuesto «{nombre}» creado.")
                return redirect("agente_criterios")
    return render(
        request,
        "agente/compuesto.html",
        {
            **_navegacion_contexto(request),
            "personales": personales,
            "usuarios": usuarios,
            "error": error,
            "datos": request.POST,
            "elegidas": request.POST.getlist("reglas"),
        },
    )
