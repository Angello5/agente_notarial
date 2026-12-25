from django.conf import settings
from django.db import models


class ConsultaAgente(models.Model):
    """Auditoría (constitución VI): quién consultó, con cuántos adjuntos y cuándo.
    Nunca guarda la pregunta ni la respuesta: pueden traer datos personales."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    adjuntos = models.PositiveSmallIntegerField(default=0)
    proveedor = models.CharField(max_length=10)
    modelo = models.CharField(max_length=100, blank=True)  # FR-041
    profundo = models.BooleanField(default=False)
    ok = models.BooleanField()
    segundos = models.PositiveIntegerField()
    creada_el = models.DateTimeField(auto_now_add=True)


class Area(models.Model):
    """Área de la notaría o compuesto (FR-001). Un criterio es Institucional, un área,
    un compuesto o el espacio personal; un compuesto es un área armada por un
    administrador con reglas personales copiadas (FR-034)."""

    AREA, COMPUESTO = "area", "compuesto"
    TIPOS = [(AREA, "Área"), (COMPUESTO, "Compuesto")]

    nombre = models.CharField(max_length=80, unique=True)
    tipo = models.CharField(max_length=10, choices=TIPOS, default=AREA)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "área"

    def __str__(self):
        return self.nombre


class Membresia(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membresias"
    )
    area = models.ForeignKey(Area, on_delete=models.CASCADE, related_name="membresias")
    responsable = models.BooleanField(
        default=False, help_text="Puede marcar documentos como revisados y retirarlos."
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["usuario", "area"], name="membresia_unica")
        ]
        verbose_name = "membresía"

    def __str__(self):
        return f"{self.usuario} · {self.area}"


class Fuente(models.Model):
    """Una norma completa o un documento subido. `area` y `dueno` fijan su criterio:
    ambos vacíos = Organización (data-model.md)."""

    NORMA, INTERNO, MODELO, CHECKLIST, OTRO = (
        "norma",
        "interno",
        "modelo",
        "checklist",
        "otro",
    )
    TIPOS = [
        (NORMA, "Norma"),
        (INTERNO, "Documento interno"),
        (MODELO, "Modelo"),
        (CHECKLIST, "Checklist"),
        (OTRO, "Otro"),
    ]
    PENDIENTE, PROCESANDO, LISTA, ERROR = "pendiente", "procesando", "lista", "error"
    ESTADOS = [
        (PENDIENTE, "Pendiente"),
        (PROCESANDO, "Procesando"),
        (LISTA, "Lista"),
        (ERROR, "Error"),
    ]
    SIN_REVISAR, REVISADO, RETIRADO = "sin_revisar", "revisado", "retirado"
    REVISIONES = [
        (SIN_REVISAR, "Sin revisar"),
        (REVISADO, "Revisado"),
        (RETIRADO, "Retirado"),
    ]

    titulo = models.CharField(max_length=300)
    tipo = models.CharField(max_length=10, choices=TIPOS, default=OTRO)
    area = models.ForeignKey(
        Area, null=True, blank=True, on_delete=models.PROTECT, related_name="fuentes"
    )
    dueno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="fuentes_personales",
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    creada_el = models.DateTimeField(auto_now_add=True)
    sha256 = models.CharField(max_length=64)
    estado = models.CharField(max_length=10, choices=ESTADOS, default=PENDIENTE)
    revision = models.CharField(max_length=12, choices=REVISIONES, default=SIN_REVISAR)
    revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    revisada_el = models.DateTimeField(null=True, blank=True)
    lectura_deficiente = models.BooleanField(default=False)
    ruta_temporal = models.CharField(max_length=500, blank=True)  # se vacía al indexar
    norma_id = models.CharField(max_length=40, null=True, blank=True, unique=True)
    version_fuente = models.CharField(max_length=60, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~(
                    models.Q(area__isnull=False) & models.Q(dueno__isnull=False)
                ),
                name="fuente_un_solo_criterio",
            ),
            # FR-011: el mismo archivo una vez por criterio (NULL cuenta como igual).
            models.UniqueConstraint(
                fields=["sha256", "area", "dueno"],
                name="fuente_sin_duplicados",
                nulls_distinct=False,
            ),
        ]

    def __str__(self):
        return self.titulo


class Fragmento(models.Model):
    """Unidad que se busca y se cita: un artículo, una página o un trozo de página."""

    fuente = models.ForeignKey(
        Fuente, on_delete=models.CASCADE, related_name="fragmentos"
    )
    orden = models.PositiveIntegerField()
    ubicacion = models.CharField(max_length=60)  # «Art. 315» o «pág. 3»
    texto = models.TextField()
    vigente = models.BooleanField(default=True)
    url_oficial = models.URLField(max_length=300, blank=True)
    hash_texto = models.CharField(max_length=64)
    vector = models.BinaryField()  # e5: 384 float32

    class Meta:
        indexes = [models.Index(fields=["fuente", "orden"])]


def _un_solo_criterio(nombre):
    return models.CheckConstraint(
        condition=~(models.Q(area__isnull=False) & models.Q(dueno__isnull=False)),
        name=nombre,
    )


class Regla(models.Model):
    """Regla de revisión de un criterio (FR-029). Editar crea una fila nueva que
    `reemplaza` a la anterior (FR-032); `copiada_de` apunta a la regla personal de la
    que salió la copia de un compuesto (FR-034)."""

    ALTA, MEDIA, BAJA = "alta", "media", "baja"
    SEVERIDADES = [(ALTA, "Alta"), (MEDIA, "Media"), (BAJA, "Baja")]

    area = models.ForeignKey(
        Area, null=True, blank=True, on_delete=models.PROTECT, related_name="reglas"
    )
    dueno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="reglas_personales",
    )
    titulo = models.CharField(max_length=160)
    descripcion = models.TextField()
    severidad = models.CharField(max_length=5, choices=SEVERIDADES, default=MEDIA)
    tipos_documento = models.JSONField(default=list, blank=True)
    normas = models.JSONField(default=list, blank=True)
    activa = models.BooleanField(default=True)
    creada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    creada_el = models.DateTimeField(auto_now_add=True)
    reemplaza = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    copiada_de = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="copias"
    )

    class Meta:
        constraints = [_un_solo_criterio("regla_un_solo_criterio")]

    def __str__(self):
        return self.titulo


class Revision(models.Model):
    """Una revisión de documento con las reglas de un criterio. El documento no se
    guarda: solo su título y su hash; `reglas` son los ids usados (la versión)."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    area = models.ForeignKey(Area, null=True, blank=True, on_delete=models.PROTECT)
    dueno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="+",
    )
    documento_titulo = models.CharField(max_length=300)
    documento_sha256 = models.CharField(max_length=64)
    reglas = models.JSONField(default=list)
    creada_el = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [_un_solo_criterio("revision_un_solo_criterio")]


class Hallazgo(models.Model):
    revision = models.ForeignKey(
        Revision, on_delete=models.CASCADE, related_name="hallazgos"
    )
    regla = models.ForeignKey(Regla, null=True, on_delete=models.SET_NULL)
    severidad = models.CharField(max_length=5, choices=Regla.SEVERIDADES)
    cita = models.TextField()
    explicacion = models.TextField(blank=True)
    sustento = models.JSONField(
        default=list
    )  # [{fragmento_id, ubicacion, url_oficial}]


class Conversacion(models.Model):
    """Conversación del chat de un usuario dentro de un criterio (FR-017). Solo la ve
    él y se conserva hasta que la borra (FR-018). Los adjuntos no se guardan."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    area = models.ForeignKey(Area, null=True, blank=True, on_delete=models.PROTECT)
    dueno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="+",
    )
    titulo = models.CharField(max_length=120)
    creada_el = models.DateTimeField(auto_now_add=True)
    actualizada_el = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [_un_solo_criterio("conversacion_un_solo_criterio")]
        indexes = [models.Index(fields=["usuario", "-actualizada_el"])]
        verbose_name = "conversación"
        verbose_name_plural = "conversaciones"

    def __str__(self):
        return self.titulo

    @property
    def criterio(self):
        if self.dueno_id:
            return "personal"
        return f"area:{self.area_id}" if self.area_id else "org"


class Mensaje(models.Model):
    USUARIO, AGENTE = "usuario", "agente"
    ROLES = [(USUARIO, "Usuario"), (AGENTE, "Agente")]

    conversacion = models.ForeignKey(
        Conversacion, on_delete=models.CASCADE, related_name="mensajes"
    )
    rol = models.CharField(max_length=7, choices=ROLES)
    texto = models.TextField()
    citas = models.JSONField(
        default=list, blank=True
    )  # [{n, fragmento_id, titulo, ubicacion}]
    creado_el = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Analisis(models.Model):
    """Un análisis profundo (FR-038 a FR-040). La pregunta y los adjuntos esperan en
    `ruta_temporal`, que el worker borra; aquí nunca hay contenido del cliente."""

    PENDIENTE, PROCESANDO, LISTA, ERROR, CANCELADO = (
        "pendiente",
        "procesando",
        "lista",
        "error",
        "cancelado",
    )
    ESTADOS = [
        (PENDIENTE, "Pendiente"),
        (PROCESANDO, "Procesando"),
        (LISTA, "Lista"),
        (ERROR, "Error"),
        (CANCELADO, "Cancelado"),
    ]
    EN_CURSO = (PENDIENTE, PROCESANDO)

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    # La conversación que continúa; vacía si el análisis empieza una nueva.
    conversacion = models.ForeignKey(
        Conversacion, null=True, on_delete=models.CASCADE, related_name="analisis"
    )
    mensaje = models.ForeignKey(
        Mensaje, null=True, on_delete=models.CASCADE, related_name="+"
    )
    estado = models.CharField(max_length=10, choices=ESTADOS, default=PENDIENTE)
    paso = models.PositiveSmallIntegerField(
        default=0
    )  # 0 en cola, 1 estudio, 2 revisión
    ruta_temporal = models.CharField(max_length=500, blank=True)
    aviso = models.TextField(blank=True)
    detalle_error = models.CharField(max_length=200, blank=True)
    creado_el = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["usuario"],
                condition=models.Q(estado__in=("pendiente", "procesando")),
                name="un_analisis_en_curso_por_usuario",
            )
        ]
        verbose_name = "análisis"
        verbose_name_plural = "análisis"
