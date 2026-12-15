from datetime import date, datetime, timedelta
import csv
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.formats import date_format

from apps.usuarios.models import Categoria, Gasto, Ingreso

from .forms import CategoriaForm, GastoForm, IngresoForm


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


def _rango_periodo(hoy, periodo):
    if periodo == "semanal":
        inicio = hoy - timedelta(days=hoy.weekday())
        return inicio, inicio + timedelta(days=7)
    if periodo == "anual":
        inicio = date(hoy.year, 1, 1)
        return inicio, date(hoy.year + 1, 1, 1)
    inicio = hoy.replace(day=1)
    return inicio, _primer_dia_mes_siguiente(hoy)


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
    saldo_mes = ingresos_mes_total - gastos_mes_total
    tasa_ahorro = round(saldo_mes * 100 / ingresos_mes_total) if ingresos_mes_total > 0 else 0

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
             "tipo": "Ingreso", "cantidad": ingreso.cantidad, "es_ingreso": True, "pk": ingreso.pk,
             "consultar_url": "consultar_ingreso", "editar_url": "editar_ingreso", "eliminar_url": "eliminar_ingreso"}
        )
    for gasto in gastos_usuario.select_related("categoria").order_by("-fecha", "-pk")[:8]:
        recientes.append(
            {"fecha": gasto.fecha, "descripcion": gasto.descripcion, "categoria": gasto.categoria.nombre,
             "tipo": "Gasto", "cantidad": gasto.cantidad, "es_ingreso": False, "pk": gasto.pk,
             "consultar_url": "consultar_gasto", "editar_url": "editar_gasto", "eliminar_url": "eliminar_gasto"}
        )
    recientes.sort(key=lambda movimiento: (movimiento["fecha"], movimiento["pk"]), reverse=True)

    contexto = {
        "total_ingresos": total_ingresos,
        "total_gastos": total_gastos,
        "saldo": saldo,
        "saldo_mes": saldo_mes,
        "tasa_ahorro": tasa_ahorro,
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
def consultar_ingreso(request, pk):
    ingreso = get_object_or_404(
        Ingreso.objects.select_related("categoria"), pk=pk, usuario=request.user
    )
    return render(request, "finanzas/ingreso_detalle.html", {"ingreso": ingreso})


@login_required
def eliminar_ingreso(request, pk):
    ingreso = get_object_or_404(Ingreso, pk=pk, usuario=request.user)
    if request.method == "POST":
        ingreso.delete()
        messages.success(request, "El ingreso se eliminó correctamente.")
        return redirect("ingresos")
    return render(request, "finanzas/ingreso_eliminar.html", {"ingreso": ingreso})


@login_required
def lista_gastos(request):
    usuario = request.user
    gastos_usuario = Gasto.objects.filter(usuario=usuario).select_related("categoria")
    consulta = request.GET.get("q", "").strip()
    categoria_seleccionada = request.GET.get("categoria", "").strip()
    resultados = gastos_usuario
    if consulta:
        busqueda = Q(descripcion__icontains=consulta) | Q(categoria__nombre__icontains=consulta)
        fecha = _fecha_busqueda(consulta)
        if fecha:
            busqueda |= Q(fecha=fecha)
        resultados = resultados.filter(busqueda)
    if categoria_seleccionada.isdigit():
        resultados = resultados.filter(categoria_id=int(categoria_seleccionada))
    pagina = Paginator(resultados.order_by("-fecha", "-pk"), 10).get_page(request.GET.get("page"))
    hoy = timezone.localdate()
    inicio_mes = hoy.replace(day=1)
    siguiente_mes = _primer_dia_mes_siguiente(hoy)
    gastos_mes = gastos_usuario.filter(fecha__gte=inicio_mes, fecha__lt=siguiente_mes)
    total_mes = gastos_mes.aggregate(total=Sum("cantidad"))["total"] or ZERO
    cantidad_mes = gastos_mes.count()
    return render(request, "finanzas/gastos_lista.html", {
        "pagina": pagina,
        "consulta": consulta,
        "categoria_seleccionada": categoria_seleccionada,
        "categorias": Categoria.objects.filter(usuario=usuario, tipo=Categoria.Tipo.GASTO),
        "total_mes": total_mes,
        "cantidad_mes": cantidad_mes,
        "promedio_mes": total_mes / cantidad_mes if cantidad_mes else ZERO,
        "ultimo": gastos_usuario.order_by("-fecha", "-pk").first(),
    })


@login_required
def crear_gasto(request):
    form = GastoForm(request.POST or None, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "El gasto se registró correctamente.")
        return redirect("gastos")
    return render(request, "finanzas/gasto_formulario.html", {
        "form": form,
        "modo": "nuevo",
        "sin_categorias": not form.fields["categoria"].queryset.exists(),
    })


@login_required
def consultar_gasto(request, pk):
    gasto = get_object_or_404(Gasto.objects.select_related("categoria"), pk=pk, usuario=request.user)
    return render(request, "finanzas/gasto_detalle.html", {"gasto": gasto})


@login_required
def editar_gasto(request, pk):
    gasto = get_object_or_404(Gasto, pk=pk, usuario=request.user)
    form = GastoForm(request.POST or None, instance=gasto, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "El gasto se actualizó correctamente.")
        return redirect("gastos")
    return render(request, "finanzas/gasto_formulario.html", {
        "form": form,
        "modo": "editar",
        "gasto": gasto,
        "sin_categorias": not form.fields["categoria"].queryset.exists(),
    })


@login_required
def eliminar_gasto(request, pk):
    gasto = get_object_or_404(Gasto, pk=pk, usuario=request.user)
    if request.method == "POST":
        gasto.delete()
        messages.success(request, "El gasto se eliminó correctamente.")
        return redirect("gastos")
    return render(request, "finanzas/gasto_eliminar.html", {"gasto": gasto})


@login_required
def lista_categorias(request):
    colores = ["mint", "cyan", "blue", "orange", "purple", "rose"]
    busqueda = request.GET.get("q", "").strip()
    tipo_seleccionado = request.GET.get("tipo", "").strip().upper()
    if tipo_seleccionado not in {Categoria.Tipo.GASTO, Categoria.Tipo.INGRESO}:
        tipo_seleccionado = ""
    consulta = Categoria.objects.filter(usuario=request.user)
    if busqueda:
        consulta = consulta.filter(nombre__icontains=busqueda)
    if tipo_seleccionado:
        consulta = consulta.filter(tipo=tipo_seleccionado)
    categorias = list(
        consulta
        .annotate(
            ingresos_count=Count("ingresos", distinct=True),
            gastos_count=Count("gastos", distinct=True),
            ingresos_total=Sum("ingresos__cantidad"),
            gastos_total=Sum("gastos__cantidad"),
        )
        .order_by("tipo", "nombre")
    )
    maximo = max(
        [
            (categoria.ingresos_total or ZERO)
            if categoria.tipo == Categoria.Tipo.INGRESO
            else (categoria.gastos_total or ZERO)
            for categoria in categorias
        ],
        default=ZERO,
    )
    for indice, categoria in enumerate(categorias):
        categoria.color = colores[indice % len(colores)]
        if categoria.tipo == Categoria.Tipo.INGRESO:
            categoria.movimientos_count = categoria.ingresos_count
            categoria.total = categoria.ingresos_total or ZERO
        else:
            categoria.movimientos_count = categoria.gastos_count
            categoria.total = categoria.gastos_total or ZERO
        categoria.progreso = int(categoria.total * 100 / maximo) if maximo else 0
    return render(request, "finanzas/categorias_lista.html", {
        "categorias_ingreso": [c for c in categorias if c.tipo == Categoria.Tipo.INGRESO],
        "categorias_gasto": [c for c in categorias if c.tipo == Categoria.Tipo.GASTO],
        "busqueda": busqueda,
        "tipo_seleccionado": tipo_seleccionado,
        "sin_resultados": not categorias,
    })


@login_required
def crear_categoria(request):
    form = CategoriaForm(request.POST or None, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except (IntegrityError, ValidationError):
            form.add_error("nombre", "Ya existe una categoría con ese nombre y tipo en tu cuenta.")
        else:
            messages.success(request, "La categoría se creó correctamente.")
            return redirect("categorias")
    return render(request, "finanzas/categoria_formulario.html", {"form": form, "modo": "nueva"})


@login_required
def consultar_categoria(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk, usuario=request.user)
    movimientos = (
        categoria.ingresos.all().order_by("-fecha", "-pk")
        if categoria.tipo == Categoria.Tipo.INGRESO
        else categoria.gastos.all().order_by("-fecha", "-pk")
    )
    return render(request, "finanzas/categoria_detalle.html", {
        "categoria": categoria,
        "cantidad": movimientos.count(),
        "total": movimientos.aggregate(total=Sum("cantidad"))["total"] or ZERO,
        "ultimos_movimientos": movimientos[:10],
        "editar_url": "editar_categoria",
        "eliminar_url": "eliminar_categoria",
    })


@login_required
def editar_categoria(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk, usuario=request.user)
    form = CategoriaForm(request.POST or None, instance=categoria, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except (IntegrityError, ValidationError):
            form.add_error("nombre", "Ya existe una categoría con ese nombre y tipo en tu cuenta.")
        else:
            messages.success(request, "La categoría se actualizó correctamente.")
            return redirect("categorias")
    return render(request, "finanzas/categoria_formulario.html", {"form": form, "modo": "editar", "categoria": categoria})


@login_required
def eliminar_categoria(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk, usuario=request.user)
    usada = categoria.ingresos.exists() or categoria.gastos.exists()
    if request.method == "POST" and not usada:
        categoria.delete()
        messages.success(request, "La categoría se eliminó correctamente.")
        return redirect("categorias")
    return render(request, "finanzas/categoria_eliminar.html", {"categoria": categoria, "usada": usada})


@login_required
def lista_movimientos(request):
    usuario = request.user
    consulta = request.GET.get("q", "").strip()
    tipo = request.GET.get("tipo", "").strip()
    categoria_id = request.GET.get("categoria", "").strip()
    desde = _fecha_busqueda(request.GET.get("desde", "").strip())
    hasta = _fecha_busqueda(request.GET.get("hasta", "").strip())
    if tipo not in {"ingreso", "gasto"}:
        tipo = ""
    ingresos = Ingreso.objects.filter(usuario=usuario).select_related("categoria")
    gastos = Gasto.objects.filter(usuario=usuario).select_related("categoria")
    if consulta:
        filtro = Q(descripcion__icontains=consulta) | Q(categoria__nombre__icontains=consulta)
        fecha = _fecha_busqueda(consulta)
        if fecha:
            filtro |= Q(fecha=fecha)
        ingresos, gastos = ingresos.filter(filtro), gastos.filter(filtro)
    if desde:
        ingresos, gastos = ingresos.filter(fecha__gte=desde), gastos.filter(fecha__gte=desde)
    if hasta:
        ingresos, gastos = ingresos.filter(fecha__lte=hasta), gastos.filter(fecha__lte=hasta)
    if categoria_id.isdigit():
        ingresos, gastos = ingresos.filter(categoria_id=int(categoria_id)), gastos.filter(categoria_id=int(categoria_id))
    if tipo == "ingreso":
        gastos = gastos.none()
    elif tipo == "gasto":
        ingresos = ingresos.none()
    movimientos = [
        {"pk": x.pk, "fecha": x.fecha, "descripcion": x.descripcion, "categoria": x.categoria,
         "tipo": "Ingreso", "cantidad": x.cantidad, "es_ingreso": True,
         "consultar_url": "consultar_ingreso", "editar_url": "editar_ingreso", "eliminar_url": "eliminar_ingreso"}
        for x in ingresos
    ] + [
        {"pk": x.pk, "fecha": x.fecha, "descripcion": x.descripcion, "categoria": x.categoria,
         "tipo": "Gasto", "cantidad": x.cantidad, "es_ingreso": False,
         "consultar_url": "consultar_gasto", "editar_url": "editar_gasto", "eliminar_url": "eliminar_gasto"}
        for x in gastos
    ]
    movimientos.sort(key=lambda x: (x["fecha"], x["pk"]), reverse=True)
    pagina = Paginator(movimientos, 12).get_page(request.GET.get("page"))
    return render(request, "finanzas/movimientos_lista.html", {
        "pagina": pagina, "consulta": consulta, "tipo_seleccionado": tipo,
        "categoria_seleccionada": categoria_id,
        "categorias_ingreso": Categoria.objects.filter(usuario=usuario, tipo=Categoria.Tipo.INGRESO).order_by("nombre"),
        "categorias_gasto": Categoria.objects.filter(usuario=usuario, tipo=Categoria.Tipo.GASTO).order_by("nombre"),
        "desde": request.GET.get("desde", ""), "hasta": request.GET.get("hasta", ""),
    })


@login_required
def resumen_financiero(request):
    usuario = request.user
    hoy = timezone.localdate()
    periodo = request.GET.get("periodo", "mensual")
    if periodo not in {"mensual", "anual"}:
        periodo = "mensual"
    inicio, fin = _rango_periodo(hoy, periodo)
    ingresos = Ingreso.objects.filter(usuario=usuario, fecha__gte=inicio, fecha__lt=fin)
    gastos = Gasto.objects.filter(usuario=usuario, fecha__gte=inicio, fecha__lt=fin)
    total_ingresos = ingresos.aggregate(total=Sum("cantidad"))["total"] or ZERO
    total_gastos = gastos.aggregate(total=Sum("cantidad"))["total"] or ZERO
    ahorro = total_ingresos - total_gastos
    tasa_ahorro = round(ahorro * 100 / total_ingresos) if total_ingresos else 0
    meses = _meses_recientes(hoy, 6)
    inicio_grafica = meses[0]
    series_ingresos = {
        (x["fecha__year"], x["fecha__month"]): x["total"]
        for x in Ingreso.objects.filter(usuario=usuario, fecha__gte=inicio_grafica, fecha__lt=fin)
        .values("fecha__year", "fecha__month").annotate(total=Sum("cantidad"))
    }
    series_gastos = {
        (x["fecha__year"], x["fecha__month"]): x["total"]
        for x in Gasto.objects.filter(usuario=usuario, fecha__gte=inicio_grafica, fecha__lt=fin)
        .values("fecha__year", "fecha__month").annotate(total=Sum("cantidad"))
    }
    maximo = max([*series_ingresos.values(), *series_gastos.values(), ZERO]) or Decimal("1")
    grafica = [{"etiqueta": date_format(m, "M"),
                "ingresos_pct": int(series_ingresos.get((m.year, m.month), ZERO) * 100 / maximo),
                "gastos_pct": int(series_gastos.get((m.year, m.month), ZERO) * 100 / maximo)} for m in meses]
    distribucion = list(Categoria.objects.filter(usuario=usuario, tipo=Categoria.Tipo.GASTO)
        .annotate(total=Sum("gastos__cantidad", filter=Q(gastos__fecha__gte=inicio, gastos__fecha__lt=fin)))
        .filter(total__gt=0).order_by("-total")[:5])
    paleta = ["#318ed0", "#f4a64c", "#8b68dc", "#e96969", "#28b68a"]
    for i, cat in enumerate(distribucion):
        cat.color = paleta[i % len(paleta)]
        cat.porcentaje = round(cat.total * 100 / total_gastos) if total_gastos else 0
    segmentos = []
    acumulado = 0
    for cat in distribucion:
        siguiente = min(acumulado + (cat.total * 100 / total_gastos if total_gastos else 0), 100)
        segmentos.append(f"{cat.color} {acumulado:.2f}% {siguiente:.2f}%")
        acumulado = siguiente
    if acumulado < 100:
        segmentos.append(f"#e9eef5 {acumulado:.2f}% 100%")
    return render(request, "finanzas/resumen_financiero.html", {
        "periodo": periodo, "total_ingresos": total_ingresos, "total_gastos": total_gastos,
        "ahorro": ahorro, "tasa_ahorro": tasa_ahorro, "grafica": grafica,
        "distribucion": distribucion, "total_movimientos": ingresos.count() + gastos.count(),
        "donut_style": f"conic-gradient({', '.join(segmentos)})" if segmentos else "#e9eef5",
    })


@login_required
def reportes(request):
    usuario = request.user
    periodo = request.GET.get("periodo", "mensual")
    if periodo not in {"semanal", "mensual", "anual"}:
        periodo = "mensual"
    hoy = timezone.localdate()
    inicio, fin = _rango_periodo(hoy, periodo)
    ingresos = Ingreso.objects.filter(usuario=usuario, fecha__gte=inicio, fecha__lt=fin).select_related("categoria")
    gastos = Gasto.objects.filter(usuario=usuario, fecha__gte=inicio, fecha__lt=fin).select_related("categoria")
    categoria_id = request.GET.get("categoria", "").strip()
    if categoria_id:
        categoria = Categoria.objects.filter(pk=categoria_id, usuario=usuario).first()
        if categoria:
            ingresos, gastos = ingresos.filter(categoria=categoria), gastos.filter(categoria=categoria)
        else:
            ingresos, gastos = ingresos.none(), gastos.none()
    total_ingresos = ingresos.aggregate(total=Sum("cantidad"))["total"] or ZERO
    total_gastos = gastos.aggregate(total=Sum("cantidad"))["total"] or ZERO
    movimientos = [{"fecha": x.fecha, "descripcion": x.descripcion, "categoria": x.categoria.nombre,
                    "tipo": "Ingreso", "cantidad": x.cantidad, "es_ingreso": True} for x in ingresos]
    movimientos += [{"fecha": x.fecha, "descripcion": x.descripcion, "categoria": x.categoria.nombre,
                     "tipo": "Gasto", "cantidad": x.cantidad, "es_ingreso": False} for x in gastos]
    movimientos.sort(key=lambda x: x["fecha"], reverse=True)
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="reporte-{periodo}.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(["Fecha", "Descripción", "Categoría", "Tipo", "Monto"])
        for movimiento in movimientos:
            writer.writerow([movimiento["fecha"].strftime("%d/%m/%Y"), movimiento["descripcion"],
                             movimiento["categoria"], movimiento["tipo"], movimiento["cantidad"]])
        return response
    grupos = {}
    for movimiento in movimientos:
        fecha = movimiento["fecha"]
        clave = fecha.strftime("%Y-%m") if periodo == "anual" else fecha.isoformat()
        etiqueta = date_format(fecha, "M") if periodo == "anual" else date_format(fecha, "j M")
        grupo = grupos.setdefault(clave, {"etiqueta": etiqueta, "ingresos": ZERO, "gastos": ZERO})
        grupo["ingresos" if movimiento["es_ingreso"] else "gastos"] += movimiento["cantidad"]
    grupos = [grupos[clave] for clave in sorted(grupos)]
    maximo = max([max(g["ingresos"], g["gastos"]) for g in grupos], default=ZERO) or Decimal("1")
    for grupo in grupos:
        grupo["ingresos_pct"] = int(grupo["ingresos"] * 100 / maximo)
        grupo["gastos_pct"] = int(grupo["gastos"] * 100 / maximo)
    return render(request, "finanzas/reportes.html", {
        "periodo": periodo, "total_ingresos": total_ingresos, "total_gastos": total_gastos,
        "resultado_neto": total_ingresos - total_gastos, "movimientos": movimientos,
        "grafica": grupos,
        "mayor_ingreso": max((m["cantidad"] for m in movimientos if m["es_ingreso"]), default=ZERO),
        "mayor_gasto": max((m["cantidad"] for m in movimientos if not m["es_ingreso"]), default=ZERO),
        "cantidad_movimientos": len(movimientos),
        "promedio_diario": (total_gastos / max((hoy - inicio).days + 1, 1)),
        "categorias": Categoria.objects.filter(usuario=usuario).order_by("tipo", "nombre"),
        "categoria_seleccionada": categoria_id,
    })
