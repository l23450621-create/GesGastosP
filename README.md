# Gestión de Gastos Personales

Aplicación web en Django para gestión de finanzas personales, con autenticación, dashboard e ingresos.

## Estructura del proyecto

```text
GesGastosP/
├── apps/
│   ├── finanzas/       # Dashboard y movimientos financieros
│   └── usuarios/       # Usuarios, autenticación y modelos
├── config/             # Configuración y puntos de entrada ASGI/WSGI
├── database/           # Archivos SQL auxiliares
├── static/             # CSS, imágenes y otros archivos estáticos
├── templates/          # Plantillas compartidas y organizadas por app
├── manage.py
└── requirements.txt
```

## Ejecutar localmente

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py runserver
```

Activa el entorno virtual antes de usar `python`; contiene `mysqlclient`, requerido para la conexión de Django con MariaDB. Si prefieres no activarlo, ejecuta directamente `.\.venv\Scripts\python.exe manage.py runserver`.

Abre `http://127.0.0.1:8000/` para iniciar sesión. El registro está en `http://127.0.0.1:8000/registro/`. Al registrarse, Django valida nombre, usuario, correo y contraseña; crea las categorías iniciales y almacena la contraseña con hash. El acceso acepta nombre de usuario o correo.

El inicio está en `/dashboard/`. Ingresos, gastos y categorías permiten registrar y administrar los movimientos de la cuenta autenticada. `/movimientos/` reúne ingresos y gastos con filtros por texto, tipo, categoría y fechas; `/resumen-financiero/` muestra indicadores y distribución por categoría; `/reportes/` ofrece periodos semanal, mensual y anual con descarga CSV.

## Base de datos

El esquema está en `apps/usuarios/models.py`; las migraciones inicial y de ajustes de requisitos están en `apps/usuarios/migrations/`. La segunda migración aplica límites de campos, cantidades positivas y categorías iniciales. Para usar MariaDB, configura `.env` y asegúrate de que el servicio MariaDB esté iniciado. Después, crea la base `gestion_gastos_personales` y aplica las migraciones:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
```

Si `DB_ENGINE` no está configurado como `mariadb`, Django usa SQLite para desarrollo de la interfaz.
