"""FR-009/FR-010: carga en Organización las normas de leyes-pe más las verificadas de F75."""

import hashlib
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from agente import normas, services
from agente.models import Fuente

MD = Path(__file__).resolve().parents[2] / "prompt" / "normas_peru.md"


def _hash(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


class Command(BaseCommand):
    help = (
        "Carga o actualiza el banco de normas (leyes-pe JSONL verificado por SHA-256)."
    )

    def add_arguments(self, parser):
        parser.add_argument("jsonl", type=Path)
        parser.add_argument(
            "--sha256",
            required=True,
            help="Hash publicado en SHA256SUMS.txt del release.",
        )
        parser.add_argument(
            "--md",
            type=Path,
            default=MD,
            help="Normas verificadas a mano (prevalecen).",
        )
        parser.add_argument(
            "--etiqueta",
            default="leyes-pe",
            help="Etiqueta de la versión, p. ej. «leyes-pe v0.3.0».",
        )

    def handle(self, jsonl, sha256, md, etiqueta, **_):
        crudo = jsonl.read_bytes()
        if hashlib.sha256(crudo).hexdigest() != sha256.lower():
            raise CommandError("El SHA-256 del archivo no coincide: no se cargó nada.")
        filas = normas.leer_jsonl(crudo.decode("utf-8").splitlines())
        verificadas = {
            (f["norma_id"], f["art"]): f
            for f in normas.leer_normas_md(md.read_text(encoding="utf-8"))
        }

        por_norma = {}
        for f in filas:
            por_norma.setdefault(f["norma_id"], []).append(f)
        for clave, v in verificadas.items():  # prevalece lo verificado en F75
            arts = por_norma.setdefault(clave[0], [])
            previo = next((a for a in arts if a["art"] == clave[1]), None)
            url = (
                previo["url"]
                if previo
                else next((a["url"] for a in arts if a["url"]), "")
            )
            if previo:
                previo.update(texto=v["texto"], vigente=True, verificado=True)
            else:
                arts.append(v | {"url": url, "verificado": True})

        total = {"nuevos": 0, "modificados": 0, "derogados": 0}
        for norma_id, arts in por_norma.items():
            cambios = self._cargar(norma_id, arts, etiqueta)
            total = {k: total[k] + cambios[k] for k in total}
        services._alias.cache_clear()
        self.stdout.write(
            f"{len(por_norma)} normas · nuevos {total['nuevos']} · modificados {total['modificados']} · derogados {total['derogados']}"
        )

    @transaction.atomic
    def _cargar(self, norma_id, arts, version):
        huella = _hash(
            "\n".join(f"{a['art']}|{a['vigente']}|{a['texto']}" for a in arts)
        )
        fuente = Fuente.objects.filter(norma_id=norma_id).first()
        viejos = {}
        if fuente:
            if fuente.sha256 == huella:
                return {"nuevos": 0, "modificados": 0, "derogados": 0}
            viejos = {
                (f.ubicacion, f.orden): (f.hash_texto, f.vigente)
                for f in fuente.fragmentos.all()
            }
            fuente.fragmentos.all().delete()
        else:
            fuente = Fuente(norma_id=norma_id, tipo=Fuente.NORMA, estado=Fuente.LISTA)
        verificada = any(a.get("verificado") for a in arts)
        fuente.titulo = arts[0]["titulo"]
        fuente.sha256 = huella
        fuente.version_fuente = (
            (version + " + verificado F75") if verificada else version
        )
        fuente.save()
        partes = [
            (f"Art. {a['art']}", a["texto"], a["vigente"], a["url"]) for a in arts
        ]
        services.guardar_fragmentos(fuente, partes)
        # Los artículos repetidos en el dataset se distinguen por su posición.
        nuevos = {
            (f"Art. {a['art']}", i): (_hash(a["texto"]), a["vigente"])
            for i, a in enumerate(arts)
        }
        self.stdout.write(f"  {norma_id}: {len(arts)} artículos")
        return normas.diferencias(viejos, nuevos)
