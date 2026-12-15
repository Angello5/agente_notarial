import hashlib
import json
import time
import uuid
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from adaptadores import extraccion

from . import citas
from .models import ConsultaAgente, Fragmento, Fuente
from .services import (
    AgenteError,
    bloque_fragmentos,
    buscar,
    consultar,
    criterios_de,
    destino,
    leer_adjunto,
    q_criterio,
    q_visible,
    validar_archivo,
)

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
        "es_administrador": request.user.is_staff
        and grupos.filter(name="Administrador").exists(),
        "es_usuario": grupos.filter(name="Usuario").exists(),
    }


MAX_PREGUNTA = 20_000  # también se pega aquí texto del cliente
MAX_TURNOS = 6  # el historial viaja desde el navegador; el servidor no guarda contenido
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


def _documentos(crudo):
    return [
        {
            "nombre": str(d.get("nombre", "documento"))[:120],
            "texto": d["texto"],
            "aviso": str(d.get("aviso", ""))[:300],
        }
        for d in (crudo if isinstance(crudo, list) else [])[:MAX_ADJUNTOS]
        if isinstance(d, dict) and isinstance(d.get("texto"), str)
    ]


@login_required
@require_GET
def consulta(request):
    _habilitado(request)
    contexto = {
        **_navegacion_contexto(request),
        "max_contexto": settings.AGENTE_MAX_CONTEXTO,
        "criterios": criterios_de(request.user),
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
        pregunta = str(datos.get("pregunta", "")).strip()[:MAX_PREGUNTA]
    except (ValueError, AttributeError):
        return JsonResponse({"error": "Consulta no válida."}, status=400)
    if not pregunta:
        return JsonResponse({"error": "Escriba una pregunta."}, status=400)
    documentos = _documentos(datos.get("documentos"))
    fragmentos = buscar(request.user, str(datos.get("criterio") or "org"), pregunta)
    inicio = time.monotonic()
    try:
        respuesta, recortados = consultar(
            pregunta,
            documentos,
            _historial(datos.get("historial")),
            fragmentos=bloque_fragmentos(fragmentos),
        )
        error = None
    except AgenteError as e:
        respuesta, recortados, error = None, [], str(e)
    ConsultaAgente.objects.create(
        usuario=request.user,
        adjuntos=len(documentos),
        proveedor=settings.AGENTE_PROVEEDOR,
        ok=error is None,
        segundos=int(time.monotonic() - inicio),
    )
    if error:
        return JsonResponse({"error": error}, status=503)
    respuesta, lista, sin_respaldo = citas.validar(
        respuesta,
        [
            {"fragmento_id": f.id, "titulo": f.fuente.titulo, "ubicacion": f.ubicacion}
            for f in fragmentos
        ],
    )
    avisos = []
    if recortados:
        avisos.append(
            f"Se recortó el texto de: {', '.join(recortados)} (límite {settings.AGENTE_MAX_CONTEXTO:,} "
            "caracteres). El estudio es parcial: adjunte por partes o solo lo más relevante."
        )
    if sin_respaldo and not documentos:
        avisos.append(
            "Sin respaldo en el criterio: la respuesta no cita ninguna fuente. Verifíquela."
        )
    return JsonResponse(
        {"respuesta": respuesta, "citas": lista, "aviso": " ".join(avisos)}
    )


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


# --- Biblioteca: subir documentos a un criterio (US2) -------------------------------


def _criterio(request, valor):
    criterios = dict(criterios_de(request.user))
    if valor not in criterios:
        raise Http404
    return valor, criterios[valor]


@login_required
@require_GET
def biblioteca(request):
    _habilitado(request)
    criterio, nombre = _criterio(request, request.GET.get("criterio", "org"))
    del_criterio = Fuente.objects.filter(
        q_criterio(request.user, criterio)
    ).select_related("autor")
    if (
        criterio != "org"
    ):  # Organización se ve aparte: aquí, solo lo propio del criterio
        del_criterio = del_criterio.exclude(area__isnull=True, dueno__isnull=True)
    contexto = {
        **_navegacion_contexto(request),
        "criterio": criterio,
        "criterio_nombre": nombre,
        "criterios": criterios_de(request.user),
        "fuentes": del_criterio.exclude(tipo=Fuente.NORMA).order_by("-creada_el"),
        "normas": del_criterio.filter(tipo=Fuente.NORMA).count(),
        "tipos": [t for t in Fuente.TIPOS if t[0] != Fuente.NORMA],
        "extensiones": ",".join(sorted(extraccion.DOCS)),
    }
    return render(request, "agente/biblioteca.html", contexto)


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
        return redirect(volver)
    if criterio != "personal" and not request.POST.get("confirmo_aviso"):
        messages.error(
            request,
            "Confirme que el documento será visible para todo el criterio (FR-025).",
        )
        return redirect(volver)
    try:
        validar_archivo(archivo)
    except ValueError as e:
        messages.error(request, str(e))
        return redirect(volver)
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
        return redirect(volver)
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
