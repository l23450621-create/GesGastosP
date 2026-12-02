from decimal import Decimal, InvalidOperation

from django import template


register = template.Library()


@register.filter
def mxn(valor):
    try:
        cantidad = Decimal(str(valor or 0))
    except (InvalidOperation, TypeError, ValueError):
        return valor
    negativo = "−" if cantidad < 0 else ""
    formateada = f"{abs(cantidad):,.2f}"
    return f"{negativo}$ {formateada} MXN"
