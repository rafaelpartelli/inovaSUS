from django import template
from django.urls import reverse

register = template.Library()


@register.simple_tag
def rota(nome, acao, pk=None):
    return reverse(f"{nome}_{acao}", args=[pk] if pk else [])
