from django.contrib import admin

from accounts.admin import UserAdmin

from .models import Area, Membresia


class MembresiaInline(admin.TabularInline):
    model = Membresia
    extra = 0
    verbose_name_plural = "Áreas del agente"


@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activa")
    list_filter = ("activa",)
    inlines = [MembresiaInline]


# Las áreas de cada usuario se editan también desde su ficha.
UserAdmin.inlines = (*UserAdmin.inlines, MembresiaInline)
