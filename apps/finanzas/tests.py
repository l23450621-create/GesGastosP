import csv
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.test import RequestFactory
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.usuarios.models import Categoria, Gasto, Ingreso
from config.middleware import DatabaseUnavailableMiddleware


class CasosDeUsoFinanzasTests(TestCase):
    """Comprobaciones automatizadas de los 40 casos CU-13 a CU-17 del PDF."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.usuario = Usuario.objects.create_user(
            email="qa@example.test", username="qa", nombre_completo="Usuario QA", password="QaPassword123!"
        )
        cls.otro_usuario = Usuario.objects.create_user(
            email="otro@example.test", username="otro", nombre_completo="Otro QA", password="QaPassword123!"
        )
        cls.ingreso_cat = Categoria.objects.create(usuario=cls.usuario, nombre="Salario", tipo=Categoria.Tipo.INGRESO)
        cls.gasto_cat = Categoria.objects.create(usuario=cls.usuario, nombre="Comida", tipo=Categoria.Tipo.GASTO)
        cls.ingreso_cat_otro = Categoria.objects.create(usuario=cls.otro_usuario, nombre="Otro ingreso", tipo=Categoria.Tipo.INGRESO)
        cls.gasto_cat_otro = Categoria.objects.create(usuario=cls.otro_usuario, nombre="Otro gasto", tipo=Categoria.Tipo.GASTO)

    def setUp(self):
        self.client.force_login(self.usuario)
        self.hoy = timezone.localdate()

    def crear_ingreso(self, **kwargs):
        datos = {"usuario": self.usuario, "categoria": self.ingreso_cat, "cantidad": Decimal("1000.00"),
                 "fecha": self.hoy, "descripcion": "Sueldo"}
        datos.update(kwargs)
        return Ingreso.objects.create(**datos)

    def crear_gasto(self, **kwargs):
        datos = {"usuario": self.usuario, "categoria": self.gasto_cat, "cantidad": Decimal("250.00"),
                 "fecha": self.hoy, "descripcion": "Despensa"}
        datos.update(kwargs)
        return Gasto.objects.create(**datos)

    # CU-13: modificar categoría (CP-01 a CP-06 y CP-FA01 a CP-FA04)
    def test_cu13_cp01_modificar_nombre(self):
        r = self.client.post(reverse("editar_categoria", args=[self.gasto_cat.pk]), {"nombre": "Hogar", "tipo": "GASTO"})
        self.assertRedirects(r, reverse("categorias"))
        self.gasto_cat.refresh_from_db()
        self.assertEqual(self.gasto_cat.nombre, "Hogar")

    def test_cu13_cp02_cambiar_tipo_sin_duplicado(self):
        categoria = Categoria.objects.create(usuario=self.usuario, nombre="Temporal", tipo="GASTO")
        r = self.client.post(reverse("editar_categoria", args=[categoria.pk]), {"nombre": "Temporal", "tipo": "INGRESO"})
        self.assertRedirects(r, reverse("categorias"))
        categoria.refresh_from_db()
        self.assertEqual(categoria.tipo, "INGRESO")

    def test_cu13_cp03_modificar_nombre_y_tipo(self):
        categoria = Categoria.objects.create(usuario=self.usuario, nombre="Temporal", tipo="GASTO")
        r = self.client.post(reverse("editar_categoria", args=[categoria.pk]), {"nombre": "Extra", "tipo": "INGRESO"})
        self.assertRedirects(r, reverse("categorias"))
        categoria.refresh_from_db()
        self.assertEqual((categoria.nombre, categoria.tipo), ("Extra", "INGRESO"))

    def test_cu13_cp04_modificar_categoria_ingreso(self):
        r = self.client.post(reverse("editar_categoria", args=[self.ingreso_cat.pk]), {"nombre": "Nómina", "tipo": "INGRESO"})
        self.assertRedirects(r, reverse("categorias"))
        self.ingreso_cat.refresh_from_db()
        self.assertEqual(self.ingreso_cat.nombre, "Nómina")

    def test_cu13_cp05_modificar_categoria_gasto(self):
        r = self.client.post(reverse("editar_categoria", args=[self.gasto_cat.pk]), {"nombre": "Hogar", "tipo": "GASTO"})
        self.assertRedirects(r, reverse("categorias"))
        self.gasto_cat.refresh_from_db()
        self.assertEqual(self.gasto_cat.nombre, "Hogar")

    def test_cu13_cp06_confirma_cambios(self):
        r = self.client.post(reverse("editar_categoria", args=[self.gasto_cat.pk]), {"nombre": "Hogar", "tipo": "GASTO"}, follow=True)
        self.assertContains(r, "La categoría se actualizó correctamente.")

    def test_cu13_fa01_nombre_vacio_no_guarda(self):
        r = self.client.post(reverse("editar_categoria", args=[self.gasto_cat.pk]), {"nombre": "   ", "tipo": "GASTO"})
        self.assertEqual(r.status_code, 200)
        self.gasto_cat.refresh_from_db()
        self.assertEqual(self.gasto_cat.nombre, "Comida")

    def test_cu13_fa02_nombre_duplicado_no_guarda(self):
        Categoria.objects.create(usuario=self.usuario, nombre="Hogar", tipo="GASTO")
        r = self.client.post(reverse("editar_categoria", args=[self.gasto_cat.pk]), {"nombre": " hogar ", "tipo": "GASTO"})
        self.assertContains(r, "Ya existe una categoría")
        self.gasto_cat.refresh_from_db()
        self.assertEqual(self.gasto_cat.nombre, "Comida")

    def test_cu13_fa03_cancelar_no_modifica(self):
        r = self.client.get(reverse("categorias"))
        self.assertEqual(r.status_code, 200)
        self.gasto_cat.refresh_from_db()
        self.assertEqual(self.gasto_cat.nombre, "Comida")

    def test_cu13_fa04_categoria_inexistente(self):
        self.assertEqual(self.client.get(reverse("editar_categoria", args=[99999])).status_code, 404)

    # CU-14: eliminar categoría (CP-01 a CP-06 y CP-FA01 a CP-FA04)
    def test_cu14_cp01_eliminar_categoria_sin_movimientos(self):
        r = self.client.post(reverse("eliminar_categoria", args=[self.gasto_cat.pk]), follow=True)
        self.assertRedirects(r, reverse("categorias"))
        self.assertFalse(Categoria.objects.filter(pk=self.gasto_cat.pk).exists())

    def test_cu14_cp02_eliminar_categoria_ingreso_vacia(self):
        self.client.post(reverse("eliminar_categoria", args=[self.ingreso_cat.pk]))
        self.assertFalse(Categoria.objects.filter(pk=self.ingreso_cat.pk).exists())

    def test_cu14_cp03_eliminar_categoria_gasto_vacia(self):
        self.client.post(reverse("eliminar_categoria", args=[self.gasto_cat.pk]))
        self.assertFalse(Categoria.objects.filter(pk=self.gasto_cat.pk).exists())

    def test_cu14_cp04_eliminada_desaparece_de_lista(self):
        self.client.post(reverse("eliminar_categoria", args=[self.gasto_cat.pk]))
        r = self.client.get(reverse("categorias"))
        self.assertNotContains(r, "Comida")

    def test_cu14_cp05_solo_elimina_categoria_seleccionada(self):
        otra = Categoria.objects.create(usuario=self.usuario, nombre="Otra", tipo="GASTO")
        self.client.post(reverse("eliminar_categoria", args=[self.gasto_cat.pk]))
        self.assertTrue(Categoria.objects.filter(pk=otra.pk).exists())

    def test_cu14_cp06_confirma_eliminacion_permitida(self):
        r = self.client.post(reverse("eliminar_categoria", args=[self.gasto_cat.pk]), follow=True)
        self.assertContains(r, "La categoría se eliminó correctamente.")

    def test_cu14_fa01_cancelar_con_get_conserva_categoria(self):
        self.client.get(reverse("eliminar_categoria", args=[self.gasto_cat.pk]))
        self.assertTrue(Categoria.objects.filter(pk=self.gasto_cat.pk).exists())

    def test_cu14_fa02_categoria_con_ingresos_no_se_elimina(self):
        self.crear_ingreso()
        r = self.client.post(reverse("eliminar_categoria", args=[self.ingreso_cat.pk]))
        self.assertContains(r, "No se puede eliminar", status_code=200)
        self.assertTrue(Categoria.objects.filter(pk=self.ingreso_cat.pk).exists())

    def test_cu14_fa03_categoria_con_gastos_no_se_elimina(self):
        self.crear_gasto()
        r = self.client.post(reverse("eliminar_categoria", args=[self.gasto_cat.pk]))
        self.assertContains(r, "No se puede eliminar", status_code=200)
        self.assertTrue(Categoria.objects.filter(pk=self.gasto_cat.pk).exists())

    def test_cu14_fa04_sin_seleccion_no_elimina(self):
        self.client.get(reverse("categorias"))
        self.assertTrue(Categoria.objects.filter(pk=self.gasto_cat.pk).exists())

    # CU-15: consultar movimientos (CP-01 a CP-06 y CP-FA01 a CP-FA04)
    def test_cu15_cp01_muestra_ingresos_y_gastos_conjuntos(self):
        self.crear_ingreso()
        self.crear_gasto()
        r = self.client.get(reverse("movimientos"))
        self.assertEqual(r.context["pagina"].paginator.count, 2)

    def test_cu15_cp02_filtra_ingresos(self):
        self.crear_ingreso(); self.crear_gasto()
        r = self.client.get(reverse("movimientos"), {"tipo": "ingreso"})
        self.assertEqual(r.context["pagina"].paginator.count, 1)
        self.assertEqual(r.context["pagina"][0]["tipo"], "Ingreso")

    def test_cu15_cp03_filtra_gastos(self):
        self.crear_ingreso(); self.crear_gasto()
        r = self.client.get(reverse("movimientos"), {"tipo": "gasto"})
        self.assertEqual(r.context["pagina"].paginator.count, 1)
        self.assertEqual(r.context["pagina"][0]["tipo"], "Gasto")

    def test_cu15_cp04_filtra_por_rango_fecha(self):
        self.crear_gasto(fecha=self.hoy - timedelta(days=10))
        self.crear_ingreso(fecha=self.hoy)
        r = self.client.get(reverse("movimientos"), {"desde": self.hoy.isoformat(), "hasta": self.hoy.isoformat()})
        self.assertEqual(r.context["pagina"].paginator.count, 1)

    def test_cu15_cp05_filtra_por_categoria(self):
        self.crear_gasto(); self.crear_ingreso()
        r = self.client.get(reverse("movimientos"), {"categoria": self.gasto_cat.pk})
        self.assertEqual(r.context["pagina"].paginator.count, 1)
        self.assertEqual(r.context["pagina"][0]["categoria"], self.gasto_cat)

    def test_cu15_selector_separa_categorias_por_tipo(self):
        r = self.client.get(reverse("movimientos"))
        html = r.content.decode()
        self.assertIn('label="Categorías de ingreso"', html)
        self.assertIn('label="Categorías de gasto"', html)
        self.assertIn('data-category-type="ingreso"', html)
        self.assertIn('data-category-type="gasto"', html)

    def test_cu15_tipo_y_categoria_incompatibles_no_mezclan_resultados(self):
        self.crear_ingreso(); self.crear_gasto()
        r = self.client.get(reverse("movimientos"), {"tipo": "ingreso", "categoria": self.gasto_cat.pk})
        self.assertEqual(r.context["pagina"].paginator.count, 0)

    def test_cu15_cp06_muestra_datos_del_movimiento(self):
        self.crear_gasto()
        r = self.client.get(reverse("movimientos"))
        html = r.content.decode()
        self.assertIn("Despensa", html); self.assertIn("Comida", html); self.assertIn("Gasto", html)

    def test_cu15_fa01_rango_vacio_muestra_estado_vacio(self):
        r = self.client.get(reverse("movimientos"), {"desde": "2020-01-01", "hasta": "2020-01-02"})
        self.assertContains(r, "No hay movimientos")

    def test_cu15_fa02_categoria_sin_movimientos_no_muestra_otros(self):
        Categoria.objects.create(usuario=self.usuario, nombre="Vacía", tipo="GASTO")
        self.crear_gasto()
        vacia = Categoria.objects.get(nombre="Vacía")
        r = self.client.get(reverse("movimientos"), {"categoria": vacia.pk})
        self.assertEqual(r.context["pagina"].paginator.count, 0)

    def test_cu15_fa03_filtros_sin_coincidencias_vacios(self):
        self.crear_gasto()
        r = self.client.get(reverse("movimientos"), {"tipo": "ingreso", "categoria": self.gasto_cat.pk})
        self.assertEqual(r.context["pagina"].paginator.count, 0)

    def test_cu15_fa04_no_consulta_movimientos_de_otra_cuenta(self):
        Gasto.objects.create(usuario=self.otro_usuario, categoria=self.gasto_cat_otro, cantidad=50, fecha=self.hoy, descripcion="Privado")
        r = self.client.get(reverse("movimientos"))
        self.assertNotContains(r, "Privado")

    # CU-16: resumen financiero (CP-01 a CP-06 y CP-FA01 a CP-FA04)
    def test_cu16_cp01_suma_ingresos_gastos_y_saldo(self):
        self.crear_ingreso(cantidad=Decimal("1000")); self.crear_gasto(cantidad=Decimal("250"))
        r = self.client.get(reverse("resumen_financiero"))
        self.assertEqual(r.context["total_ingresos"], Decimal("1000"))
        self.assertEqual(r.context["total_gastos"], Decimal("250"))
        self.assertEqual(r.context["ahorro"], Decimal("750"))

    def test_cu16_cp02_suma_varios_ingresos(self):
        self.crear_ingreso(cantidad=Decimal("100")); self.crear_ingreso(cantidad=Decimal("200"), descripcion="Extra")
        self.assertEqual(self.client.get(reverse("resumen_financiero")).context["total_ingresos"], Decimal("300"))

    def test_cu16_cp03_suma_varios_gastos(self):
        self.crear_gasto(cantidad=Decimal("40")); self.crear_gasto(cantidad=Decimal("60"), descripcion="Taxi")
        self.assertEqual(self.client.get(reverse("resumen_financiero")).context["total_gastos"], Decimal("100"))

    def test_cu16_cp04_calcula_dinero_disponible(self):
        self.crear_ingreso(cantidad=Decimal("600")); self.crear_gasto(cantidad=Decimal("125"))
        self.assertEqual(self.client.get(reverse("resumen_financiero")).context["ahorro"], Decimal("475"))

    def test_cu16_cp05_muestra_saldo_positivo(self):
        self.crear_ingreso(cantidad=Decimal("600")); self.crear_gasto(cantidad=Decimal("125"))
        self.assertContains(self.client.get(reverse("resumen_financiero")), "Saldo positivo")

    def test_cu16_cp06_refleja_resumen_actualizado(self):
        self.crear_ingreso(); self.crear_gasto()
        self.crear_ingreso(cantidad=Decimal("500"), descripcion="Bono")
        self.assertEqual(self.client.get(reverse("resumen_financiero")).context["total_ingresos"], Decimal("1500"))

    def test_cu16_fa01_cuenta_sin_movimientos(self):
        r = self.client.get(reverse("resumen_financiero"))
        self.assertEqual(r.context["total_ingresos"], ZERO)
        self.assertEqual(r.context["total_gastos"], ZERO)

    def test_cu16_fa02_solo_ingresos(self):
        self.crear_ingreso()
        r = self.client.get(reverse("resumen_financiero"))
        self.assertEqual(r.context["total_ingresos"], Decimal("1000")); self.assertEqual(r.context["total_gastos"], ZERO)

    def test_cu16_fa03_solo_gastos(self):
        self.crear_gasto()
        r = self.client.get(reverse("resumen_financiero"))
        self.assertEqual(r.context["total_gastos"], Decimal("250")); self.assertEqual(r.context["total_ingresos"], ZERO)

    def test_cu16_fa04_no_incluye_datos_de_otra_cuenta(self):
        Ingreso.objects.create(usuario=self.otro_usuario, categoria=self.ingreso_cat_otro, cantidad=9999, fecha=self.hoy, descripcion="Ajeno")
        self.assertEqual(self.client.get(reverse("resumen_financiero")).context["total_ingresos"], ZERO)

    # CU-17: reportes (CP-01 a CP-06 y CP-FA01 a CP-FA04)
    def test_cu17_cp01_reporte_con_ingresos_y_gastos(self):
        self.crear_ingreso(); self.crear_gasto()
        r = self.client.get(reverse("reportes"))
        self.assertEqual(r.context["cantidad_movimientos"], 2)

    def test_cu17_cp02_reporte_filtrado_por_categoria(self):
        self.crear_ingreso(); self.crear_gasto()
        r = self.client.get(reverse("reportes"), {"categoria": self.gasto_cat.pk})
        self.assertEqual(r.context["cantidad_movimientos"], 1)
        self.assertEqual(r.context["movimientos"][0]["categoria"], "Comida")

    def test_cu17_cp03_cambia_periodo(self):
        self.crear_gasto(fecha=self.hoy - timedelta(days=40))
        self.crear_ingreso()
        r = self.client.get(reverse("reportes"), {"periodo": "mensual"})
        self.assertEqual(r.context["cantidad_movimientos"], 1)
        r = self.client.get(reverse("reportes"), {"periodo": "anual"})
        self.assertEqual(r.context["cantidad_movimientos"], 2)

    def test_cu17_cp04_tabla_muestra_registros(self):
        self.crear_gasto()
        self.assertContains(self.client.get(reverse("reportes")), "Despensa")

    def test_cu17_cp05_grafica_muestra_periodos(self):
        self.crear_gasto()
        r = self.client.get(reverse("reportes"))
        self.assertTrue(r.context["grafica"])

    def test_cu17_cp06_criterios_se_aplican_al_reporte(self):
        self.crear_ingreso(); self.crear_gasto()
        r = self.client.get(reverse("reportes"), {"periodo": "mensual", "categoria": self.ingreso_cat.pk})
        self.assertEqual(r.context["cantidad_movimientos"], 1)
        self.assertEqual(r.context["movimientos"][0]["tipo"], "Ingreso")

    def test_cu17_fa01_periodo_vacio_sin_datos_ajenos(self):
        r = self.client.get(reverse("reportes"), {"periodo": "semanal"})
        self.assertEqual(r.context["cantidad_movimientos"], 0)

    def test_cu17_fa02_categoria_sin_movimientos_muestra_vacio(self):
        vacia = Categoria.objects.create(usuario=self.usuario, nombre="Vacía", tipo="GASTO")
        self.crear_gasto()
        r = self.client.get(reverse("reportes"), {"categoria": vacia.pk})
        self.assertEqual(r.context["cantidad_movimientos"], 0)
        self.assertContains(r, "No hay movimientos")

    def test_cu17_fa03_sin_criterios_usa_periodo_predeterminado(self):
        self.crear_gasto()
        r = self.client.get(reverse("reportes"))
        self.assertEqual(r.context["periodo"], "mensual")
        self.assertEqual(r.context["cantidad_movimientos"], 1)

    def test_cu17_fa04_cancelar_no_modifica_registros(self):
        gasto = self.crear_gasto()
        self.client.get(reverse("reportes"), {"periodo": "anual"})
        self.assertTrue(Gasto.objects.filter(pk=gasto.pk).exists())

    def test_reporte_csv_respeta_filtros_y_contiene_encabezados(self):
        self.crear_ingreso(); self.crear_gasto()
        r = self.client.get(reverse("reportes"), {"periodo": "mensual", "categoria": self.gasto_cat.pk, "export": "csv"})
        self.assertEqual(r.status_code, 200)
        filas = list(csv.reader(StringIO(r.content.decode("utf-8-sig"))))
        self.assertEqual(filas[0], ["Fecha", "Descripción", "Categoría", "Tipo", "Monto"])
        self.assertEqual(len(filas), 2)


ZERO = Decimal("0.00")


class DatabaseUnavailableMiddlewareTests(TestCase):
    def test_operational_error_returns_safe_503_page(self):
        middleware = DatabaseUnavailableMiddleware(lambda request: None)
        request = RequestFactory().get("/ingresos/")
        exception = OperationalError("connection refused")
        with self.assertLogs("config.middleware", level="ERROR"):
            response = middleware.process_exception(request, exception)
        self.assertEqual(response.status_code, 503)
        self.assertIn("Servicio temporalmente fuera de servicio", response.content.decode("utf-8"))
        self.assertNotIn("connection refused", response.content.decode("utf-8"))
        self.assertEqual(response["Retry-After"], "60")
