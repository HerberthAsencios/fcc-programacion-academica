import json
import csv
import unicodedata
from hashlib import sha256
from itertools import count

from django.db import transaction
from django.core.exceptions import ValidationError
from django.http import HttpResponseNotAllowed, JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from datetime import datetime
from django.db.models import OuterRef, Prefetch, Subquery
from django.db.models.deletion import ProtectedError
from .forms import CargaNoLectiva
from .forms import CargaNoLectivaForm, DatosDocenteForm
from .carga_f03 import (
    APARTADOS_CARGA, AVISO_HORAS_INVESTIGACION, DEDICACIONES_CARGA, contenido_carga,
    error_tope_cerseu, horas_investigacion_enteras, validar_carga,
)
from .horario_tentativo import DIAS_F03, TURNOS_F03, hay_franjas_fuera_del_turno, validar_franjas_tentativas
from django.utils import timezone
from programacion.models import EjecucionGeneracion

from .models import Convocado, Declaracion, Recopilacion, RevisionFicha, Asignatura, CursoPropuesto, BloqueHorario, OpcionSemanal,CargaNoLectiva,Auditoria


CAMPOS_EDITABLES = {"contacto": 254, "categoria": 100, "dedicacion": 100}
CAMPOS_NUEVOS = ("telefono", "correo", "horas_dedicacion")
CAMPOS_RESPUESTA = ("numero", "codigo_docente", "nombres", *CAMPOS_EDITABLES, *CAMPOS_NUEVOS)
REGIMENES_DEDICACION = {"DE", "TC", "TP"}
PLANES_F03 = {"2018", "2022", "2023", "2025", "2026"}
AVISO_TURNOS_HORARIO = "Desmarca las franjas que no corresponden a los turnos guardados en Asignaturas propuestas."


def datos_borrador(revision):
    if revision is None:
        return None
    datos = {campo: getattr(revision, campo) for campo in CAMPOS_RESPUESTA}
    datos["actualizada_en"] = revision.actualizada_en.isoformat() if revision.actualizada_en else None
    horas = revision.horas_dedicacion
    if horas is not None:
        # Las fichas antiguas pueden conservar un valor decimal.
        datos["horas_dedicacion"] = str(int(horas)) if horas == int(horas) else format(horas, ".2f")
    datos["tiene_carga_no_lectiva"] = revision.dedicacion in DEDICACIONES_CARGA and (
        revision.cargas_no_lectivas.exists() if revision.carga_no_lectiva_f03 is None
        else any(revision.carga_no_lectiva_f03.values())
    )
    return datos


def responder_borrador(revision, docente=None):
    respuesta = {"borrador": datos_borrador(revision)}
    if docente is not None:
        respuesta["docente"] = {
            "codigo_docente": docente.codigo,
            "nombres": docente.nombres,
            "contacto": docente.contacto,
        }
    return JsonResponse(respuesta)


def registrar_auditoria_ficha(revision, usuario, operacion, detalle=None):
    recopilacion = revision.declaracion.convocado.recopilacion
    Auditoria.objects.create(
        usuario=usuario, operacion=operacion, periodo_id=recopilacion.periodo_id,
        objeto_tipo="revision_ficha", objeto_id=revision.pk,
        detalle={"recopilacion_id": recopilacion.pk, "revision": revision.numero, **(detalle or {})},
    )


def registrar_actualizacion_borrador(borrador, usuario, operacion, detalle=None):
    borrador.actualizada_en = timezone.now()
    borrador.save(update_fields=["actualizada_en"])
    registrar_auditoria_ficha(borrador, usuario, operacion, detalle)


def ultimo_borrador(revisiones):
    return revisiones.filter(
        estado=RevisionFicha.Estado.BORRADOR,
    ).order_by("-numero").first()


def datos_horario_tentativo(borrador):
    franjas = borrador.horario_tentativo if borrador else []
    registrados = set(borrador.cursos_propuestos.values_list("turno", flat=True)) if borrador else set()
    habilitados = [turno["id"] for turno in TURNOS_F03 if turno["id"] in registrados]
    version = sha256(json.dumps([borrador.pk if borrador else None, franjas], sort_keys=True).encode()).hexdigest()
    return {
        "franjas": franjas, "version": version, "dias": DIAS_F03, "turnos": TURNOS_F03,
        "turnos_habilitados": habilitados,
    }


@never_cache
@require_http_methods(["GET", "PUT"])
@transaction.atomic
def horario_tentativo(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)
    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id, docente__usuario_id=request.user.pk, activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    revisiones = RevisionFicha.objects.filter(declaracion__convocado=convocado)
    if request.method == "GET":
        return JsonResponse(datos_horario_tentativo(ultimo_borrador(revisiones)))

    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)
    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)
    if not isinstance(datos, dict) or not isinstance(datos.get("version"), str):
        return JsonResponse({"error": "Actualiza el horario tentativo antes de guardar."}, status=400)
    try:
        franjas = validar_franjas_tentativas(datos.get("franjas"))
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)

    recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
    if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
    if recopilacion.estado != Recopilacion.Estado.ABIERTA:
        return JsonResponse({"error": "La recopilación no está abierta."}, status=409)
    borrador = ultimo_borrador(revisiones)
    if borrador is None:
        return JsonResponse({"error": "Guarda primero los datos generales."}, status=409)

    actual = datos_horario_tentativo(borrador)
    if franjas and not actual["turnos_habilitados"]:
        return JsonResponse({"error": "Guarda al menos un turno en Asignaturas propuestas para marcar el horario tentativo."}, status=400)
    if hay_franjas_fuera_del_turno(franjas, set(actual["turnos_habilitados"])):
        return JsonResponse({"error": AVISO_TURNOS_HORARIO}, status=400)
    if franjas == actual["franjas"]:
        return JsonResponse(actual)
    if datos["version"] != actual["version"]:
        return JsonResponse({"error": "El horario del borrador cambió. Recarga la ficha para ver la versión guardada."}, status=409)

    borrador.horario_tentativo = franjas
    borrador.save(update_fields=["horario_tentativo"])
    registrar_actualizacion_borrador(borrador, request.user, "GUARDAR_HORARIO_TENTATIVO", {
        "dias_marcados": len({casilla["dia"] for casilla in franjas}), "franjas_marcadas": len(franjas),
    })
    return JsonResponse(datos_horario_tentativo(borrador))


@require_http_methods(["GET", "PUT"])
def borrador_ficha(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.select_related("docente").filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    if request.method == "GET":
        revisiones = RevisionFicha.objects.filter(declaracion__convocado=convocado)
        return responder_borrador(ultimo_borrador(revisiones), convocado.docente)

    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)

    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)

    permitidos = set(CAMPOS_EDITABLES) | set(CAMPOS_NUEVOS)
    if (
        not isinstance(datos, dict)
        or not set(CAMPOS_EDITABLES).issubset(datos)
        or not datos.keys() <= permitidos
    ):
        return JsonResponse(
            {"error": "Envía contacto, categoria y dedicacion; opcionalmente telefono, correo y horas_dedicacion."},
            status=400,
        )

    for campo, limite in CAMPOS_EDITABLES.items():
        valor = datos[campo]
        if not isinstance(valor, str) or len(valor.strip()) > limite:
            return JsonResponse({"error": f"Valor inválido para {campo}."}, status=400)
        datos[campo] = valor.strip()

    for campo in ("telefono", "correo"):
        if campo in datos and not isinstance(datos[campo], str):
            return JsonResponse({"error": f"Valor inválido para {campo}."}, status=400)

    formulario = DatosDocenteForm({campo: datos[campo] for campo in CAMPOS_NUEVOS if campo in datos})
    if not formulario.is_valid():
        errores = [
            f"{formulario.fields[campo].label}: {' '.join(mensajes)}"
            for campo, mensajes in formulario.errors.items()
        ]
        return JsonResponse({"error": " ".join(errores), "campos": formulario.errors.get_json_data()}, status=400)

    with transaction.atomic():
        recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
        if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
            return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
        if recopilacion.estado != Recopilacion.Estado.ABIERTA:
            return JsonResponse({"error": "La recopilación no está abierta."}, status=409)

        # Los clientes anteriores conservan su contrato de tres campos.
        ficha = Declaracion.objects.filter(convocado=convocado).first()
        revision = ultimo_borrador(ficha.revisiones) if ficha is not None else None
        if (
            any(campo in datos for campo in CAMPOS_NUEVOS)
            and datos["dedicacion"]
            and datos["dedicacion"] not in REGIMENES_DEDICACION
            and (revision is None or datos["dedicacion"] != revision.dedicacion)
        ):
            return JsonResponse({"error": "Régimen de dedicación: selecciona DE, TC o TP."}, status=400)

        if ficha is None:
            ficha = Declaracion.objects.create(convocado=convocado)
        if revision is None:
            ultimo_numero = (
                ficha.revisiones.order_by("-numero")
                .values_list("numero", flat=True)
                .first()
            )
            revision = RevisionFicha(declaracion=ficha, numero=(ultimo_numero or 0) + 1)

        revision.codigo_docente = convocado.docente.codigo
        revision.nombres = convocado.docente.nombres
        if (
            revision.pk and revision.dedicacion in DEDICACIONES_CARGA
            and datos["dedicacion"] not in DEDICACIONES_CARGA and revision.carga_no_lectiva_f03 is None
        ):
            revision.carga_no_lectiva_f03 = contenido_carga(revision)
        for campo in CAMPOS_EDITABLES:
            setattr(revision, campo, datos[campo])
        for campo in CAMPOS_NUEVOS:
            if campo in datos:
                setattr(revision, campo, formulario.cleaned_data[campo])
        revision.save()
        registrar_actualizacion_borrador(revision, request.user, "GUARDAR_DATOS_DOCENTE")

    return responder_borrador(revision, convocado.docente)

@never_cache
@require_http_methods(["GET", "POST", "DELETE"])
def sesion(request):
    if request.method == "DELETE":
        logout(request)

    if request.method == "POST":
        if request.content_type != "application/json":
            return JsonResponse({"error": "Envía los datos como JSON."}, status=415)

        try:
            datos = json.loads(request.body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"error": "JSON inválido."}, status=400)

        if not isinstance(datos, dict):
            return JsonResponse({"error": "Envía usuario y contraseña."}, status=400)

        usuario = datos.get("usuario")
        clave = datos.get("clave")
        if not isinstance(usuario, str) or not isinstance(clave, str) or not usuario or not clave:
            return JsonResponse({"error": "Envía usuario y contraseña."}, status=400)

        cuenta = authenticate(request, username=usuario, password=clave)
        if cuenta is None:
            return JsonResponse({"error": "Usuario o contraseña incorrectos."}, status=401)

        login(request, cuenta)

    convocatorias = []
    if request.user.is_authenticated:
        registros = Convocado.objects.filter(
            docente__usuario_id=request.user.pk,
            activo=True,
        ).select_related("recopilacion__periodo")

        convocatorias = [
            {
                "id": registro.recopilacion_id,
                "periodo": registro.recopilacion.periodo.denominacion,
                "estado": registro.recopilacion.estado,
            }
            for registro in registros
        ]

    recopilaciones_gestion = None
    if request.user.has_perm("disponibilidad.view_convocado"):
        recopilaciones_gestion = [
            {"id": registro.pk, "periodo": registro.periodo.denominacion}
            for registro in Recopilacion.objects.select_related("periodo")
            .order_by("periodo__codigo")
        ]
    return JsonResponse({
        "autenticado": request.user.is_authenticated,
        "csrfToken": get_token(request),
        "convocatorias": convocatorias,
        "recopilaciones_gestion": recopilaciones_gestion,
        "puede_cambiar_estado": request.user.has_perm("disponibilidad.change_recopilacion"),
    })


def catalogo_activo(periodo):
    asignaturas = periodo.asignaturas_ofertadas.all()
    if not asignaturas.exists():
        asignaturas = Asignatura.objects.all()
    return asignaturas.filter(activo=True)


@require_http_methods(["GET"])
def listar_asignaturas(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).select_related("recopilacion__periodo").first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    asignaturas = catalogo_activo(convocado.recopilacion.periodo).order_by(
        "denominacion", "codigo"
    ).values("id", "codigo", "denominacion")

    return JsonResponse({"asignaturas": list(asignaturas)})

def datos_cursos_borrador(borrador):
    cursos = list(borrador.cursos_propuestos.order_by("prioridad").values(
        "id", "asignatura_id", "prioridad", "denominacion_copia", "turno", "plan_ref",
    )) if borrador is not None else []
    revision_id = borrador.pk if borrador else None
    version = sha256(json.dumps([revision_id, cursos], sort_keys=True).encode()).hexdigest()
    return {"cursos": cursos, "version": version}


def guardar_tabla_cursos(borrador, periodo, usuario, datos):
    filas = datos.get("cursos")
    confirmados = datos.get("quitar_con_horario", [])
    if not isinstance(filas, list) or not isinstance(confirmados, list) or any(type(pk) is not int for pk in confirmados):
        return JsonResponse({"error": "Envía las filas de la tabla de asignaturas."}, status=400)
    if datos.get("version") != datos_cursos_borrador(borrador)["version"]:
        return JsonResponse({"error": "Las asignaturas del borrador cambiaron. Recarga la ficha para verlas."}, status=409)

    actuales = {curso.asignatura_id: curso for curso in borrador.cursos_propuestos.all()}
    prioridades = set()
    propuestas = {}
    limite = 4 if borrador.dedicacion == "TP" else 5
    for fila in filas:
        if not isinstance(fila, dict):
            return JsonResponse({"error": "Cada fila debe contener una asignatura y su prioridad."}, status=400)
        prioridad = fila.get("prioridad")
        asignatura_id = fila.get("asignatura_id")
        turno = fila.get("turno", "")
        plan = fila.get("plan_ref", "")
        if type(prioridad) is not int or prioridad < 1 or type(asignatura_id) is not int or not 1 <= asignatura_id < 2**63:
            return JsonResponse({"error": "Selecciona una asignatura y una prioridad válidas."}, status=400)

        anterior = actuales.get(asignatura_id)
        if prioridad > limite and (anterior is None or anterior.prioridad != prioridad):
            return JsonResponse({"error": f"El régimen de dedicación tiene {limite} filas habilitadas para nuevas propuestas."}, status=400)
        if prioridad in prioridades or asignatura_id in propuestas:
            return JsonResponse({"error": f"Revisa la fila {prioridad}. Cada prioridad y asignatura debe aparecer una sola vez."}, status=409)
        if not isinstance(turno, str) or (turno and turno not in CursoPropuesto.Turno.values):
            return JsonResponse({"error": f"Selecciona un turno válido en la fila {prioridad}."}, status=400)
        if not isinstance(plan, str) or (plan and plan not in PLANES_F03 and (anterior is None or plan != anterior.plan_ref)):
            return JsonResponse({"error": f"Selecciona un plan de estudios válido en la fila {prioridad}."}, status=400)
        if anterior is not None and anterior.turno is None and not turno and plan == anterior.plan_ref:
            turno = None  # Propuesta anterior que aún conserva sus campos originales.
        prioridades.add(prioridad)
        propuestas[asignatura_id] = (prioridad, turno, plan)

    nuevas = propuestas.keys() - actuales.keys()
    catalogo = catalogo_activo(periodo).in_bulk(nuevas) if nuevas else {}
    if nuevas != catalogo.keys():
        prioridad = min(propuestas[pk][0] for pk in nuevas - catalogo.keys())
        return JsonResponse({"error": f"La asignatura de la fila {prioridad} no está disponible en este periodo."}, status=400)

    retiradas = [curso for pk, curso in actuales.items() if pk not in propuestas]
    ids_retirados = [curso.pk for curso in retiradas]
    opciones_retiradas = OpcionSemanal.objects.filter(curso_propuesto_id__in=ids_retirados)
    con_horarios = set(opciones_retiradas.values_list("curso_propuesto_id", flat=True))
    if not con_horarios.issubset(confirmados):
        return JsonResponse({
            "error": "Confirma el retiro de las asignaturas con alternativas semanales guardadas.",
            "cursos_con_horario": [
                {"id": curso.pk, "nombre": curso.denominacion_copia}
                for curso in retiradas if curso.pk in con_horarios
            ],
        }, status=409)

    if retiradas:
        BloqueHorario.objects.filter(opcion__in=opciones_retiradas).delete()
        opciones_retiradas.delete()
        borrador.cursos_propuestos.filter(pk__in=ids_retirados).delete()

    # Las prioridades temporales permiten intercambiar filas conservando curso y horarios.
    ocupadas = prioridades | {curso.prioridad for curso in actuales.values()}
    disponibles = (numero for numero in count(1) if numero not in ocupadas)
    cambios = []
    for pk, (prioridad, turno, plan) in propuestas.items():
        curso = actuales.get(pk)
        if curso is None or (prioridad, turno, plan) == (curso.prioridad, curso.turno, curso.plan_ref):
            continue
        if curso.prioridad != prioridad:
            borrador.cursos_propuestos.filter(pk=curso.pk).update(prioridad=next(disponibles))
        curso.prioridad, curso.turno, curso.plan_ref = prioridad, turno, plan
        cambios.append(curso)

    if cambios:
        CursoPropuesto.objects.bulk_update(cambios, ["prioridad", "turno", "plan_ref"])
    for pk in nuevas:
        prioridad, turno, plan = propuestas[pk]
        borrador.cursos_propuestos.create(
            asignatura_id=pk, prioridad=prioridad, turno=turno, plan_ref=plan,
            denominacion_copia=catalogo[pk].denominacion,
        )
    if retiradas or cambios or nuevas:
        registrar_actualizacion_borrador(borrador, usuario, "GUARDAR_ASIGNATURAS", {
            "prioridades": sorted(prioridades), "cursos_retirados": ids_retirados,
        })
    return JsonResponse(datos_cursos_borrador(borrador))


@require_http_methods(["GET", "POST", "PUT"])
def cursos_borrador(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    revisiones = RevisionFicha.objects.filter(declaracion__convocado=convocado)

    if request.method == "GET":
        return JsonResponse(datos_cursos_borrador(ultimo_borrador(revisiones)))

    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)

    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)

    if not isinstance(datos, dict):
        return JsonResponse({"error": "Envía la asignatura y la prioridad."}, status=400)

    asignatura_id = datos.get("asignatura_id")
    prioridad = datos.get("prioridad")
    if request.method == "POST":
        if type(asignatura_id) is not int or asignatura_id < 1:
            return JsonResponse({"error": "Selecciona una asignatura válida."}, status=400)
        if type(prioridad) is not int or not 1 <= prioridad <= 2_147_483_647:
            return JsonResponse({"error": "La prioridad debe ser un entero positivo."}, status=400)

    with transaction.atomic():
        recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
        if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
            return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
        if recopilacion.estado != Recopilacion.Estado.ABIERTA:
            return JsonResponse({"error": "La recopilación no está abierta."}, status=409)

        borrador = ultimo_borrador(revisiones)
        if borrador is None:
            return JsonResponse({"error": "Guarda primero los datos generales."}, status=409)

        if request.method == "PUT":
            try:
                with transaction.atomic():
                    return guardar_tabla_cursos(borrador, recopilacion.periodo, request.user, datos)
            except ProtectedError:
                return JsonResponse({"error": "Una propuesta está vinculada a la programación y no se puede retirar."}, status=409)

        asignatura = catalogo_activo(recopilacion.periodo).filter(pk=asignatura_id).first()
        if asignatura is None:
            return JsonResponse({"error": "La asignatura no está disponible."}, status=404)

        if borrador.cursos_propuestos.filter(asignatura=asignatura).exists():
            return JsonResponse({"error": "La asignatura ya está en el borrador."}, status=409)
        if borrador.cursos_propuestos.filter(prioridad=prioridad).exists():
            return JsonResponse({"error": "Esa prioridad ya está en uso."}, status=409)

        curso = borrador.cursos_propuestos.create(
            asignatura=asignatura,
            prioridad=prioridad,
            denominacion_copia=asignatura.denominacion,
        )
        registrar_actualizacion_borrador(borrador, request.user, "AGREGAR_CURSO", {"curso_id": curso.pk})

    return JsonResponse({
        "curso": {
            "id": curso.pk,
            "asignatura_id": curso.asignatura_id,
            "prioridad": curso.prioridad,
            "denominacion_copia": curso.denominacion_copia,
        },
    }, status=201)

def validar_bloques(datos):
    if not isinstance(datos, dict):
        raise ValueError("Envía los bloques de la opción semanal.")

    bloques = datos.get("bloques")
    if not isinstance(bloques, list) or not bloques:
        raise ValueError("Agrega al menos un bloque a la opción.")

    resultado = []
    for bloque in bloques:
        if not isinstance(bloque, dict):
            raise ValueError("Cada bloque debe tener día, inicio y fin.")

        dia = bloque.get("dia")
        if type(dia) is not int or not 1 <= dia <= 6:
            raise ValueError("Selecciona un día de lunes a sábado.")

        try:
            inicio = datetime.strptime(bloque.get("inicio"), "%H:%M").time()
            fin = datetime.strptime(bloque.get("fin"), "%H:%M").time()
        except (TypeError, ValueError):
            raise ValueError("Ingresa las horas en formato HH:MM.") from None

        if inicio >= fin:
            raise ValueError("La hora de fin debe ser posterior a la de inicio.")

        resultado.append((dia, inicio, fin))

    resultado.sort()
    for anterior, actual in zip(resultado, resultado[1:]):
        if anterior[0] == actual[0] and actual[1] < anterior[2]:
            raise ValueError("Hay bloques que se superponen dentro de la opción.")

    return resultado


def datos_opcion(opcion, bloques):
    return {
        "id": opcion.pk,
        "numero": opcion.numero,
        "bloques": [
            {
                "dia": bloque.dia,
                "inicio": bloque.inicio.strftime("%H:%M"),
                "fin": bloque.fin.strftime("%H:%M"),
            }
            for bloque in bloques
        ],
    }


@require_http_methods(["GET", "POST", "PUT"])
@transaction.atomic
def opciones_curso(request, recopilacion_id, curso_id, opcion_id=None):
    if opcion_id is None and request.method == "PUT":
        return HttpResponseNotAllowed(["GET", "POST"])
    if opcion_id is not None and request.method != "PUT":
        return HttpResponseNotAllowed(["PUT"])

    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    if request.method != "GET":
        recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
        if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
            return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
        if recopilacion.estado != Recopilacion.Estado.ABIERTA:
            return JsonResponse({"error": "La recopilación no está abierta."}, status=409)

    borrador = ultimo_borrador(
        RevisionFicha.objects.filter(declaracion__convocado=convocado)
    )
    curso = CursoPropuesto.objects.filter(pk=curso_id, revision=borrador).first()
    if curso is None:
        return JsonResponse({"error": "Curso no encontrado en tu borrador."}, status=404)

    if request.method == "GET":
        opciones = curso.opciones.order_by("numero").prefetch_related(
            Prefetch("bloques", queryset=BloqueHorario.objects.order_by("numero"))
        )
        return JsonResponse({
            "opciones": [datos_opcion(opcion, opcion.bloques.all()) for opcion in opciones],
        })

    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)

    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)

    try:
        bloques = validar_bloques(datos)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)

    if opcion_id is None:
        ultimo_numero = (
            curso.opciones.order_by("-numero")
            .values_list("numero", flat=True)
            .first()
        )
        opcion = curso.opciones.create(numero=(ultimo_numero or 0) + 1)
        estado = 201
    else:
        opcion = curso.opciones.filter(pk=opcion_id).first()
        if opcion is None:
            return JsonResponse({"error": "Opción no encontrada en este curso."}, status=404)
        opcion.bloques.all().delete()
        estado = 200

    registros = [
        BloqueHorario(opcion=opcion, numero=numero, dia=dia, inicio=inicio, fin=fin)
        for numero, (dia, inicio, fin) in enumerate(bloques, start=1)
    ]
    BloqueHorario.objects.bulk_create(registros)
    registrar_actualizacion_borrador(
        borrador, request.user, "CREAR_OPCION" if opcion_id is None else "ACTUALIZAR_OPCION",
        {"curso_id": curso.pk, "opcion_id": opcion.pk},
    )

    return JsonResponse({"opcion": datos_opcion(opcion, registros)}, status=estado)

def datos_carga_f03(borrador):
    valores = contenido_carga(borrador)
    version = sha256(json.dumps([borrador.pk, valores], sort_keys=True).encode()).hexdigest()
    return {"apartados": APARTADOS_CARGA, "valores": valores, "version": version}


@never_cache
@require_http_methods(["GET", "PUT"])
@transaction.atomic
def carga_no_lectiva_f03(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)
    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id, docente__usuario_id=request.user.pk, activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
    if request.method == "PUT":
        recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
        if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
            return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
        if recopilacion.estado != Recopilacion.Estado.ABIERTA:
            return JsonResponse({"error": "La recopilación no está abierta."}, status=409)

    borrador = ultimo_borrador(RevisionFicha.objects.filter(declaracion__convocado=convocado))
    if borrador is None:
        return JsonResponse({"error": "Guarda primero los datos generales."}, status=409)
    if borrador.dedicacion not in DEDICACIONES_CARGA:
        return JsonResponse({"error": "La carga no lectiva corresponde a docentes de TC y DE."}, status=403)

    actual = datos_carga_f03(borrador)
    if request.method == "GET":
        return JsonResponse(actual)
    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)
    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)
    if not isinstance(datos, dict) or not isinstance(datos.get("version"), str):
        return JsonResponse({"error": "Actualiza la carga no lectiva antes de guardar."}, status=400)
    try:
        valores = validar_carga(datos.get("valores"), actual["valores"]["EXTENSION"])
    except ValidationError as error:
        return JsonResponse({"error": error.messages[0]}, status=400)
    if valores == actual["valores"]:
        return JsonResponse(actual)
    if datos["version"] != actual["version"]:
        return JsonResponse({"error": "La carga no lectiva cambió. Recarga la ficha para ver los datos guardados."}, status=409)

    borrador.carga_no_lectiva_f03 = valores
    borrador.save(update_fields=["carga_no_lectiva_f03"])
    registrar_actualizacion_borrador(borrador, request.user, "GUARDAR_CARGA_NO_LECTIVA_F03")
    return JsonResponse(datos_carga_f03(borrador))


def datos_carga_no_lectiva(registro):
    return {
        "id": registro.pk,
        "tipo": registro.tipo,
        "actividad": registro.actividad,
        "horas": format(registro.horas, ".2f"),
    }


@require_http_methods(["GET", "POST"])
@transaction.atomic
def carga_no_lectiva(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    if request.method == "POST":
        recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
        if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
            return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
        if recopilacion.estado != Recopilacion.Estado.ABIERTA:
            return JsonResponse({"error": "La recopilación no está abierta."}, status=409)

    borrador = ultimo_borrador(
        RevisionFicha.objects.filter(declaracion__convocado=convocado)
    )

    if request.method == "GET":
        actividades = []
        if borrador is not None:
            actividades = [
                datos_carga_no_lectiva(registro)
                for registro in borrador.cargas_no_lectivas.order_by("id")
            ]
        return JsonResponse({"actividades": actividades})

    if borrador is None:
        return JsonResponse({"error": "Guarda primero los datos generales."}, status=409)

    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)

    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)

    if not isinstance(datos, dict) or not isinstance(datos.get("actividad"), str):
        return JsonResponse({"error": "Envía el tipo, la actividad y las horas."}, status=400)

    formulario = CargaNoLectivaForm(datos)
    if not formulario.is_valid():
        return JsonResponse({
            "error": "Revisa el tipo, la descripción y las horas de la actividad.",
            "campos": formulario.errors.get_json_data(),
        }, status=400)

    if (
        borrador.dedicacion in DEDICACIONES_CARGA
        and formulario.cleaned_data["tipo"] == CargaNoLectiva.Tipo.INVESTIGACION
        and not horas_investigacion_enteras(formulario.cleaned_data["horas"])
    ):
        return JsonResponse({"error": AVISO_HORAS_INVESTIGACION}, status=400)

    sin_asignacion = (borrador.carga_no_lectiva_f03 or {}).get("sin_asignacion", ())
    if formulario.cleaned_data["tipo"] in sin_asignacion:
        return JsonResponse({"error": "Desmarca el apartado sin actividades asignadas antes de agregar un registro."}, status=409)

    registro = borrador.cargas_no_lectivas.create(**formulario.cleaned_data)
    if borrador.carga_no_lectiva_f03 is not None:
        borrador.carga_no_lectiva_f03[registro.tipo].append({
            "actividad": registro.actividad, "horas": f"{registro.horas:.2f}",
        })
        borrador.save(update_fields=["carga_no_lectiva_f03"])
    registrar_actualizacion_borrador(borrador, request.user, "AGREGAR_CARGA_NO_LECTIVA", {"actividad_id": registro.pk})
    return JsonResponse({"actividad": datos_carga_no_lectiva(registro)}, status=201)

def datos_envio(revision):
    return {
        "numero": revision.numero,
        "enviada_en": revision.enviada_en.isoformat(),
    }


def observaciones_ficha(revision, cursos=None):
    observaciones = []
    if not revision.codigo_docente.strip() or not revision.nombres.strip():
        observaciones.append({"etapa": "datos", "mensaje": "Falta la identificación del docente."})
    horas = revision.horas_dedicacion
    if horas is not None and horas != int(horas):
        observaciones.append({"etapa": "datos", "mensaje": "Actualiza las horas de dedicación a un número entero."})

    if cursos is None:
        cursos = list(revision.cursos_propuestos.order_by("prioridad"))
    if not cursos:
        observaciones.append({"etapa": "asignaturas", "mensaje": "Agrega al menos un curso antes de enviar la ficha."})

    for curso in cursos:
        if curso.turno is not None and (not curso.turno or curso.plan_ref not in PLANES_F03):
            observaciones.append({
                "etapa": "asignaturas", "curso_id": curso.pk,
                "mensaje": (
                    f"Completa el turno y el plan de estudios de {curso.denominacion_copia} "
                    f"en la fila {curso.prioridad}."
                ),
            })

    turnos = {curso.turno for curso in cursos if curso.turno}
    if hay_franjas_fuera_del_turno(revision.horario_tentativo, turnos):
        observaciones.append({"etapa": "horario", "mensaje": AVISO_TURNOS_HORARIO})

    if revision.dedicacion in DEDICACIONES_CARGA:
        carga = contenido_carga(revision)
        for numero, actividad in enumerate(carga["INVESTIGACION"], start=1):
            if not horas_investigacion_enteras(actividad.get("horas")):
                observaciones.append({"etapa": "carga", "mensaje": f"Investigación {numero}. {AVISO_HORAS_INVESTIGACION}"})
        for numero, actividad in enumerate(carga["EXTENSION"], start=1):
            error_tope = error_tope_cerseu(actividad, numero)
            if error_tope:
                observaciones.append({"etapa": "carga", "mensaje": error_tope})
        if carga["thga"] == "":
            observaciones.append({"etapa": "carga", "mensaje": "Ingresa las horas al final de Gestión administrativa. Si no registras horas, escribe 0."})

    return observaciones


def validar_ficha_para_envio(revision):
    observaciones = observaciones_ficha(revision)
    if observaciones:
        raise ValueError(observaciones[0]["mensaje"])


def cursos_revision(revision):
    return list(
        revision.cursos_propuestos.select_related("asignatura").order_by("prioridad")
        .prefetch_related(Prefetch(
            "opciones", queryset=OpcionSemanal.objects.order_by("numero").prefetch_related(
                Prefetch("bloques", queryset=BloqueHorario.objects.order_by("numero")),
            ),
        ))
    )


def contenido_revision(revision, cursos, incluir_codigos=True):
    aplica_carga = revision.dedicacion in DEDICACIONES_CARGA
    asignaturas = []
    for curso in cursos:
        datos = {
            "id": curso.pk, "denominacion_copia": curso.denominacion_copia,
            "prioridad": curso.prioridad,
            "turno": curso.turno,
            "plan_ref": curso.plan_ref,
            "opciones": [datos_opcion(opcion, opcion.bloques.all()) for opcion in curso.opciones.all()],
        }
        if incluir_codigos:
            datos["codigo"] = curso.asignatura.codigo
        asignaturas.append(datos)
    return {
        "cursos": asignaturas,
        "horario_tentativo": revision.horario_tentativo,
        "carga_no_lectiva_f03": {
            "apartados": APARTADOS_CARGA, "valores": contenido_carga(revision),
        } if aplica_carga else None,
        "actividades": [
            datos_carga_no_lectiva(actividad)
            for actividad in revision.cargas_no_lectivas.order_by("id")
        ] if aplica_carga or revision.carga_no_lectiva_f03 is None else [],
    }


def respuesta_ficha_recibida(revision):
    recopilacion = revision.declaracion.convocado.recopilacion
    return JsonResponse({
        "recibida": {**datos_borrador(revision), **datos_envio(revision)},
        "recopilacion": {"id": recopilacion.pk, "periodo": recopilacion.periodo.denominacion},
        # El código del catálogo no tiene copia histórica en CursoPropuesto.
        **contenido_revision(revision, cursos_revision(revision), incluir_codigos=False),
    })


@never_cache
@require_http_methods(["GET"])
def ficha_recibida(request, recopilacion_id, numero):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    revision = RevisionFicha.objects.filter(
        declaracion__convocado__recopilacion_id=recopilacion_id,
        declaracion__convocado__docente__usuario_id=request.user.pk,
        declaracion__convocado__activo=True,
        numero=numero, estado=RevisionFicha.Estado.ENVIADA,
        enviada_en__isnull=False,
    ).select_related("declaracion__convocado__recopilacion__periodo").first()
    if revision is None:
        return JsonResponse({"error": "Ficha recibida no encontrada."}, status=404)

    return respuesta_ficha_recibida(revision)


@never_cache
@require_http_methods(["GET"])
def ficha_recibida_gestion(request, recopilacion_id, convocado_id, numero):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)
    if not request.user.has_perm("disponibilidad.view_convocado"):
        return JsonResponse({"error": "No tienes permiso para consultar las fichas recibidas."}, status=403)

    revision = RevisionFicha.objects.filter(
        declaracion__convocado_id=convocado_id,
        declaracion__convocado__recopilacion_id=recopilacion_id,
        declaracion__convocado__activo=True,
        numero=numero, estado=RevisionFicha.Estado.ENVIADA,
        enviada_en__isnull=False,
    ).select_related("declaracion__convocado__recopilacion__periodo").first()
    if revision is None:
        return JsonResponse({"error": "Ficha recibida no encontrada."}, status=404)
    return respuesta_ficha_recibida(revision)


@never_cache
@require_http_methods(["GET"])
@transaction.atomic
def revision_ficha(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    # Las escrituras toman este mismo bloqueo para consultar un borrador coherente.
    recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
    borrador = ultimo_borrador(RevisionFicha.objects.filter(declaracion__convocado=convocado))
    if borrador is None:
        return JsonResponse({
            "borrador": None, "estado_recopilacion": recopilacion.estado,
            "cursos": [], "horario_tentativo": [], "actividades": [], "observaciones": [],
        })

    cursos = cursos_revision(borrador)
    return JsonResponse({
        "borrador": datos_borrador(borrador),
        "estado_recopilacion": recopilacion.estado,
        **contenido_revision(borrador, cursos),
        "observaciones": observaciones_ficha(borrador, cursos),
    })


@require_http_methods(["GET", "POST"])
@transaction.atomic
def envio_ficha(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    revisiones = RevisionFicha.objects.filter(declaracion__convocado=convocado)

    if request.method == "GET":
        enviada = revisiones.filter(
            estado=RevisionFicha.Estado.ENVIADA,
            enviada_en__isnull=False,
        ).order_by("-numero").first()
        return JsonResponse({"enviada": datos_envio(enviada) if enviada else None})

    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)

    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)

    numero = datos.get("numero") if isinstance(datos, dict) else None
    if type(numero) is not int or not 1 <= numero <= 2_147_483_647:
        return JsonResponse({"error": "Indica el número de revisión."}, status=400)

    recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
    revision = revisiones.filter(numero=numero).first()
    if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    if revision is not None and revision.estado == RevisionFicha.Estado.ENVIADA:
        return JsonResponse({"enviada": datos_envio(revision)})

    if recopilacion.estado != Recopilacion.Estado.ABIERTA:
        return JsonResponse({"error": "La recopilación no está abierta."}, status=409)

    borrador = ultimo_borrador(revisiones)
    if borrador is None or borrador.numero != numero:
        return JsonResponse(
            {"error": "El borrador cambió. Recarga la ficha antes de enviarla."},
            status=409,
        )

    try:
        validar_ficha_para_envio(borrador)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)

    campos_envio = ["estado", "enviada_en"]
    if borrador.dedicacion in DEDICACIONES_CARGA:
        borrador.carga_no_lectiva_f03 = contenido_carga(borrador)
        campos_envio.append("carga_no_lectiva_f03")
    borrador.estado = RevisionFicha.Estado.ENVIADA
    borrador.enviada_en = timezone.now()
    borrador.save(update_fields=campos_envio)
    registrar_auditoria_ficha(borrador, request.user, "ENVIAR_FICHA")

    return JsonResponse({"enviada": datos_envio(borrador)})

@require_http_methods(["POST"])
@transaction.atomic
def nueva_revision(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    convocado = Convocado.objects.filter(
        recopilacion_id=recopilacion_id,
        docente__usuario_id=request.user.pk,
        activo=True,
    ).first()
    if convocado is None:
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)

    recopilacion = Recopilacion.objects.select_for_update().get(pk=recopilacion_id)
    if not Convocado.objects.filter(pk=convocado.pk, activo=True).exists():
        return JsonResponse({"error": "Convocatoria no encontrada."}, status=404)
    if recopilacion.estado != Recopilacion.Estado.ABIERTA:
        return JsonResponse({"error": "La recopilación no está abierta."}, status=409)

    revisiones = RevisionFicha.objects.filter(declaracion__convocado=convocado)
    borrador = ultimo_borrador(revisiones)
    if borrador is not None:
        return responder_borrador(borrador)

    enviada = revisiones.filter(
        estado=RevisionFicha.Estado.ENVIADA,
        enviada_en__isnull=False,
    ).order_by("-numero").first()
    if enviada is None:
        return JsonResponse({"error": "Todavía no hay una ficha enviada."}, status=409)

    nueva = RevisionFicha.objects.create(
        declaracion=enviada.declaracion,
        numero=enviada.numero + 1,
        codigo_docente=enviada.codigo_docente,
        nombres=enviada.nombres,
        contacto=enviada.contacto,
        categoria=enviada.categoria,
        dedicacion=enviada.dedicacion,
        telefono=enviada.telefono,
        correo=enviada.correo,
        horas_dedicacion=enviada.horas_dedicacion,
        horario_tentativo=enviada.horario_tentativo,
        carga_no_lectiva_f03=enviada.carga_no_lectiva_f03,
    )

    for curso in enviada.cursos_propuestos.prefetch_related("opciones__bloques"):
        copia_curso = nueva.cursos_propuestos.create(
            asignatura_id=curso.asignatura_id,
            prioridad=curso.prioridad,
            denominacion_copia=curso.denominacion_copia,
            turno=curso.turno,
            plan_ref=curso.plan_ref,
            ciclo_ref=curso.ciclo_ref,
            escuela_ref=curso.escuela_ref,
        )

        for opcion in curso.opciones.all():
            copia_opcion = copia_curso.opciones.create(numero=opcion.numero)
            BloqueHorario.objects.bulk_create([
                BloqueHorario(
                    opcion=copia_opcion,
                    numero=bloque.numero,
                    dia=bloque.dia,
                    inicio=bloque.inicio,
                    fin=bloque.fin,
                )
                for bloque in opcion.bloques.all()
            ])

    CargaNoLectiva.objects.bulk_create([
        CargaNoLectiva(revision=nueva, **actividad)
        for actividad in enviada.cargas_no_lectivas.values("tipo", "actividad", "horas")
    ])

    registrar_actualizacion_borrador(nueva, request.user, "PREPARAR_REVISION")
    return responder_borrador(nueva)

def convocados_con_envio(recopilacion):
    ultimo_envio = RevisionFicha.objects.filter(
        declaracion__convocado_id=OuterRef("pk"),
        estado=RevisionFicha.Estado.ENVIADA,
        enviada_en__isnull=False,
    ).order_by("-numero")

    return (
        Convocado.objects.filter(recopilacion=recopilacion, activo=True)
        .select_related("docente")
        .annotate(
            revision_enviada=Subquery(ultimo_envio.values("numero")[:1]),
            fecha_envio=Subquery(ultimo_envio.values("enviada_en")[:1]),
        )
        .order_by("docente__nombres", "docente__codigo")
    )


def texto_busqueda(valor):
    return "".join(
        caracter for caracter in unicodedata.normalize("NFD", valor)
        if not unicodedata.combining(caracter)
    ).casefold()


def filtrar_convocados(convocados, parametros):
    estado = parametros.get("estado", "")
    if estado not in ("", "RECIBIDA", "PENDIENTE"):
        raise ValueError("El estado de consulta debe ser RECIBIDA o PENDIENTE.")
    palabras = texto_busqueda(parametros.get("buscar", "")).split()
    filtrados = []
    for convocado in convocados:
        estado_ficha = "RECIBIDA" if convocado.revision_enviada is not None else "PENDIENTE"
        if estado and estado != estado_ficha:
            continue
        texto = texto_busqueda(f"{convocado.docente.codigo} {convocado.docente.nombres}")
        if all(palabra in texto for palabra in palabras):
            filtrados.append(convocado)
    return filtrados


@never_cache
@require_http_methods(["GET"])
def seguimiento_recopilacion(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)
    if not request.user.has_perm("disponibilidad.view_convocado"):
        return JsonResponse({"error": "No tienes permiso para consultar el seguimiento."}, status=403)

    recopilacion = Recopilacion.objects.select_related("periodo").filter(pk=recopilacion_id).first()
    if recopilacion is None:
        return JsonResponse({"error": "Recopilación no encontrada."}, status=404)
    convocados = list(convocados_con_envio(recopilacion))
    try:
        filtrados = filtrar_convocados(convocados, request.GET)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)

    docentes = [
        {
            "id": convocado.pk,
            "codigo": convocado.docente.codigo,
            "nombres": convocado.docente.nombres,
            "estado": "RECIBIDA" if convocado.revision_enviada is not None else "PENDIENTE",
            "revision_enviada": convocado.revision_enviada,
            "fecha_envio": convocado.fecha_envio,
        }
        for convocado in filtrados
    ]
    recibidas = sum(convocado.revision_enviada is not None for convocado in convocados)
    puede_generar = request.user.has_perms([
        "programacion.add_ejecuciongeneracion",
        "programacion.view_ejecuciongeneracion",
    ])
    conjuntos_congelados = []
    if puede_generar:
        conjuntos_congelados = list(
            recopilacion.conjuntos_insumos.filter(estado="CONGELADO")
            .order_by("-numero")
            .values("id", "numero")
        )
    ultima_ejecucion_id = None
    if puede_generar:
        ultima_ejecucion_id = (
            EjecucionGeneracion.objects.filter(
                conjunto__recopilacion=recopilacion,
                solicitado_por=request.user,
            )
            .order_by("-pk")
            .values_list("pk", flat=True)
            .first()
        )

    return JsonResponse({
        "periodo": recopilacion.periodo.denominacion,
        "estado": recopilacion.estado,
        "total": len(convocados),
        "recibidas": recibidas,
        "pendientes": len(convocados) - recibidas,
        "coincidencias": len(docentes),
        "docentes": docentes,
        "puede_generar": puede_generar,
        "conjuntos_congelados": conjuntos_congelados, 
        "ultima_ejecucion_id": ultima_ejecucion_id,
    })

@require_http_methods(["POST"])
@transaction.atomic
def cambiar_estado_recopilacion(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    if not request.user.has_perm("disponibilidad.change_recopilacion"):
        return JsonResponse(
            {"error": "No tienes permiso para cambiar el estado."},
            status=403,
        )

    if request.content_type != "application/json":
        return JsonResponse({"error": "Envía los datos como JSON."}, status=415)

    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON inválido."}, status=400)

    if not isinstance(datos, dict):
        return JsonResponse({"error": "Indica la acción que quieres realizar."}, status=400)

    estados = Recopilacion.Estado
    transiciones = {
        "ABRIR": (estados.PREPARACION, estados.ABIERTA),
        "CERRAR": (estados.ABIERTA, estados.CERRADA),
        "REABRIR": (estados.CERRADA, estados.ABIERTA),
    }

    accion = datos.get("accion")
    if not isinstance(accion, str) or accion not in transiciones:
        return JsonResponse({"error": "La acción no es válida."}, status=400)

    motivo = datos.get("motivo", "")
    if accion == "REABRIR" and (not isinstance(motivo, str) or not motivo.strip()):
        return JsonResponse({"error": "Indica el motivo de la reapertura."}, status=400)

    recopilacion = Recopilacion.objects.select_for_update().filter(
        pk=recopilacion_id,
    ).first()
    if recopilacion is None:
        return JsonResponse({"error": "Recopilación no encontrada."}, status=404)

    estado_anterior, estado_nuevo = transiciones[accion]
    if recopilacion.estado != estado_anterior:
        return JsonResponse(
            {"error": "La acción no corresponde al estado actual de la recopilación."},
            status=409,
        )

    ahora = timezone.now()
    recopilacion.estado = estado_nuevo
    if accion == "ABRIR":
        recopilacion.apertura_en = ahora
        recopilacion.cierre_en = None
    elif accion == "CERRAR":
        recopilacion.cierre_en = ahora
    else:
        recopilacion.cierre_en = None

    recopilacion.save(update_fields=["estado", "apertura_en", "cierre_en"])

    detalle = {
        "estado_anterior": estado_anterior,
        "estado_nuevo": estado_nuevo,
    }
    if accion == "REABRIR":
        detalle["motivo"] = motivo.strip()

    Auditoria.objects.create(
        usuario=request.user,
        operacion=f"{accion}_RECOPILACION",
        periodo_id=recopilacion.periodo_id,
        objeto_tipo="recopilacion",
        objeto_id=recopilacion.pk,
        detalle=detalle,
    )

    return JsonResponse({"estado": recopilacion.estado})


@never_cache
@require_http_methods(["GET"])
def historial_recopilacion(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)
    if not request.user.has_perm("disponibilidad.view_convocado"):
        return JsonResponse({"error": "No tienes permiso para consultar el historial."}, status=403)

    recopilacion = Recopilacion.objects.filter(pk=recopilacion_id).first()
    if recopilacion is None:
        return JsonResponse({"error": "Recopilación no encontrada."}, status=404)
    eventos = Auditoria.objects.filter(
        periodo_id=recopilacion.periodo_id,
        objeto_tipo__in=["recopilacion", "revision_ficha", "convocado", "docente", "asignatura"],
    ).select_related("usuario").order_by("-fecha", "-pk")
    return JsonResponse({"eventos": [
        {
            "id": evento.pk, "usuario": evento.usuario.get_username(),
            "fecha": evento.fecha.isoformat(), "operacion": evento.operacion,
            "objeto_tipo": evento.objeto_tipo, "objeto_id": evento.objeto_id,
            "detalle": evento.detalle,
        }
        for evento in eventos
    ]})


def texto_csv(valor):
    if valor.startswith(("\t", "\r", "\n")) or valor.lstrip().startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + valor
    return valor


@never_cache
@require_http_methods(["GET"])
def exportar_disponibilidad(request, recopilacion_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión."}, status=401)

    if not request.user.has_perm("disponibilidad.view_convocado"):
        return JsonResponse({"error": "No tienes permiso para exportar."}, status=403)

    recopilacion = Recopilacion.objects.select_related("periodo").filter(
        pk=recopilacion_id,
    ).first()
    if recopilacion is None:
        return JsonResponse({"error": "Recopilación no encontrada."}, status=404)

    try:
        convocados = filtrar_convocados(convocados_con_envio(recopilacion), request.GET)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)

    ultimas_revisiones = (
        RevisionFicha.objects.filter(
            declaracion__convocado_id__in=[convocado.pk for convocado in convocados],
            estado=RevisionFicha.Estado.ENVIADA,
            enviada_en__isnull=False,
        )
        .order_by("declaracion_id", "-numero")
        .distinct("declaracion_id")
        .values("pk")
    )

    bloques = (
        BloqueHorario.objects.filter(
            opcion__curso_propuesto__revision_id__in=Subquery(ultimas_revisiones)
        )
        .select_related(
            "opcion__curso_propuesto__revision",
            "opcion__curso_propuesto__asignatura",
        )
        .order_by(
            "opcion__curso_propuesto__revision__codigo_docente",
            "opcion__curso_propuesto__prioridad",
            "opcion__numero",
            "numero",
        )
    )

    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = (
        f'attachment; filename="disponibilidad-{recopilacion.pk}.csv"'
    )
    respuesta.write("\ufeff")
    escritor = csv.writer(respuesta, delimiter=";")

    escritor.writerow([
        "periodo", "codigo_docente", "docente", "revision",
        "codigo_asignatura", "asignatura", "prioridad",
        "opcion_id", "opcion", "bloque_id", "bloque", "dia", "inicio", "fin",
    ])

    dias = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado")

    for bloque in bloques.iterator():
        opcion = bloque.opcion
        curso = opcion.curso_propuesto
        revision = curso.revision
        escritor.writerow([
            texto_csv(recopilacion.periodo.codigo),
            texto_csv(revision.codigo_docente),
            texto_csv(revision.nombres),
            revision.numero,
            texto_csv(curso.asignatura.codigo),
            texto_csv(curso.denominacion_copia),
            curso.prioridad,
            opcion.pk,
            opcion.numero,
            bloque.pk,
            bloque.numero,
            dias[bloque.dia - 1],
            bloque.inicio.strftime("%H:%M"),
            bloque.fin.strftime("%H:%M"),
        ])

    return respuesta
