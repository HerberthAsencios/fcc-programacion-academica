import json

from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import AsignaturaPreparacionForm, DocentePreparacionForm, PeriodoPreparacionForm
from .models import Asignatura, Auditoria, Convocado, Docente, Periodo, Recopilacion


def acceso_preparacion(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)
    permiso = "view_convocado" if request.method == "GET" else "change_recopilacion"
    if not request.user.has_perm(f"disponibilidad.{permiso}"):
        return JsonResponse({"error": "No tienes permiso para esta operación de preparación."}, status=403)
    return None


def recibir_json(request):
    if request.content_type != "application/json":
        return None, JsonResponse({"error": "Envía los datos como JSON."}, status=415)
    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, JsonResponse({"error": "JSON inválido."}, status=400)
    if not isinstance(datos, dict):
        return None, JsonResponse({"error": "Envía un objeto con los datos del formulario."}, status=400)
    return datos, None


def errores_formulario(formulario):
    return JsonResponse({
        "error": "Revisa los campos del formulario.",
        "campos": formulario.errors.get_json_data(),
    }, status=400)


def identificador_valido(valor):
    return type(valor) is int and 0 < valor <= 9_223_372_036_854_775_807


def registrar_preparacion(usuario, recopilacion, operacion, objeto, detalle):
    Auditoria.objects.create(
        usuario=usuario, periodo=recopilacion.periodo, operacion=operacion,
        objeto_tipo=objeto._meta.model_name, objeto_id=objeto.pk,
        detalle={"recopilacion_id": recopilacion.pk, **detalle},
    )


def datos_convocado(convocado):
    return {
        "id": convocado.pk, "docente_id": convocado.docente_id,
        "codigo": convocado.docente.codigo, "nombres": convocado.docente.nombres,
        "activo": convocado.activo, "tiene_cuenta": convocado.docente.usuario_id is not None,
    }


@never_cache
@require_http_methods(["GET"])
def referencias_preparacion(request):
    error = acceso_preparacion(request)
    if error is not None:
        return error
    return JsonResponse({
        "periodos": list(Periodo.objects.order_by("codigo").values(
            "id", "codigo", "denominacion", "activo", "recopilacion__id",
        )),
        "docentes": [
            {"id": docente.pk, "codigo": docente.codigo, "nombres": docente.nombres,
             "tiene_cuenta": docente.usuario_id is not None}
            for docente in Docente.objects.order_by("nombres", "codigo")
        ],
        "asignaturas": list(Asignatura.objects.order_by("denominacion", "codigo").values(
            "id", "codigo", "denominacion", "activo",
        )),
    })


@never_cache
@require_http_methods(["POST"])
def crear_recopilacion(request):
    error = acceso_preparacion(request)
    if error is not None:
        return error
    datos, error = recibir_json(request)
    if error is not None:
        return error
    existente = "periodo_id" in datos
    if existente:
        if set(datos) != {"periodo_id"} or not identificador_valido(datos["periodo_id"]):
            return JsonResponse({"error": "Selecciona un periodo válido."}, status=400)
    elif set(datos) != {"codigo", "denominacion"} or not all(isinstance(valor, str) for valor in datos.values()):
        return JsonResponse({"error": "Indica código y nombre del periodo."}, status=400)
    try:
        with transaction.atomic():
            if existente:
                periodo = Periodo.objects.select_for_update().filter(pk=datos["periodo_id"]).first()
                if periodo is None:
                    return JsonResponse({"error": "Periodo no encontrado."}, status=404)
            else:
                formulario = PeriodoPreparacionForm(datos)
                if not formulario.is_valid():
                    return errores_formulario(formulario)
                periodo = formulario.save()
            if Recopilacion.objects.filter(periodo=periodo).exists():
                return JsonResponse({"error": "El periodo ya tiene una recopilación."}, status=409)
            recopilacion = Recopilacion.objects.create(periodo=periodo)
            registrar_preparacion(request.user, recopilacion, "CREAR_RECOPILACION", recopilacion, {
                "periodo_id": periodo.pk, "codigo": periodo.codigo, "nuevo_periodo": not existente,
            })
    except IntegrityError:
        return JsonResponse({"error": "El periodo o su recopilación ya existe. Actualiza la consulta."}, status=409)
    return JsonResponse({"recopilacion": {
        "id": recopilacion.pk, "periodo": periodo.denominacion, "estado": recopilacion.estado,
    }}, status=201)


@never_cache
@require_http_methods(["GET", "POST"])
def preparar_convocados(request, recopilacion_id):
    error = acceso_preparacion(request)
    if error is not None:
        return error
    if request.method == "GET":
        if not Recopilacion.objects.filter(pk=recopilacion_id).exists():
            return JsonResponse({"error": "Recopilación no encontrada."}, status=404)
        registros = Convocado.objects.filter(recopilacion_id=recopilacion_id).select_related("docente").order_by("docente__nombres", "docente__codigo")
        return JsonResponse({"convocados": [datos_convocado(registro) for registro in registros]})

    datos, error = recibir_json(request)
    if error is not None:
        return error
    existente = "docente_id" in datos
    if existente:
        if set(datos) != {"docente_id"} or not identificador_valido(datos["docente_id"]):
            return JsonResponse({"error": "Selecciona un docente válido."}, status=400)
    elif not {"codigo", "nombres"} <= datos.keys() or datos.keys() - {"codigo", "nombres", "contacto"} or not all(isinstance(valor, str) for valor in datos.values()):
        return JsonResponse({"error": "Indica código y nombres del docente; el contacto es opcional."}, status=400)
    try:
        with transaction.atomic():
            recopilacion = Recopilacion.objects.select_for_update().filter(pk=recopilacion_id).first()
            if recopilacion is None:
                return JsonResponse({"error": "Recopilación no encontrada."}, status=404)
            if existente:
                docente = Docente.objects.filter(pk=datos["docente_id"]).first()
                if docente is None:
                    return JsonResponse({"error": "Docente no encontrado."}, status=404)
            else:
                formulario = DocentePreparacionForm(datos)
                if not formulario.is_valid():
                    return errores_formulario(formulario)
                docente = formulario.save()
                registrar_preparacion(request.user, recopilacion, "REGISTRAR_DOCENTE", docente, {"codigo": docente.codigo})
            if Convocado.objects.filter(recopilacion=recopilacion, docente=docente).exists():
                return JsonResponse({"error": "El docente ya figura en la convocatoria. Puedes reactivarlo si está inactivo."}, status=409)
            convocado = Convocado.objects.create(recopilacion=recopilacion, docente=docente)
            registrar_preparacion(request.user, recopilacion, "CONVOCAR_DOCENTE", convocado, {"codigo": docente.codigo})
    except IntegrityError:
        return JsonResponse({"error": "El docente o su convocatoria ya existe. Actualiza la consulta."}, status=409)
    return JsonResponse({"convocado": datos_convocado(convocado)}, status=201)


@never_cache
@require_http_methods(["PUT"])
def cambiar_convocado(request, recopilacion_id, convocado_id):
    error = acceso_preparacion(request)
    if error is not None:
        return error
    datos, error = recibir_json(request)
    if error is not None:
        return error
    if set(datos) != {"activo"} or type(datos["activo"]) is not bool:
        return JsonResponse({"error": "Indica si la convocatoria está activa."}, status=400)
    with transaction.atomic():
        recopilacion = Recopilacion.objects.select_for_update().filter(pk=recopilacion_id).first()
        if recopilacion is None:
            return JsonResponse({"error": "Recopilación no encontrada."}, status=404)
        convocado = Convocado.objects.select_related("docente").filter(pk=convocado_id, recopilacion=recopilacion).first()
        if convocado is None:
            return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
        if convocado.activo != datos["activo"]:
            anterior = convocado.activo
            convocado.activo = datos["activo"]
            convocado.save(update_fields=["activo"])
            registrar_preparacion(request.user, recopilacion, "CAMBIAR_CONVOCATORIA", convocado, {
                "codigo": convocado.docente.codigo, "activo_anterior": anterior, "activo": convocado.activo,
            })
    return JsonResponse({"convocado": datos_convocado(convocado)})


@never_cache
@require_http_methods(["POST"])
def registrar_asignatura(request, recopilacion_id):
    error = acceso_preparacion(request)
    if error is not None:
        return error
    datos, error = recibir_json(request)
    if error is not None:
        return error
    if set(datos) != {"codigo", "denominacion"} or not all(isinstance(valor, str) for valor in datos.values()):
        return JsonResponse({"error": "Indica código y nombre de la asignatura."}, status=400)
    try:
        with transaction.atomic():
            recopilacion = Recopilacion.objects.select_for_update().filter(pk=recopilacion_id).first()
            if recopilacion is None:
                return JsonResponse({"error": "Recopilación no encontrada."}, status=404)
            formulario = AsignaturaPreparacionForm(datos)
            if not formulario.is_valid():
                return errores_formulario(formulario)
            asignatura = formulario.save()
            registrar_preparacion(request.user, recopilacion, "REGISTRAR_ASIGNATURA", asignatura, {"codigo": asignatura.codigo})
    except IntegrityError:
        return JsonResponse({"error": "La asignatura ya existe. Actualiza la consulta."}, status=409)
    return JsonResponse({"asignatura": {
        "id": asignatura.pk, "codigo": asignatura.codigo, "denominacion": asignatura.denominacion, "activo": asignatura.activo,
    }}, status=201)
