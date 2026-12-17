"""Arranca exclusivamente la demostración local del Módulo 1."""

import os
from pathlib import Path
from secrets import token_urlsafe

import django
from django.core.management import call_command
from django.http import FileResponse
from django.urls import path
from django.views.static import serve


FRONTEND = Path("/demo/frontend")
urlpatterns = []


def configurar_demo():
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    for variable in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"):
        os.environ.setdefault(variable, "demo-temporal")

    from config import settings

    settings.DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }}
    settings.ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
    settings.SECRET_KEY = token_urlsafe(48)
    settings.DEBUG = False
    settings.ROOT_URLCONF = __name__
    settings.SESSION_COOKIE_NAME = "fcc_demo_session"
    settings.CSRF_COOKIE_NAME = "fcc_demo_csrf"
    settings.SESSION_EXPIRE_AT_BROWSER_CLOSE = True
    django.setup()


def preparar_datos():
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Permission
    from disponibilidad.models import Asignatura, Convocado, Docente, Periodo, Recopilacion

    usuarios = get_user_model().objects
    clave_docente = token_urlsafe(12)
    clave_responsable = token_urlsafe(12)
    cuenta_docente = usuarios.create_user("demo_docente", password=clave_docente)
    cuenta_responsable = usuarios.create_user("demo_responsable", password=clave_responsable)
    cuenta_responsable.user_permissions.add(*Permission.objects.filter(
        content_type__app_label="disponibilidad",
        codename__in=["view_convocado", "change_recopilacion"],
    ))

    periodo = Periodo.objects.create(codigo="DEMO-2026-II", denominacion="2026-II · Demostración temporal")
    recopilacion = Recopilacion.objects.create(periodo=periodo, estado=Recopilacion.Estado.ABIERTA)
    docente = Docente.objects.create(usuario=cuenta_docente, codigo="FCC-DEMO", nombres="Docente de demostración")
    Convocado.objects.create(recopilacion=recopilacion, docente=docente)
    asignaturas = Asignatura.objects.bulk_create([
        Asignatura(codigo="DEMO-01", denominacion="Contabilidad General"),
        Asignatura(codigo="DEMO-02", denominacion="Costos y Presupuestos"),
        Asignatura(codigo="DEMO-03", denominacion="Auditoría Financiera"),
        Asignatura(codigo="DEMO-04", denominacion="Tributación"),
        Asignatura(codigo="DEMO-05", denominacion="Contabilidad de Gestión"),
    ])
    periodo.asignaturas_ofertadas.add(*asignaturas)
    return clave_docente, clave_responsable


def pagina(request):
    return FileResponse((FRONTEND / "index.html").open("rb"), content_type="text/html; charset=utf-8")


def recurso(request, archivo, carpeta):
    return serve(request, archivo, document_root=FRONTEND / carpeta)


def main():
    if not (FRONTEND / "index.html").is_file():
        raise SystemExit("Falta el frontend compilado de la demostración.")
    configurar_demo()

    from config.urls import urlpatterns as rutas_proyecto

    rutas_disponibilidad = ("api/estado/", "api/sesion/", "api/disponibilidad/", "api/gestion/")
    urlpatterns.extend(ruta for ruta in rutas_proyecto if str(ruta.pattern).startswith(rutas_disponibilidad))
    urlpatterns.extend([
        path("", pagina),
        path("login", pagina),
        path("disponibilidad", pagina),
        path("assets/<path:archivo>", recurso, {"carpeta": "assets"}),
        path("identidad/<path:archivo>", recurso, {"carpeta": "identidad"}),
    ])

    call_command("migrate", verbosity=0, interactive=False)
    clave_docente, clave_responsable = preparar_datos()
    print(f"Docente: demo_docente / {clave_docente}")
    print(f"Responsable: demo_responsable / {clave_responsable}")
    # SQLite :memory: necesita conservar la conexión que creó los datos.
    call_command("runserver", "0.0.0.0:8000", use_reloader=False, use_threading=False)


if __name__ == "__main__":
    main()
