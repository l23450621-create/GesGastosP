from datetime import date, datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.formats import date_format

from apps.usuarios.models import Categoria, Gasto, Ingreso

from .forms import IngresoForm


ZERO = Decimal("0.00")
COLORS = ["#2587cf", "#f4a64c", "#8c72dc", "#e96969", "#28b68a"]


def _meses_recientes(hoy, cantidad=6):
    meses = []
    for retroceso in range(cantidad - 1, -1, -1):
        indice = hoy.year * 12 + hoy.month - 1 - retroceso
        anio, mes_indice = divmod(indice, 12)
        mes = mes_indice + 1
        meses.append(date(anio, mes, 1))
    return meses


def _primer_dia_mes_siguiente(hoy):
    if hoy.month == 12:
        return date(hoy.year + 1, 1, 1)
    return date(hoy.year, hoy.month + 1, 1)


def _fecha_busqueda(texto):
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    return None


@login_required
def dashboard(request):
    usuario = request.user
    hoy = timezone.localdate()
    inicio_mes = hoy.replace(day=1)
    inicio_siguiente_mes = _primer_dia_mes_siguiente(hoy)

    ingresos_usuario = Ingreso.objects.filter(usuario=usuario)
    gastos_usuario = Gasto.objects.filter(usuario=usuario)
    ingresos_mes = ingresos_usuario.filter(fecha__gte=inicio_mes, fecha__lt=inicio_siguiente_mes)
    gastos_mes = gastos_usuario.filter(fecha__gte=inicio_mes, fecha__lt=inicio_siguiente_mes)

    total_ingresos = ingresos_usuario.aggregate(total=Sum("cantidad"))["total"] or ZERO
    total_gastos = gastos_usuario.aggregate(total=Sum("cantidad"))["total"] or ZERO
    ingresos_mes_total = ingresos_mes.aggregate(total=Sum("cantidad"))["total"] or ZERO
    gastos_mes_total = gastos_mes.aggregate(total=Sum("cantidad"))["total"] or ZERO
    saldo = total_ingresos - total_gastos

    meses = _meses_recientes(hoy)
    inicio_periodo = meses[0]
    ingresos_por_mes = {
        (fila["fecha__year"], fila["fecha__month"]): fila["total"]
        for fila in ingresos_usuario.filter(fecha__gte=inicio_periodo, fecha__lt=inicio_siguiente_mes)
        .values("fecha__year", "fecha__month")
        .annotate(total=Sum("cantidad"))
    }
    gastos_por_mes = {
        (fila["fecha__year"], fila["fecha__month"]): fila["total"]
        for fila in gastos_usuario.filter(fecha__gte=inicio_periodo, fecha__lt=inicio_siguiente_mes)
        .values("fecha__year", "fecha__month")
        .annotate(total=Sum("cantidad"))
    }
    maximo_grafica = max(
        [*ingresos_por_mes.values(), *gastos_por_mes.values(), ZERO]
    ) or Decimal("1")
    flujo_mensual = []
    for mes in meses:
        ingresos = ingresos_por_mes.get((mes.year, mes.month), ZERO)
        gastos = gastos_por_mes.get((mes.year, mes.month), ZERO)
        flujo_mensual.append(
            {
                "etiqueta": date_format(mes, "M"),
                "ingresos": ingresos,
                "gastos": gastos,
                "ingresos_pct": int(ingresos * 100 / maximo_grafica) if ingresos else 0,
                "gastos_pct": int(gastos * 100 / maximo_grafica) if gastos else 0,
            }
        )

    categorias = list(
        Categoria.objects.filter(usuario=usuario, tipo=Categoria.Tipo.GASTO)
        .annotate(
            total_mes=Sum(
                "gastos__cantidad",
                filter=Q(
                    gastos__usuario=usuario,
                    gastos__fecha__gte=inicio_mes,
                    gastos__fecha__lt=inicio_siguiente_mes,
                ),
            )
        )
        .filter(total_mes__gt=0)
        .order_by("-total_mes", "nombre")[:5]
    )
    total_categorias_mes = sum((categoria.total_mes for categoria in categorias), ZERO)
    for indice, categoria in enumerate(categorias):
        categoria.color = COLORS[indice % len(COLORS)]
        categoria.porcentaje = (
            round(categoria.total_mes * 100 / total_categorias_mes, 1)
            if total_categorias_mes
            else 0
        )

    recientes = []
    for ingreso in ingresos_usuario.select_related("categoria").order_by("-fecha", "-pk")[:8]:
        recientes.append(
            {"fecha": ingreso.fecha, "descripcion": ingreso.descripcion, "categoria": ingreso.categoria.nombre,
             "tipo": "Ingreso", "cantidad": ingreso.cantidad, "es_ingreso": True, "pk": ingreso.pk}
        )
    for gasto in gastos_usuario.select_related("categoria").order_by("-fecha", "-pk")[:8]:
        recientes.append(
            {"fecha": gasto.fecha, "descripcion": gasto.descripcion, "categoria": gasto.categoria.nombre,
             "tipo": "Gasto", "cantidad": gasto.cantidad, "es_ingreso": False, "pk": gasto.pk}
        )
    recientes.sort(key=lambda movimiento: (movimiento["fecha"], movimiento["pk"]), reverse=True)

    contexto = {
        "total_ingresos": total_ingresos,
        "total_gastos": total_gastos,
        "saldo": saldo,
        "ingresos_mes": ingresos_mes_total,
        "gastos_mes": gastos_mes_total,
        "cantidad_gastos_mes": gastos_mes.count(),
        "flujo_mensual": flujo_mensual,
        "categorias_mayor_gasto": categorias,
        "movimientos_recientes": recientes[:6],
    }
    return render(request, "finanzas/dashboard.html", contexto)


@login_required
def lista_ingresos(request):
    usuario = request.user
    hoy = timezone.localdate()
    inicio_mes = hoy.replace(day=1)
    siguiente_mes = _primer_dia_mes_siguiente(hoy)
    ingresos_usuario = Ingreso.objects.filter(usuario=usuario).select_related("categoria")

    consulta = request.GET.get("q", "").strip()
    categoria_seleccionada = request.GET.get("categoria", "").strip()
    resultados = ingresos_usuario
    if consulta:
        busqueda = Q(descripcion__icontains=consulta) | Q(categoria__nombre__icontains=consulta)
        fecha = _fecha_busqueda(consulta)
        if fecha:
            busqueda |= Q(fecha=fecha)
        resultados = resultados.filter(busqueda)
    if categoria_seleccionada.isdigit():
        resultados = resultados.filter(categoria_id=int(categoria_seleccionada))

    paginador = Paginator(resultados.order_by("-fecha", "-pk"), 10)
    pagina = paginador.get_page(request.GET.get("page"))
    total_mes = ingresos_usuario.filter(fecha__gte=inicio_mes, fecha__lt=siguiente_mes).aggregate(
        total=Sum("cantidad")
    )["total"] or ZERO
    cantidad_mes = ingresos_usuario.filter(fecha__gte=inicio_mes, fecha__lt=siguiente_mes).count()
    promedio_mes = total_mes / cantidad_mes if cantidad_mes else ZERO
    ultimo = ingresos_usuario.order_by("-fecha", "-pk").first()

    return render(
        request,
        "finanzas/ingresos_lista.html",
        {
            "pagina": pagina,
            "consulta": consulta,
            "categoria_seleccionada": categoria_seleccionada,
            "categorias": Categoria.objects.filter(usuario=usuario, tipo=Categoria.Tipo.INGRESO),
            "total_mes": total_mes,
            "promedio_mes": promedio_mes,
            "cantidad_mes": cantidad_mes,
            "ultimo": ultimo,
        },
    )


@login_required
def crear_ingreso(request):
    form = IngresoForm(request.POST or None, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "El ingreso se registró correctamente.")
        return redirect("ingresos")
    return render(request, "finanzas/ingreso_formulario.html", {"form": form, "modo": "nuevo"})


@login_required
def editar_ingreso(request, pk):
    ingreso = get_object_or_404(Ingreso, pk=pk, usuario=request.user)
    form = IngresoForm(request.POST or None, instance=ingreso, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "El ingreso se actualizó correctamente.")
        return redirect("ingresos")
    return render(
        request,
        "finanzas/ingreso_formulario.html",
        {"form": form, "modo": "editar", "ingreso": ingreso},
    )


@login_required
def eliminar_ingreso(request, pk):
    ingreso = get_object_or_404(Ingreso, pk=pk, usuario=request.user)
    if request.method == "POST":
        ingreso.delete()
        messages.success(request, "El ingreso se eliminó correctamente.")
        return redirect("ingresos")
    return render(request, "finanzas/ingreso_eliminar.html", {"ingreso": ingreso})
