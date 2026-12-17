from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError


DEDICACIONES_CARGA = {"TC", "DE"}
HORAS = forms.DecimalField(
    required=False, min_value=0, max_digits=6, decimal_places=2,
    error_messages={
        "invalid": "Escribe un número de horas válido.",
        "min_value": "Las horas no pueden ser negativas.",
        "max_digits": "Escribe un valor de hasta 9999.99 horas.",
        "max_whole_digits": "Escribe un valor de hasta 9999.99 horas.",
        "max_decimal_places": "Usa hasta dos decimales.",
    },
)
TOTALES_CARGA = {"thi", "thga", "thcnl"}
CAMPO_HORAS = {"id": "horas", "titulo": "Horas", "tipo": "horas"}
AVISO_HORAS_INVESTIGACION = "Ingresa un número entero de horas de investigación."
RESOLUCION = {"id": "resolucion", "titulo": "Número de resolución"}
SI_NO = ["Sí", "No"]
CONDICIONES_INVESTIGACION = [
    {"id": "renacyt", "titulo": "Docente RENACYT", "opciones": SI_NO},
    {"id": "investigador", "titulo": "Docente investigador", "opciones": SI_NO},
]
ROLES_INVESTIGACION = {"Responsable": 20, "Miembro A o B": 15, "Colaborador": 10}
ROLES_INVESTIGACION_ANTERIORES = {"Miembro A": 15, "Miembro B": 15}
ROLES_CERSEU = {"Responsable": 10, "Miembro": 5}
GRUPOS_GESTION = [
    {"numero": "i)", "cargos": ["Cargo directivo"]},
    {
        "numero": "ii)",
        "titulo": "Presidente o miembro",
        "cargos": [
            "Asamblea Universitaria", "Consejo de Facultad", "Comisión", "Comité",
            "Dirección de Escuela Profesional", "Coordinación de asignatura",
        ],
    },
    {"numero": "iii)", "cargos": ["Asesoría de tesis"], "respuesta_binaria": True},
    {"numero": "iv)", "cargos": ["Tutoría universitaria"], "respuesta_binaria": True},
]
CARGOS_CON_RESPUESTA = {cargo for grupo in GRUPOS_GESTION if grupo.get("respuesta_binaria") for cargo in grupo["cargos"]}

APARTADOS_CARGA = [
    {
        "id": "INVESTIGACION", "titulo": "a. Investigación", "total": "thi",
        "condiciones": CONDICIONES_INVESTIGACION,
        "topes_horas": ROLES_INVESTIGACION | ROLES_INVESTIGACION_ANTERIORES,
        "campos": [
            {"id": "actividad", "titulo": "Título de la investigación"},
            {"id": "rol", "titulo": "Rol", "opciones": list(ROLES_INVESTIGACION)},
            {**CAMPO_HORAS, "enteras": True}, RESOLUCION,
        ],
    },
    {
        "id": "EXTENSION", "titulo": "b. Centro de Responsabilidad Social y Extensión Universitaria (CERSEU)",
        "topes_horas": ROLES_CERSEU,
        "campos": [
            {"id": "actividad", "titulo": "Nombre del proyecto"},
            {"id": "rol", "titulo": "Rol", "opciones": list(ROLES_CERSEU)},
            CAMPO_HORAS, RESOLUCION,
        ],
    },
    {
        "id": "GESTION", "titulo": "c. Gestión administrativa", "total": "thga",
        "grupos": GRUPOS_GESTION,
        "campos": [
            {"id": "cargo", "titulo": "Tipo de cargo o participación", "opciones": [
                cargo for grupo in GRUPOS_GESTION for cargo in grupo["cargos"]
            ]},
            {"id": "actividad", "titulo": "Cargo o actividad"},
            {"id": "rol", "titulo": "Participación, si corresponde", "opciones": ["Presidente", "Miembro"]},
            {"id": "respuesta", "titulo": "Realiza la actividad", "opciones": SI_NO},
            CAMPO_HORAS, RESOLUCION,
        ],
    },
]


def horas_investigacion_enteras(valor):
    if not valor:
        return True
    horas = Decimal(valor)
    return horas == horas.to_integral_value()


def limpiar_horas(valor, *, enteras=False):
    if not isinstance(valor, str):
        raise ValidationError("Escribe un número de horas válido.")
    horas = HORAS.clean(valor)
    if horas is None:
        return ""
    if enteras:
        if not horas_investigacion_enteras(horas):
            raise ValidationError(AVISO_HORAS_INVESTIGACION)
        return str(int(horas))
    return f"{horas:.2f}"


def limpiar_valor(campo, valor):
    if campo.get("tipo") == "horas":
        return limpiar_horas(valor, enteras=campo.get("enteras", False))
    if not isinstance(valor, str):
        raise ValidationError("Escribe un texto válido.")
    valor = valor.strip()
    if valor and "opciones" in campo and valor not in campo["opciones"]:
        raise ValidationError("Selecciona una opción de la lista.")
    return valor


def error_tope_cerseu(actividad, numero):
    rol = actividad.get("rol")
    tope = ROLES_CERSEU.get(rol)
    horas = actividad.get("horas")
    if tope is not None and horas and Decimal(horas) > tope:
        return f"CERSEU, proyecto {numero}: {rol} admite hasta {tope} horas."
    return None


def validar_carga(datos, extensiones_anteriores=()):
    requeridos = {apartado["id"] for apartado in APARTADOS_CARGA}
    condiciones = {campo["id"]: campo for campo in CONDICIONES_INVESTIGACION}
    if not isinstance(datos, dict) or not requeridos <= datos.keys() <= requeridos | condiciones.keys() | TOTALES_CARGA | {"sin_asignacion"}:
        raise ValidationError("Envía los apartados de carga no lectiva.")
    sin_asignacion = datos.get("sin_asignacion", [])
    if not isinstance(sin_asignacion, list) or any(
        not isinstance(id_apartado, str) or id_apartado not in requeridos for id_apartado in sin_asignacion
    ):
        raise ValidationError("Revisa los apartados declarados sin actividades asignadas.")
    anteriores_sin_rol = [actividad for actividad in extensiones_anteriores if not actividad.get("rol")]
    carga = {}
    for apartado in APARTADOS_CARGA:
        filas = datos[apartado["id"]]
        campos = {campo["id"]: campo for campo in apartado["campos"]}
        if apartado["id"] == "INVESTIGACION":
            campos.update(condiciones)
            campos["rol"] = {**campos["rol"], "opciones": [*ROLES_INVESTIGACION, *ROLES_INVESTIGACION_ANTERIORES]}
        if not isinstance(filas, list):
            raise ValidationError(f"Envía las actividades de {apartado['titulo']}.")
        actividades = []
        for numero, fila in enumerate(filas, start=1):
            if not isinstance(fila, dict) or not fila.keys() <= campos.keys():
                raise ValidationError(f"Revisa la actividad {numero} de {apartado['titulo']}.")
            actividad = {}
            for clave, valor in fila.items():
                try:
                    limpio = limpiar_valor(campos[clave], valor)
                except ValidationError as error:
                    raise ValidationError(
                        f"{apartado['titulo']}, actividad {numero}, {campos[clave]['titulo']}: {error.messages[0]}"
                    ) from None
                if limpio != "":
                    actividad[clave] = limpio
            if apartado["id"] == "EXTENSION" and actividad.get("horas"):
                if not actividad.get("rol"):
                    if actividad not in anteriores_sin_rol:
                        raise ValidationError(f"CERSEU, proyecto {numero}: elige un rol para registrar las horas.")
                    anteriores_sin_rol.remove(actividad)
                error_tope = error_tope_cerseu(actividad, numero)
                if error_tope:
                    raise ValidationError(error_tope)
            if apartado["id"] == "GESTION" and actividad.get("respuesta") and actividad.get("cargo") not in CARGOS_CON_RESPUESTA:
                raise ValidationError("La respuesta Sí o No corresponde a Asesor de tesis o Tutor universitario.")
            if actividad:
                actividades.append(actividad)
        if apartado["id"] in sin_asignacion and actividades:
            raise ValidationError(f"{apartado['titulo']} está marcado sin actividades asignadas y contiene registros.")
        carga[apartado["id"]] = actividades

    try:
        carga["thga"] = limpiar_horas(datos.get("thga", ""))
    except ValidationError as error:
        raise ValidationError(f"Horas de gestión administrativa: {error.messages[0]}") from None
    if "GESTION" in sin_asignacion:
        if carga["thga"] and Decimal(carga["thga"]) != 0:
            raise ValidationError("Gestión administrativa está marcada sin actividades asignadas. El THGA debe ser 0.")
        carga["thga"] = "0.00"
    if sin_asignacion:
        carga["sin_asignacion"] = [apartado["id"] for apartado in APARTADOS_CARGA if apartado["id"] in sin_asignacion]

    for clave, campo in condiciones.items():
        if clave in datos:
            try:
                carga[clave] = limpiar_valor(campo, datos[clave])
            except ValidationError as error:
                raise ValidationError(f"{campo['titulo']}: {error.messages[0]}") from None
    carga.update(calcular_totales(carga))
    return completar_condiciones(carga)


def completar_condiciones(carga):
    valores = carga.copy()
    for campo in CONDICIONES_INVESTIGACION:
        clave = campo["id"]
        if clave not in valores:
            respuestas = {
                actividad[clave] for actividad in carga["INVESTIGACION"]
                if actividad.get(clave) in campo["opciones"]
            }
            valores[clave] = respuestas.pop() if len(respuestas) == 1 else ""
    return valores


def sumar_horas(valores):
    horas = [Decimal(valor) for valor in valores if valor]
    return f"{sum(horas):.2f}" if horas else ""


def calcular_totales(carga):
    sin_asignacion = carga.get("sin_asignacion", ())
    thi = "0.00" if "INVESTIGACION" in sin_asignacion else sumar_horas(
        actividad.get("horas") for actividad in carga["INVESTIGACION"]
    )
    horas_cerseu = "0.00" if "EXTENSION" in sin_asignacion else sumar_horas(
        actividad.get("horas") for actividad in carga["EXTENSION"]
    )
    return {"thi": thi, "thcnl": sumar_horas([thi, horas_cerseu, carga["thga"]])}


def contenido_carga(revision):
    if revision.carga_no_lectiva_f03 is not None:
        datos = revision.carga_no_lectiva_f03.copy()
    else:
        datos = {apartado["id"]: [] for apartado in APARTADOS_CARGA}
        for actividad in revision.cargas_no_lectivas.order_by("pk"):
            datos[actividad.tipo].append({"actividad": actividad.actividad, "horas": f"{actividad.horas:.2f}"})
    if revision.estado == revision.Estado.BORRADOR:
        datos["INVESTIGACION"] = [
            {**actividad, "horas": actividad["horas"].removesuffix(".00")} if actividad.get("horas") else actividad
            for actividad in datos["INVESTIGACION"]
        ]
        if "thga" not in datos:
            datos["thga"] = sumar_horas(actividad.get("horas") for actividad in datos["GESTION"])
        datos.update(calcular_totales(datos))
    else:
        for clave in TOTALES_CARGA:
            datos.setdefault(clave, "")
    return completar_condiciones(datos)
