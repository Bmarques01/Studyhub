from django.contrib import admin

from .models import Convite


@admin.register(Convite)
class ConviteAdmin(admin.ModelAdmin):
    list_display = ['para', 'criado_por', 'criado_em', 'usado_por', 'usado_em']
    readonly_fields = ['codigo']
