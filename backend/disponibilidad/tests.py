import json
import csv
import io
from datetime import datetime, time, timedelta, timezone as dt_timezone
from unittest.mock import patch
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, TestCase, override_settings

from .models import (
    Asignatura, Auditoria, BloqueHorario, CargaNoLectiva, Convocado, CursoPropuesto, Declaracion,
    Docente, OpcionSemanal, Periodo, Recopilacion, RevisionFicha,
)


@override_settings(ALLOWED_HOSTS=["127.0.0.1"])
class DatosDocenteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(username="prueba_datos_docente")
        cls.ajeno = get_user_model().objects.create_user(username="prueba_sin_convocatoria")
        cls.docente = Docente.objects.create(
            usuario=cls.usuario, codigo="PRUEBA-PASO1", nombres="Docente de prueba",
            contacto="Contacto anterior sin separar",
        )
        cls.recopilacion = Recopilacion.objects.create(
            periodo=Periodo.objects.create(codigo="TEST-PASO1", denominacion="Prueba paso 1"),
            estado=Recopilacion.Estado.ABIERTA,
        )
        cls.convocado = Convocado.objects.create(
            recopilacion=cls.recopilacion, docente=cls.docente,
        )
        cls.asignatura = Asignatura.objects.create(codigo="TEST-CURSO", denominacion="Curso de prueba")

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1")
        self.client.force_login(self.usuario)
        self.token = self.client.get("/api/sesion/").json()["csrfToken"]
        self.base = f"/api/disponibilidad/{self.recopilacion.pk}"
        self.datos = {
            "contacto": "Contacto anterior sin separar", "categoria": "Auxiliar", "dedicacion": "TP",
            "telefono": "+51 900 000 000", "correo": "docente@example.invalid",
            "horas_dedicacion": "12",
        }

    def escribir(self, method, ruta, datos):
        return getattr(self.client, method)(
            ruta, data=json.dumps(datos), content_type="application/json",
            HTTP_X_CSRFTOKEN=self.token,
        )

    def guardar(self, datos=None):
        return self.escribir("put", self.base + "/borrador/", self.datos if datos is None else datos)

    def agregar_opcion_valida(self, revision):
        curso = CursoPropuesto.objects.create(
            revision=revision, asignatura=self.asignatura, prioridad=1,
            denominacion_copia=self.asignatura.denominacion,
        )
        opcion = OpcionSemanal.objects.create(curso_propuesto=curso, numero=1)
        BloqueHorario.objects.create(
            opcion=opcion, numero=1, dia=1, inicio=time(8), fin=time(9),
        )

    def guardar_asignaturas(self, cursos, version=None, quitar_con_horario=()):
        ruta = self.base + "/cursos/"
        if version is None:
            version = self.client.get(ruta).json()["version"]
        return self.escribir("put", ruta, {
            "version": version, "cursos": cursos, "quitar_con_horario": list(quitar_con_horario),
        })

    def test_tabla_restringe_catalogo_por_periodo_y_respeta_las_filas_tp(self):
        self.guardar()
        externa = Asignatura.objects.create(codigo="FUERA", denominacion="Fuera del periodo")
        self.recopilacion.periodo.asignaturas_ofertadas.add(self.asignatura)
        oferta = self.client.get(self.base + "/asignaturas/").json()["asignaturas"]
        self.assertEqual([asignatura["id"] for asignatura in oferta], [self.asignatura.pk])

        fila = {"prioridad": 1, "asignatura_id": self.asignatura.pk, "turno": "M", "plan_ref": "2026"}
        for cambio in [{"asignatura_id": externa.pk}, {"prioridad": 5}, {"turno": "X"}, {"plan_ref": "2024"}]:
            self.assertEqual(self.guardar_asignaturas([{**fila, **cambio}]).status_code, 400)
        self.assertEqual(self.guardar_asignaturas([fila, {**fila, "prioridad": 2}]).status_code, 409)
        self.assertFalse(CursoPropuesto.objects.exists())
        self.assertEqual(self.guardar_asignaturas([fila]).status_code, 200)

    def test_tabla_preserva_los_horarios_al_intercambiar_filas_y_pide_confirmacion_para_retirarlos(self):
        self.guardar()
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        curso = revision.cursos_propuestos.get()
        bloque = curso.opciones.get().bloques.get()
        otra = Asignatura.objects.create(codigo="SEGUNDA", denominacion="Segunda asignatura")
        fila_con_horario = {"prioridad": 2, "asignatura_id": self.asignatura.pk, "turno": "M", "plan_ref": "2023"}
        fila_nueva = {"prioridad": 1, "asignatura_id": otra.pk, "turno": "T", "plan_ref": "2025"}
        inicial = self.client.get(self.base + "/cursos/").json()["version"]
        self.assertEqual(self.guardar_asignaturas([fila_con_horario, fila_nueva], inicial).status_code, 200)
        self.assertEqual(self.guardar_asignaturas([fila_nueva], inicial).status_code, 409)

        self.assertEqual(self.guardar_asignaturas([
            {**fila_con_horario, "prioridad": 1}, {**fila_nueva, "prioridad": 2},
        ]).status_code, 200)
        bloque.refresh_from_db()
        self.assertEqual(bloque.opcion.curso_propuesto_id, curso.pk)
        self.assertEqual(bloque.opcion.curso_propuesto.prioridad, 1)

        pendiente = self.guardar_asignaturas([fila_nueva])
        self.assertEqual(pendiente.status_code, 409)
        self.assertEqual(pendiente.json()["cursos_con_horario"][0]["id"], curso.pk)
        self.assertTrue(BloqueHorario.objects.filter(pk=bloque.pk).exists())
        self.assertEqual(self.guardar_asignaturas([fila_nueva], quitar_con_horario=[curso.pk]).status_code, 200)
        self.assertFalse(BloqueHorario.objects.filter(pk=bloque.pk).exists())

    def test_tabla_guarda_campos_parciales_y_copia_turno_y_plan_en_la_revision(self):
        borrador = self.guardar().json()["borrador"]
        fila = {"prioridad": 1, "asignatura_id": self.asignatura.pk, "turno": "N", "plan_ref": ""}
        respuesta = self.guardar_asignaturas([fila])
        self.assertEqual(respuesta.status_code, 200)
        datos_envio = {"numero": borrador["numero"]}
        self.assertEqual(self.escribir("post", self.base + "/envio/", datos_envio).status_code, 400)

        self.assertEqual(self.guardar_asignaturas([{**fila, "plan_ref": "2018"}]).status_code, 200)
        self.assertEqual(self.escribir("post", self.base + "/envio/", datos_envio).status_code, 200)
        self.assertEqual(self.escribir("post", self.base + "/nueva-revision/", {}).status_code, 200)
        copia = self.client.get(self.base + "/cursos/").json()["cursos"][0]
        self.assertEqual((copia["turno"], copia["plan_ref"]), ("N", "2018"))
        self.assertEqual(self.guardar_asignaturas([{**fila, "turno": "T", "plan_ref": "2025"}]).status_code, 200)
        recibida = self.client.get(self.base + f"/recibida/{borrador['numero']}/").json()["cursos"][0]
        self.assertEqual((recibida["turno"], recibida["plan_ref"]), ("N", "2018"))

    def test_horario_tentativo_guarda_varias_franjas_por_dia_y_valida_el_cuadro(self):
        self.guardar()
        ruta = self.base + "/horario-tentativo/"
        inicial = self.client.get(ruta).json()
        self.assertEqual([dia["id"] for dia in inicial["dias"]], [1, 2, 3, 4, 5])
        self.assertEqual([len(turno["franjas"]) for turno in inicial["turnos"]], [3, 3, 3])
        self.assertEqual(inicial["franjas"], [])
        self.assertEqual(inicial["turnos_habilitados"], [])
        self.assertEqual(self.escribir("put", ruta, {
            "version": inicial["version"], "franjas": [{"dia": 1, "franja": "M1"}],
        }).status_code, 400)
        nocturna = Asignatura.objects.create(codigo="NOCHE", denominacion="Curso noche")
        self.assertEqual(self.guardar_asignaturas([
            {"prioridad": 1, "asignatura_id": self.asignatura.pk, "turno": "M", "plan_ref": "2026"},
            {"prioridad": 2, "asignatura_id": nocturna.pk, "turno": "N", "plan_ref": "2026"},
        ]).status_code, 200)
        inicial = self.client.get(ruta).json()
        self.assertEqual(inicial["turnos_habilitados"], ["M", "N"])
        version = inicial["version"]
        seleccion = [{"dia": 4, "franja": "N3"}, {"dia": 1, "franja": "M2"}, {"dia": 1, "franja": "M1"}]
        for franjas in [[{"dia": 6, "franja": "M1"}], [{"dia": 1, "franja": "T4"}], [{"dia": 1, "franja": "T1"}], [seleccion[0]] * 2]:
            self.assertEqual(self.escribir("put", ruta, {"version": version, "franjas": franjas}).status_code, 400)
        self.assertEqual(self.client.get(ruta).json(), inicial)

        guardado = self.escribir("put", ruta, {"version": version, "franjas": seleccion})
        self.assertEqual(guardado.status_code, 200)
        horario = [
            {"dia": 1, "franja": "M1", "turno": "Mañana", "inicio": "08:00", "fin": "09:30"},
            {"dia": 1, "franja": "M2", "turno": "Mañana", "inicio": "09:40", "fin": "11:10"},
            {"dia": 4, "franja": "N3", "turno": "Noche", "inicio": "21:00", "fin": "22:30"},
        ]
        self.assertEqual(self.client.get(ruta).json()["franjas"], horario)
        self.assertEqual(self.client.get(self.base + "/revision/").json()["horario_tentativo"], horario)
        self.assertEqual(self.escribir("put", ruta, {"version": version, "franjas": seleccion}).status_code, 200)
        self.assertEqual(Auditoria.objects.filter(operacion="GUARDAR_HORARIO_TENTATIVO").count(), 1)
        self.assertEqual(self.escribir("put", ruta, {"version": version, "franjas": []}).status_code, 409)

        self.recopilacion.estado = Recopilacion.Estado.CERRADA
        self.recopilacion.save(update_fields=["estado"])
        self.assertEqual(self.escribir("put", ruta, {"version": guardado.json()["version"], "franjas": []}).status_code, 409)
        self.assertEqual(self.client.get(ruta).json()["franjas"], horario)

    def test_envio_con_horario_tentativo_sin_alternativas_conserva_la_revision_recibida(self):
        self.guardar()
        revision = RevisionFicha.objects.get()
        self.assertEqual(self.guardar_asignaturas([{
            "prioridad": 1, "asignatura_id": self.asignatura.pk, "turno": "T", "plan_ref": "2026",
        }]).status_code, 200)
        ruta = self.base + "/horario-tentativo/"
        version = self.client.get(ruta).json()["version"]
        guardado = self.escribir("put", ruta, {
            "version": version, "franjas": [{"dia": 5, "franja": "T1"}],
        }).json()["franjas"]
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": revision.numero}).status_code, 200)
        self.assertEqual(self.escribir("post", self.base + "/nueva-revision/", {}).status_code, 200)
        copia = self.client.get(ruta).json()
        self.assertEqual(copia["franjas"], guardado)
        self.assertEqual(self.guardar_asignaturas([{
            "prioridad": 1, "asignatura_id": self.asignatura.pk, "turno": "M", "plan_ref": "2026",
        }]).status_code, 200)
        self.assertEqual(self.client.get(ruta).json()["franjas"], guardado)
        self.assertEqual(self.client.get(self.base + "/revision/").json()["observaciones"][0]["etapa"], "horario")
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": 2}).status_code, 400)
        self.assertEqual(self.escribir("put", ruta, {"version": copia["version"], "franjas": []}).json()["franjas"], [])
        ruta_recibida = self.base + f"/recibida/{revision.numero}/"
        recibida = self.client.get(ruta_recibida).json()
        self.assertEqual(recibida["horario_tentativo"], guardado)
        self.assertEqual(recibida["cursos"][0]["opciones"], [])

        responsable = get_user_model().objects.create_user(username="responsable_horario_tentativo")
        responsable.user_permissions.add(Permission.objects.get(codename="view_convocado"))
        self.client.force_login(responsable)
        ruta_gestion = f"/api/gestion/recopilaciones/{self.recopilacion.pk}/convocados/{self.convocado.pk}/recibida/{revision.numero}/"
        self.assertEqual(self.client.get(ruta_gestion).json()["horario_tentativo"], guardado)
        self.assertEqual(self.client.get(ruta).status_code, 404)

    def test_carga_f03_preserva_ceros_y_borrador_parcial_al_cambiar_dedicacion(self):
        ruta = self.base + "/carga-no-lectiva/f03/"
        self.guardar()
        self.assertEqual(self.client.get(ruta).status_code, 403)
        self.guardar({**self.datos, "dedicacion": "TC"})
        inicial = self.client.get(ruta).json()
        valores = {**inicial["valores"], "renacyt": "No", "investigador": "Sí", "INVESTIGACION": [{
            "actividad": "Investigación", "rol": "Miembro A o B", "horas": "0",
        }]}
        valores_negativos = {**valores, "INVESTIGACION": [{**valores["INVESTIGACION"][0], "horas": "-1"}]}
        negativo = self.escribir("put", ruta, {"version": inicial["version"], "valores": valores_negativos})
        self.assertEqual(negativo.status_code, 400)
        self.assertIn("Horas", negativo.json()["error"])
        respuesta = self.escribir("put", ruta, {"version": inicial["version"], "valores": valores})
        self.assertEqual(respuesta.status_code, 200)
        guardado = respuesta.json()["valores"]
        self.assertEqual(guardado["thi"], "0.00")
        self.assertEqual(guardado["thcnl"], "0.00")
        self.assertEqual(guardado["thga"], "")
        self.assertEqual(guardado["INVESTIGACION"][0]["horas"], "0")
        self.assertEqual((guardado["renacyt"], guardado["investigador"]), ("No", "Sí"))
        self.assertNotIn("renacyt", guardado["INVESTIGACION"][0])
        self.guardar()
        self.assertEqual(self.client.get(ruta).status_code, 403)
        self.assertIsNone(self.client.get(self.base + "/revision/").json()["carga_no_lectiva_f03"])
        self.guardar({**self.datos, "dedicacion": "DE"})
        self.assertEqual(self.client.get(ruta).json()["valores"], guardado)

    def test_investigacion_conserva_respuestas_anteriores_y_declara_condiciones_una_vez(self):
        self.guardar({**self.datos, "dedicacion": "TC"})
        revision = RevisionFicha.objects.get()
        revista = {"actividad": "Revista", "rol": "Miembro A", "horas": "15.00", "renacyt": "Sí", "investigador": "No"}
        congreso = {"actividad": "Congreso", "rol": "Miembro B", "horas": "3.00", "renacyt": "No", "investigador": "No"}
        anterior = {"INVESTIGACION": [revista, congreso], "EXTENSION": [], "GESTION": [], "thi": "25.00", "thga": "", "thcnl": ""}
        revision.carga_no_lectiva_f03 = anterior
        revision.save(update_fields=["carga_no_lectiva_f03"])
        ruta = self.base + "/carga-no-lectiva/f03/"
        carga = self.client.get(ruta).json()
        self.assertEqual(carga["valores"]["renacyt"], "")
        self.assertEqual(carga["valores"]["investigador"], "No")
        self.assertEqual(carga["valores"]["INVESTIGACION"], [{**revista, "horas": "15"}, {**congreso, "horas": "3"}])
        self.assertEqual(carga["valores"]["thi"], "18.00")
        revision.refresh_from_db()
        self.assertEqual(revision.carga_no_lectiva_f03, anterior)

        for respuesta in ("Tal vez", True):
            rechazo = self.escribir("put", ruta, {
                "version": carga["version"], "valores": {**carga["valores"], "renacyt": respuesta},
            })
            self.assertEqual(rechazo.status_code, 400)
        nuevos = {**carga["valores"], "renacyt": "Sí", "thi": "16.00"}
        guardado = self.escribir("put", ruta, {"version": carga["version"], "valores": nuevos})
        self.assertEqual(guardado.status_code, 200)
        esperado = {**nuevos, "thi": "18.00", "thcnl": "18.00"}
        self.assertEqual(self.client.get(self.base + "/revision/").json()["carga_no_lectiva_f03"]["valores"], esperado)

    def test_carga_f03_enviada_representa_los_totales_y_la_actividad_legacy(self):
        self.guardar({**self.datos, "dedicacion": "DE"})
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        revision.cargas_no_lectivas.create(tipo="INVESTIGACION", actividad="Investigación anterior", horas=6)
        revision.cargas_no_lectivas.create(tipo="EXTENSION", actividad="Proyecto anterior", horas=1)
        revision.cargas_no_lectivas.create(tipo="GESTION", actividad="Gestión anterior", horas=Decimal("4.25"))
        ruta = self.base + "/carga-no-lectiva/f03/"
        inicial = self.client.get(ruta).json()
        self.assertEqual(inicial["valores"]["EXTENSION"][0]["actividad"], "Proyecto anterior")
        self.assertEqual(inicial["valores"]["thga"], "4.25")
        valores = {**inicial["valores"], "thi": "99.00", "thcnl": "99.00"}
        self.assertEqual(self.escribir("put", ruta, {"version": inicial["version"], "valores": valores}).status_code, 200)
        esperado = {**valores, "thi": "6.00", "thga": "4.25", "thcnl": "11.25"}
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": revision.numero}).status_code, 200)
        self.assertEqual(self.escribir("post", self.base + "/nueva-revision/", {}).status_code, 200)
        nuevo = self.client.get(ruta).json()
        self.assertEqual(nuevo["valores"], esperado)
        editado = {**esperado, "thga": "9.00"}
        actualizado = self.escribir("put", ruta, {"version": nuevo["version"], "valores": editado})
        self.assertEqual(actualizado.status_code, 200)
        self.assertEqual(actualizado.json()["valores"]["thga"], "9.00")
        self.assertEqual(actualizado.json()["valores"]["thcnl"], "16.00")
        recibida = self.client.get(self.base + "/recibida/1/").json()
        self.assertEqual(recibida["carga_no_lectiva_f03"]["valores"], esperado)

    def test_carga_f03_suma_las_tres_secciones_y_preserva_totales_historicos(self):
        self.guardar({**self.datos, "dedicacion": "TC"})
        ruta = self.base + "/carga-no-lectiva/f03/"
        carga = self.client.get(ruta).json()
        gestion = next(apartado for apartado in carga["apartados"] if apartado["id"] == "GESTION")
        self.assertEqual(gestion["grupos"][1]["titulo"], "Presidente o miembro")
        actividades_gestion = [
            {"cargo": "Comisión", "rol": "Presidente", "actividad": "Comisión docente", "horas": "2.25", "resolucion": "012-R"},
            {"cargo": "Asesoría de tesis", "respuesta": "Sí", "resolucion": "013-R"},
            {"cargo": "Tutoría universitaria", "respuesta": "No"},
        ]
        valores = {
            **carga["valores"], "GESTION": actividades_gestion, "thga": "5.25",
            "INVESTIGACION": [{"horas": "2"}, {"horas": "4.00"}, {"actividad": "Investigación pendiente"}],
            "EXTENSION": [
                {"actividad": "Proyecto 1", "rol": "Responsable", "horas": "1.15"},
                {"actividad": "Proyecto 2", "rol": "Miembro", "horas": "1.65"},
                {"actividad": "Proyecto pendiente", "rol": "Miembro"},
            ],
        }
        del valores["thi"]
        del valores["thcnl"]
        guardado = self.escribir("put", ruta, {"version": carga["version"], "valores": valores})
        self.assertEqual(guardado.status_code, 200)
        self.assertEqual(guardado.json()["valores"]["thi"], "6.00")
        self.assertEqual(guardado.json()["valores"]["thga"], "5.25")
        self.assertEqual(guardado.json()["valores"]["thcnl"], "14.05")
        self.assertEqual(guardado.json()["valores"]["GESTION"], actividades_gestion)

        # Una revisión enviada antes del cálculo automático conserva su total registrado.
        revision = RevisionFicha.objects.get()
        revision.carga_no_lectiva_f03["thi"] = "8.45"
        revision.carga_no_lectiva_f03["thga"] = "7.00"
        revision.carga_no_lectiva_f03["thcnl"] = "16.50"
        revision.estado = RevisionFicha.Estado.ENVIADA
        revision.enviada_en = datetime.now(dt_timezone.utc)
        revision.save(update_fields=["carga_no_lectiva_f03", "estado", "enviada_en"])
        recibida = self.client.get(self.base + "/recibida/1/").json()
        self.assertEqual(recibida["carga_no_lectiva_f03"]["valores"]["thi"], "8.45")
        self.assertEqual(recibida["carga_no_lectiva_f03"]["valores"]["thga"], "7.00")
        self.assertEqual(recibida["carga_no_lectiva_f03"]["valores"]["thcnl"], "16.50")
        self.assertEqual(self.escribir("post", self.base + "/nueva-revision/", {}).status_code, 200)
        nuevo = self.client.get(ruta).json()["valores"]
        self.assertEqual(nuevo["thi"], "6.00")
        self.assertEqual(nuevo["thga"], "7.00")
        self.assertEqual(nuevo["thcnl"], "15.80")

    def test_gestion_acepta_borrador_sin_total_y_exige_declararlo_para_enviar(self):
        self.guardar({**self.datos, "dedicacion": "TC"})
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        ruta = self.base + "/carga-no-lectiva/f03/"
        envio = self.base + "/envio/"
        carga = self.client.get(ruta).json()
        asesor = {"cargo": "Asesoría de tesis", "respuesta": "Sí", "resolucion": "013-R"}
        tutor = {"cargo": "Tutoría universitaria", "respuesta": "No"}
        valores = {**carga["valores"], "GESTION": [asesor, tutor]}

        invalidos = [
            {**valores, "GESTION": [{**asesor, "respuesta": "Tal vez"}]},
            {**valores, "GESTION": [{**asesor, "cargo": "Cargo directivo"}]},
            {**valores, "thga": "-1"},
        ]
        for datos in invalidos:
            respuesta = self.escribir("put", ruta, {"version": carga["version"], "valores": datos})
            self.assertEqual(respuesta.status_code, 400)

        borrador = self.escribir("put", ruta, {"version": carga["version"], "valores": valores})
        self.assertEqual(borrador.status_code, 200)
        self.assertEqual(borrador.json()["valores"]["thga"], "")
        respuesta = self.escribir("post", envio, {"numero": revision.numero})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("Gestión administrativa", respuesta.json()["error"])

        guardado = self.escribir("put", ruta, {"version": borrador.json()["version"], "valores": {**valores, "thga": "0"}})
        self.assertEqual(guardado.status_code, 200)
        self.assertEqual(self.escribir("post", envio, {"numero": revision.numero}).status_code, 200)
        recibida = self.client.get(self.base + "/recibida/1/").json()["carga_no_lectiva_f03"]["valores"]
        self.assertEqual(recibida["GESTION"], [asesor, tutor])
        self.assertEqual((recibida["thga"], recibida["thcnl"]), ("0.00", "0.00"))

    def test_apartados_sin_asignacion_se_conservan_en_la_ficha_recibida(self):
        self.guardar({**self.datos, "dedicacion": "TC"})
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        ruta = self.base + "/carga-no-lectiva/f03/"
        inicial = self.client.get(ruta).json()
        self.assertNotIn("sin_asignacion", inicial["valores"])
        valores = {
            **inicial["valores"],
            "sin_asignacion": ["GESTION", "INVESTIGACION"],
            "renacyt": "Sí",
            "investigador": "Sí",
            "EXTENSION": [{"actividad": "Proyecto", "rol": "Miembro", "horas": "5"}],
        }
        respuesta = self.escribir("put", ruta, {"version": inicial["version"], "valores": valores})
        self.assertEqual(respuesta.status_code, 200)
        carga = respuesta.json()["valores"]
        self.assertEqual(carga["sin_asignacion"], ["INVESTIGACION", "GESTION"])
        self.assertEqual((carga["thi"], carga["thga"], carga["thcnl"]), ("0.00", "0.00", "5.00"))
        self.assertEqual((carga["renacyt"], carga["investigador"]), ("Sí", "Sí"))
        resumen = self.client.get(self.base + "/revision/").json()
        self.assertEqual(resumen["observaciones"], [])
        self.assertEqual(resumen["carga_no_lectiva_f03"]["valores"], carga)
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": revision.numero}).status_code, 200)
        self.assertEqual(self.escribir("post", self.base + "/nueva-revision/", {}).status_code, 200)
        copia = self.client.get(ruta).json()
        self.assertEqual(copia["valores"], carga)

        respuesta = self.escribir("put", ruta, {
            "version": copia["version"],
            "valores": {**carga, "sin_asignacion": ["INVESTIGACION"], "thga": "2"},
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["valores"]["thcnl"], "7.00")
        recibida = self.client.get(self.base + "/recibida/1/").json()
        self.assertEqual(recibida["carga_no_lectiva_f03"]["valores"], carga)

        responsable = get_user_model().objects.create_user(username="responsable_sin_asignacion")
        responsable.user_permissions.add(Permission.objects.get(codename="view_convocado"))
        self.client.force_login(responsable)
        consulta = f"/api/gestion/recopilaciones/{self.recopilacion.pk}/convocados/{self.convocado.pk}/recibida/1/"
        self.assertEqual(self.client.get(consulta).json()["carga_no_lectiva_f03"]["valores"], carga)

    def test_apartados_sin_asignacion_rechazan_datos_contradictorios(self):
        self.guardar({**self.datos, "dedicacion": "DE"})
        ruta = self.base + "/carga-no-lectiva/f03/"
        inicial = self.client.get(ruta).json()
        valores = inicial["valores"]
        invalidos = [
            {**valores, "sin_asignacion": "GESTION"},
            {**valores, "sin_asignacion": ["OTRO"]},
            {**valores, "sin_asignacion": ["INVESTIGACION"], "INVESTIGACION": [{"actividad": "Revista"}]},
            {**valores, "sin_asignacion": ["EXTENSION"], "EXTENSION": [{"actividad": "Proyecto"}]},
            {**valores, "sin_asignacion": ["GESTION"], "GESTION": [{"cargo": "Cargo directivo"}]},
            {**valores, "sin_asignacion": ["GESTION"], "thga": "2"},
        ]
        for datos in invalidos:
            with self.subTest(datos=datos):
                respuesta = self.escribir("put", ruta, {"version": inicial["version"], "valores": datos})
                self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(self.client.get(ruta).json(), inicial)

        respuesta = self.escribir("put", ruta, {
            "version": inicial["version"], "valores": {**valores, "sin_asignacion": ["EXTENSION"]},
        })
        self.assertEqual(respuesta.status_code, 200)
        carga = respuesta.json()["valores"]
        self.assertEqual((carga["thi"], carga["thga"], carga["thcnl"]), ("", "", "0.00"))
        registro = {"tipo": "EXTENSION", "actividad": "Proyecto", "horas": "5"}
        self.assertEqual(self.escribir("post", self.base + "/carga-no-lectiva/", registro).status_code, 409)
        self.assertEqual(self.client.get(ruta).json()["valores"], carga)

    def test_investigacion_exige_horas_enteras_al_guardar_y_enviar(self):
        self.guardar({**self.datos, "dedicacion": "TC"})
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        ruta_legacy = self.base + "/carga-no-lectiva/"
        ruta_carga = ruta_legacy + "f03/"
        ruta_envio = self.base + "/envio/"
        investigacion = {"actividad": "Revista", "horas": "0.16"}
        carga = self.client.get(ruta_carga).json()
        valores = {**carga["valores"], "INVESTIGACION": [investigacion]}
        rechazo = self.escribir("put", ruta_carga, {"version": carga["version"], "valores": valores})
        self.assertEqual(rechazo.status_code, 400)
        self.assertIn("número entero", rechazo.json()["error"])
        self.assertEqual(self.escribir("post", ruta_legacy, {**investigacion, "tipo": "INVESTIGACION"}).status_code, 400)

        revision.cargas_no_lectivas.create(tipo="INVESTIGACION", **investigacion)
        observaciones = self.client.get(self.base + "/revision/").json()["observaciones"]
        self.assertEqual(len(observaciones), 2)
        self.assertEqual(observaciones[0]["etapa"], "carga")
        self.assertIn("número entero", observaciones[0]["mensaje"])
        self.assertEqual(self.escribir("post", ruta_envio, {"numero": revision.numero}).status_code, 400)

        carga = self.client.get(ruta_carga).json()
        valores = {**carga["valores"], "thga": "0", "INVESTIGACION": [{**investigacion, "horas": "8.00"}]}
        guardado = self.escribir("put", ruta_carga, {"version": carga["version"], "valores": valores})
        self.assertEqual(guardado.status_code, 200)
        self.assertEqual(guardado.json()["valores"]["INVESTIGACION"][0]["horas"], "8")
        self.assertEqual(self.escribir("post", ruta_envio, {"numero": revision.numero}).status_code, 200)

    def test_cerseu_valida_el_tope_por_rol_al_guardar_y_enviar(self):
        self.guardar({**self.datos, "dedicacion": "TC"})
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        ruta_carga = self.base + "/carga-no-lectiva/f03/"
        ruta_envio = self.base + "/envio/"
        carga = self.client.get(ruta_carga).json()
        for rol, horas, mensaje in (
            ("Responsable", "10.01", "hasta 10 horas"),
            ("Miembro", "5.01", "hasta 5 horas"),
            ("", "2", "elige un rol"),
        ):
            with self.subTest(rol=rol):
                valores = {**carga["valores"], "EXTENSION": [{"rol": rol, "horas": horas}]}
                respuesta = self.escribir("put", ruta_carga, {"version": carga["version"], "valores": valores})
                self.assertEqual(respuesta.status_code, 400)
                self.assertIn(mensaje, respuesta.json()["error"])
        self.assertEqual(self.client.get(ruta_carga).json()["valores"], carga["valores"])

        # Un borrador guardado antes de aplicar los topes debe corregirse antes de enviar.
        proyectos = [{"rol": "Responsable", "horas": "10.00"}, {"rol": "Miembro", "horas": "8.00"}]
        revision.carga_no_lectiva_f03 = {**carga["valores"], "thga": "0.00", "EXTENSION": proyectos}
        revision.save(update_fields=["carga_no_lectiva_f03"])
        observaciones = self.client.get(self.base + "/revision/").json()["observaciones"]
        self.assertEqual(observaciones, [{"etapa": "carga", "mensaje": "CERSEU, proyecto 2: Miembro admite hasta 5 horas."}])
        self.assertEqual(self.escribir("post", ruta_envio, {"numero": revision.numero}).status_code, 400)

        carga = self.client.get(ruta_carga).json()
        proyectos[1]["horas"] = "5"
        valores = {**carga["valores"], "EXTENSION": proyectos}
        guardado = self.escribir("put", ruta_carga, {"version": carga["version"], "valores": valores})
        self.assertEqual(guardado.status_code, 200)
        self.assertEqual(guardado.json()["valores"]["thcnl"], "15.00")
        self.assertEqual(self.escribir("post", ruta_envio, {"numero": revision.numero}).status_code, 200)

    def test_identificacion_se_muestra_sin_crear_borrador(self):
        datos = self.client.get(self.base + "/borrador/").json()
        self.assertIsNone(datos["borrador"])
        self.assertEqual(datos["docente"], {
            "codigo_docente": self.docente.codigo, "nombres": self.docente.nombres,
            "contacto": self.docente.contacto,
        })
        self.assertFalse(Declaracion.objects.exists())

    def test_guarda_y_recupera_datos_completos(self):
        respuesta = self.guardar()
        self.assertEqual(respuesta.status_code, 200)
        borrador = respuesta.json()["borrador"]
        self.assertEqual(borrador["numero"], 1)
        for campo, valor in self.datos.items():
            self.assertEqual(borrador[campo], valor)
        self.assertEqual(self.client.get(self.base + "/borrador/").json()["borrador"], borrador)
        revision = RevisionFicha.objects.get()
        self.assertEqual(revision.horas_dedicacion, Decimal("12"))
        self.assertEqual(revision.codigo_docente, self.docente.codigo)

    def test_borrador_incompleto_y_ceros_son_validos(self):
        datos = {campo: "" for campo in self.datos}
        self.assertEqual(self.guardar(datos).status_code, 200)
        revision = RevisionFicha.objects.get()
        self.assertIsNone(revision.horas_dedicacion)
        self.assertEqual(revision.correo, "")
        datos["horas_dedicacion"] = "0"
        self.assertEqual(self.guardar(datos).json()["borrador"]["horas_dedicacion"], "0")

    def test_contrato_anterior_no_borra_campos_nuevos(self):
        self.guardar()
        antiguos = {"contacto": "Contacto anterior actualizado", "categoria": "Otra categoría", "dedicacion": "TP"}
        respuesta = self.guardar(antiguos)
        self.assertEqual(respuesta.status_code, 200)
        borrador = respuesta.json()["borrador"]
        for campo in ("telefono", "correo", "horas_dedicacion"):
            self.assertEqual(borrador[campo], self.datos[campo])
        self.assertEqual(borrador["contacto"], antiguos["contacto"])

    def test_contrato_anterior_admite_dedicacion_textual(self):
        antiguos = {"contacto": "Referencia anterior", "categoria": "Histórica", "dedicacion": "Tiempo parcial"}
        self.assertEqual(self.guardar(antiguos).status_code, 200)
        actualizados = {**self.datos, **antiguos}
        self.assertEqual(self.guardar(actualizados).status_code, 200)
        self.assertEqual(RevisionFicha.objects.get().dedicacion, "Tiempo parcial")
        actualizados["dedicacion"] = "TC"
        self.assertEqual(self.guardar(actualizados).status_code, 200)

    def test_dedicacion_nueva_extendida_debe_ser_reconocida(self):
        respuesta = self.guardar({**self.datos, "dedicacion": "OTRA"})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("DE, TC o TP", respuesta.json()["error"])
        self.assertFalse(Declaracion.objects.exists())

    def test_limpiar_campos_nuevos_no_altera_contacto_anterior(self):
        self.guardar()
        vacios = {**self.datos, "telefono": "", "correo": "", "horas_dedicacion": ""}
        self.assertEqual(self.guardar(vacios).status_code, 200)
        revision = RevisionFicha.objects.get()
        self.assertEqual(revision.contacto, self.datos["contacto"])
        self.assertEqual(revision.telefono, "")
        self.assertEqual(revision.correo, "")
        self.assertIsNone(revision.horas_dedicacion)

    def test_validacion_no_guarda_parcialmente(self):
        self.guardar()
        antes = list(RevisionFicha.objects.values())
        casos = [
            {"correo": "sin-arroba"}, {"correo": 42}, {"telefono": 123},
            {"telefono": "1" * 31}, {"categoria": "x" * 101},
            {"horas_dedicacion": "-1"}, {"horas_dedicacion": "1.50"}, {"horas_dedicacion": "1.234"},
            {"horas_dedicacion": "10000"}, {"horas_dedicacion": "NaN"},
            {"horas_dedicacion": True},
        ]
        for cambio in casos:
            with self.subTest(cambio=cambio):
                respuesta = self.guardar({**self.datos, **cambio})
                self.assertEqual(respuesta.status_code, 400)
                self.assertTrue(respuesta.json()["error"])
                self.assertEqual(list(RevisionFicha.objects.values()), antes)

    def test_rechaza_suplantacion_y_payloads_incorrectos(self):
        for cambio in ({"nombres": "Otra persona"}, {"codigo_docente": "FALSO"}, {"extra": "valor"}):
            with self.subTest(cambio=cambio):
                self.assertEqual(self.guardar({**self.datos, **cambio}).status_code, 400)
        for datos in ([], None, {}, {"categoria": "Auxiliar"}):
            with self.subTest(datos=datos):
                respuesta = self.escribir("put", self.base + "/borrador/", datos)
                self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(RevisionFicha.objects.exists())

    def test_recopilacion_cerrada_no_admite_cambios(self):
        self.guardar()
        antes = list(RevisionFicha.objects.values())
        self.recopilacion.estado = Recopilacion.Estado.CERRADA
        self.recopilacion.save(update_fields=["estado"])
        self.assertEqual(self.guardar({**self.datos, "correo": "otro@example.invalid"}).status_code, 409)
        self.assertEqual(list(RevisionFicha.objects.values()), antes)
        self.assertEqual(self.client.get(self.base + "/borrador/").status_code, 200)

    def test_autenticacion_convocatoria_activa_y_csrf(self):
        anonimo = Client(HTTP_HOST="127.0.0.1")
        self.assertEqual(anonimo.get(self.base + "/borrador/").status_code, 401)
        ajeno = Client(HTTP_HOST="127.0.0.1")
        ajeno.force_login(self.ajeno)
        self.assertEqual(ajeno.get(self.base + "/borrador/").status_code, 404)
        sin_csrf = self.client.put(
            self.base + "/borrador/", data=json.dumps(self.datos), content_type="application/json",
        )
        self.assertEqual(sin_csrf.status_code, 403)
        self.convocado.activo = False
        self.convocado.save(update_fields=["activo"])
        self.assertEqual(self.client.get(self.base + "/borrador/").status_code, 404)
        self.assertEqual(self.guardar().status_code, 404)
        self.assertFalse(RevisionFicha.objects.exists())

    def test_cerrar_sesion_exige_csrf_y_conserva_la_ficha(self):
        self.guardar()
        antes = list(RevisionFicha.objects.values())
        self.assertEqual(self.client.delete("/api/sesion/").status_code, 403)
        self.assertTrue(self.client.get("/api/sesion/").json()["autenticado"])
        respuesta = self.escribir("delete", "/api/sesion/", {})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.json()["autenticado"])
        self.assertEqual(respuesta.json()["convocatorias"], [])
        self.assertIsNone(respuesta.json()["recopilaciones_gestion"])
        self.assertFalse(respuesta.json()["puede_cambiar_estado"])
        self.assertEqual(self.client.get(self.base + "/borrador/").status_code, 401)
        self.assertEqual(list(RevisionFicha.objects.values()), antes)

    def test_permite_ingresar_de_nuevo_despues_de_cerrar_sesion(self):
        self.usuario.set_password("clave-ficticia-para-prueba-login")
        self.usuario.save(update_fields=["password"])
        salida = self.escribir("delete", "/api/sesion/", {})
        self.token = salida.json()["csrfToken"]
        entrada = self.escribir("post", "/api/sesion/", {
            "usuario": self.usuario.username, "clave": "clave-ficticia-para-prueba-login",
        })
        self.assertEqual(entrada.status_code, 200)
        self.assertTrue(entrada.json()["autenticado"])
        self.assertTrue(self.client.get("/api/sesion/").json()["autenticado"])
        self.assertEqual(self.client.get(self.base + "/borrador/").status_code, 200)

    def test_nueva_revision_copia_campos_y_conserva_el_envio(self):
        self.guardar()
        enviada = RevisionFicha.objects.get()
        self.agregar_opcion_valida(enviada)
        fecha_borrador = enviada.actualizada_en
        respuesta = self.escribir("post", self.base + "/envio/", {"numero": 1})
        self.assertEqual(respuesta.status_code, 200)
        recibida = respuesta.json()
        enviada.refresh_from_db()
        anterior = {campo: getattr(enviada, campo) for campo in self.datos}
        fecha = enviada.enviada_en
        self.assertEqual(enviada.actualizada_en, fecha_borrador)
        fecha_actualizacion = enviada.actualizada_en
        nueva = self.escribir("post", self.base + "/nueva-revision/", {})
        self.assertEqual(nueva.status_code, 200)
        self.assertEqual(nueva.json()["borrador"]["numero"], 2)
        self.assertIsNotNone(nueva.json()["borrador"]["actualizada_en"])
        for campo in self.datos:
            self.assertEqual(nueva.json()["borrador"][campo], self.datos[campo])
        cambios = {**self.datos, "correo": "revision2@example.invalid", "horas_dedicacion": "15.00"}
        self.assertEqual(self.guardar(cambios).status_code, 200)
        enviada.refresh_from_db()
        self.assertEqual({campo: getattr(enviada, campo) for campo in self.datos}, anterior)
        self.assertEqual(enviada.enviada_en, fecha)
        self.assertEqual(enviada.actualizada_en, fecha_actualizacion)
        self.assertEqual(self.client.get(self.base + "/envio/").json(), recibida)
        self.assertEqual(RevisionFicha.objects.count(), 2)

    def test_no_infiere_contacto_antiguo_ni_agrega_obligatoriedad_al_envio(self):
        antiguos = {"contacto": "correo@anterior.invalid / 123456", "categoria": "", "dedicacion": ""}
        self.assertEqual(self.guardar(antiguos).status_code, 200)
        revision = RevisionFicha.objects.get()
        self.assertEqual(revision.telefono, "")
        self.assertEqual(revision.correo, "")
        self.assertIsNone(revision.horas_dedicacion)
        self.agregar_opcion_valida(revision)
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": 1}).status_code, 200)

    def test_fecha_se_actualiza_al_guardar_y_persiste_sin_cambiar_en_consultas(self):
        primera_fecha = datetime(2026, 11, 11, 15, 0, tzinfo=dt_timezone.utc)
        segunda_fecha = primera_fecha + timedelta(minutes=5)
        with patch("disponibilidad.views.timezone.now", return_value=primera_fecha):
            primera = self.guardar().json()["borrador"]
        self.assertEqual(primera["actualizada_en"], primera_fecha.isoformat())
        revision = RevisionFicha.objects.get()
        creada_en = revision.creada_en
        with patch("disponibilidad.views.timezone.now", return_value=segunda_fecha):
            self.assertEqual(self.client.get(self.base + "/borrador/").json()["borrador"], primera)
            segunda = self.guardar().json()["borrador"]
        self.assertEqual(segunda["actualizada_en"], segunda_fecha.isoformat())
        self.assertEqual(self.client.get(self.base + "/borrador/").json()["borrador"], segunda)
        revision.refresh_from_db()
        self.assertEqual(revision.creada_en, creada_en)
        self.assertEqual(revision.actualizada_en, segunda_fecha)
        rechazada = self.guardar({**self.datos, "actualizada_en": primera_fecha.isoformat()})
        self.assertEqual(rechazada.status_code, 400)
        revision.refresh_from_db()
        self.assertEqual(revision.actualizada_en, segunda_fecha)

    def test_revision_historica_sin_fecha_no_recibe_una_fecha_inventada(self):
        self.guardar()
        RevisionFicha.objects.update(actualizada_en=None)
        self.assertIsNone(self.client.get(self.base + "/borrador/").json()["borrador"]["actualizada_en"])
        self.recopilacion.estado = Recopilacion.Estado.CERRADA
        self.recopilacion.save(update_fields=["estado"])
        self.assertEqual(self.guardar().status_code, 409)
        self.assertIsNone(RevisionFicha.objects.get().actualizada_en)

    def test_cursos_opciones_y_actividades_actualizan_la_fecha_solo_si_se_guardan(self):
        inicio = datetime(2026, 11, 11, 15, 0, tzinfo=dt_timezone.utc)
        with patch("disponibilidad.views.timezone.now", return_value=inicio):
            self.guardar()

        def fecha():
            return self.client.get(self.base + "/borrador/").json()["borrador"]["actualizada_en"]

        def guardar_en(minuto, metodo, ruta, datos):
            with patch("disponibilidad.views.timezone.now", return_value=inicio + timedelta(minutes=minuto)):
                return self.escribir(metodo, ruta, datos)

        curso_datos = {"asignatura_id": self.asignatura.pk, "prioridad": 1}
        curso = guardar_en(1, "post", self.base + "/cursos/", curso_datos)
        self.assertEqual(curso.status_code, 201)
        self.assertEqual(fecha(), (inicio + timedelta(minutes=1)).isoformat())
        self.assertEqual(guardar_en(2, "post", self.base + "/cursos/", curso_datos).status_code, 409)
        self.assertEqual(fecha(), (inicio + timedelta(minutes=1)).isoformat())

        ruta = self.base + f"/cursos/{curso.json()['curso']['id']}/opciones/"
        bloques = {"bloques": [{"dia": 1, "inicio": "08:00", "fin": "09:00"}]}
        opcion = guardar_en(2, "post", ruta, bloques)
        self.assertEqual(opcion.status_code, 201)
        self.assertEqual(fecha(), (inicio + timedelta(minutes=2)).isoformat())
        edicion = ruta + str(opcion.json()["opcion"]["id"]) + "/"
        self.assertEqual(guardar_en(3, "put", edicion, bloques).status_code, 200)
        self.assertEqual(fecha(), (inicio + timedelta(minutes=3)).isoformat())
        invalidos = {"bloques": [{"dia": 1, "inicio": "10:00", "fin": "09:00"}]}
        self.assertEqual(guardar_en(4, "put", edicion, invalidos).status_code, 400)
        self.assertEqual(fecha(), (inicio + timedelta(minutes=3)).isoformat())
        actividad = {"tipo": "GESTION", "actividad": "Actividad de prueba", "horas": "2.00"}
        self.assertEqual(guardar_en(4, "post", self.base + "/carga-no-lectiva/", actividad).status_code, 201)
        self.assertEqual(fecha(), (inicio + timedelta(minutes=4)).isoformat())
        self.assertEqual(guardar_en(5, "post", self.base + "/carga-no-lectiva/", {**actividad, "horas": "-1"}).status_code, 400)
        self.assertEqual(fecha(), (inicio + timedelta(minutes=4)).isoformat())

    def test_fallo_de_fecha_revierte_tambien_los_datos_del_guardado(self):
        self.guardar()
        antes = list(RevisionFicha.objects.values())
        with patch("disponibilidad.views.registrar_actualizacion_borrador", side_effect=RuntimeError("Fallo de prueba")):
            with self.assertRaisesMessage(RuntimeError, "Fallo de prueba"):
                self.guardar({**self.datos, "categoria": "Cambio que debe revertirse"})
        self.assertEqual(list(RevisionFicha.objects.values()), antes)

    def test_revision_sin_borrador_solo_consulta_y_no_crea_registros(self):
        respuesta = self.client.get(self.base + "/revision/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json(), {
            "borrador": None, "estado_recopilacion": "ABIERTA",
            "cursos": [], "horario_tentativo": [], "actividades": [], "observaciones": [],
        })
        self.assertIn("no-store", respuesta.headers["Cache-Control"])
        self.assertFalse(Declaracion.objects.exists())
        self.assertFalse(RevisionFicha.objects.exists())

    def test_revision_exige_autenticacion_y_convocatoria_activa_y_solo_admite_get(self):
        anonimo = Client(HTTP_HOST="127.0.0.1")
        self.assertEqual(anonimo.get(self.base + "/revision/").status_code, 401)
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.get(self.base + "/revision/").status_code, 404)
        self.client.force_login(self.usuario)
        self.convocado.activo = False
        self.convocado.save(update_fields=["activo"])
        self.assertEqual(self.client.get(self.base + "/revision/").status_code, 404)
        self.assertEqual(self.escribir("post", self.base + "/revision/", {}).status_code, 405)

    def test_revision_resume_datos_cursos_bloques_y_actividades_sin_alterar_fecha(self):
        guardado = self.guardar().json()["borrador"]
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        actividad = revision.cargas_no_lectivas.create(
            tipo="GESTION", actividad="Actividad de prueba\nSegunda linea", horas=Decimal("0.00"),
        )
        curso = revision.cursos_propuestos.get()
        opcion = curso.opciones.get()
        datos = self.client.get(self.base + "/revision/").json()
        self.assertEqual(datos["borrador"], guardado)
        self.assertEqual(datos["cursos"], [{
            "id": curso.pk, "codigo": self.asignatura.codigo,
            "denominacion_copia": self.asignatura.denominacion, "prioridad": 1,
            "turno": None, "plan_ref": "",
            "opciones": [{
                "id": opcion.pk, "numero": 1,
                "bloques": [{"dia": 1, "inicio": "08:00", "fin": "09:00"}],
            }],
        }])
        self.assertEqual(datos["actividades"], [{
            "id": actividad.pk, "tipo": "GESTION", "actividad": actividad.actividad, "horas": "0.00",
        }])
        self.assertEqual(datos["observaciones"], [])
        self.assertEqual(self.client.get(self.base + "/borrador/").json()["borrador"], guardado)

    def test_revision_conserva_alternativas_anteriores_sin_bloquear_el_envio(self):
        self.guardar()
        revision = RevisionFicha.objects.get()
        revision.nombres = ""
        revision.save(update_fields=["nombres"])
        self.agregar_opcion_valida(revision)
        curso = revision.cursos_propuestos.get()
        otra = curso.opciones.create(numero=2)
        otra.bloques.create(numero=1, dia=2, inicio=time(8), fin=time(10))
        asignatura = Asignatura.objects.create(codigo="TEST-SIN-OPCION", denominacion="Curso sin horarios")
        revision.cursos_propuestos.create(
            asignatura=asignatura, prioridad=2, denominacion_copia=asignatura.denominacion,
        )
        observaciones = self.client.get(self.base + "/revision/").json()["observaciones"]
        self.assertEqual(observaciones, [{"etapa": "datos", "mensaje": "Falta la identificación del docente."}])
        respuesta = self.escribir("post", self.base + "/envio/", {"numero": 1})
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()["error"], observaciones[0]["mensaje"])
        self.guardar()
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": 1}).status_code, 200)
        cursos = self.client.get(self.base + "/recibida/1/").json()["cursos"]
        self.assertEqual([opcion["numero"] for opcion in cursos[0]["opciones"]], [1, 2])
        self.assertEqual(cursos[1]["opciones"], [])

    def test_revision_refleja_correcciones_y_cierre_del_servidor(self):
        self.guardar()
        revision = RevisionFicha.objects.get()
        observaciones = self.client.get(self.base + "/revision/").json()["observaciones"]
        self.assertEqual(observaciones[0]["etapa"], "asignaturas")
        self.agregar_opcion_valida(revision)
        self.assertEqual(self.client.get(self.base + "/revision/").json()["observaciones"], [])
        self.recopilacion.estado = Recopilacion.Estado.CERRADA
        self.recopilacion.save(update_fields=["estado"])
        datos = self.client.get(self.base + "/revision/").json()
        self.assertEqual(datos["estado_recopilacion"], "CERRADA")
        self.assertEqual(datos["borrador"]["numero"], 1)
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": 1}).status_code, 409)

    def test_revision_consulta_solo_el_borrador_actual_y_conserva_la_revision_enviada(self):
        self.guardar()
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        respuesta = self.escribir("post", self.base + "/envio/", {"numero": 1})
        self.assertEqual(respuesta.status_code, 200)
        enviada = RevisionFicha.objects.values().get()
        self.assertIsNone(self.client.get(self.base + "/revision/").json()["borrador"])
        self.escribir("post", self.base + "/nueva-revision/", {})
        self.guardar({**self.datos, "correo": "revision2@example.invalid"})
        datos = self.client.get(self.base + "/revision/").json()
        self.assertEqual(datos["borrador"]["numero"], 2)
        self.assertEqual(datos["borrador"]["correo"], "revision2@example.invalid")
        self.assertEqual(RevisionFicha.objects.values().get(pk=revision.pk), enviada)

    def test_recibida_exige_autenticacion_y_no_publica_borradores(self):
        ruta = self.base + "/recibida/1/"
        anonimo = Client(HTTP_HOST="127.0.0.1")
        self.assertEqual(anonimo.get(ruta).status_code, 401)
        self.assertEqual(self.client.get(ruta).status_code, 404)
        self.guardar()
        self.assertEqual(self.client.get(ruta).status_code, 404)
        self.assertEqual(self.escribir("post", ruta, {}).status_code, 405)

    def test_recibida_resume_la_revision_enviada_sin_alterarla(self):
        guardado = self.guardar().json()["borrador"]
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        revision.cargas_no_lectivas.create(tipo="GESTION", actividad="Actividad enviada", horas="0.00")
        resumen = self.client.get(self.base + "/revision/").json()
        enviada = self.escribir("post", self.base + "/envio/", {"numero": 1}).json()["enviada"]
        antes = list(RevisionFicha.objects.values())
        respuesta = self.client.get(self.base + "/recibida/1/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("no-store", respuesta.headers["Cache-Control"])
        datos = respuesta.json()
        self.assertEqual(datos["recibida"], {**guardado, **enviada})
        self.assertEqual(datos["recopilacion"], {"id": self.recopilacion.pk, "periodo": "Prueba paso 1"})
        curso_enviado = datos["cursos"][0]
        self.assertNotIn("codigo", curso_enviado)
        self.assertEqual(curso_enviado, {campo: valor for campo, valor in resumen["cursos"][0].items() if campo != "codigo"})
        self.assertEqual(datos["actividades"], resumen["actividades"])
        self.assertEqual(list(RevisionFicha.objects.values()), antes)

    def test_recibida_restringe_otra_cuenta_convocatoria_inactiva_y_numero_ajeno(self):
        self.guardar()
        self.agregar_opcion_valida(RevisionFicha.objects.get())
        self.escribir("post", self.base + "/envio/", {"numero": 1})
        self.assertEqual(self.client.get(self.base + "/recibida/2/").status_code, 404)
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.get(self.base + "/recibida/1/").status_code, 404)
        self.client.force_login(self.usuario)
        self.convocado.activo = False
        self.convocado.save(update_fields=["activo"])
        self.assertEqual(self.client.get(self.base + "/recibida/1/").status_code, 404)

    def test_recibida_se_conserva_al_editar_y_enviar_otra_revision_y_cambiar_el_catalogo(self):
        self.guardar()
        self.agregar_opcion_valida(RevisionFicha.objects.get())
        self.escribir("post", self.base + "/envio/", {"numero": 1})
        recibida = self.client.get(self.base + "/recibida/1/").json()
        self.escribir("post", self.base + "/nueva-revision/", {})
        self.guardar({**self.datos, "correo": "nuevo@example.invalid", "horas_dedicacion": "0.00"})
        nueva = RevisionFicha.objects.get(numero=2)
        curso = nueva.cursos_propuestos.get()
        opcion = curso.opciones.get()
        self.escribir("put", self.base + f"/cursos/{curso.pk}/opciones/{opcion.pk}/", {
            "bloques": [{"dia": 3, "inicio": "10:00", "fin": "12:00"}],
        })
        self.escribir("post", self.base + "/carga-no-lectiva/", {
            "tipo": "EXTENSION", "actividad": "Actividad de otra revision", "horas": "3.50",
        })
        self.docente.nombres = "Nombre actual del perfil"
        self.docente.save(update_fields=["nombres"])
        self.asignatura.denominacion = "Nombre actual del catalogo"
        self.asignatura.codigo = "CODIGO-ACTUAL"
        self.asignatura.save(update_fields=["denominacion", "codigo"])
        self.assertEqual(self.client.get(self.base + "/recibida/1/").json(), recibida)
        self.assertEqual(self.escribir("post", self.base + "/envio/", {"numero": 2}).status_code, 200)
        self.assertEqual(self.client.get(self.base + "/recibida/1/").json(), recibida)
        segunda = self.client.get(self.base + "/recibida/2/").json()
        self.assertEqual(segunda["recibida"]["correo"], "nuevo@example.invalid")
        self.assertEqual(segunda["recibida"]["horas_dedicacion"], "0")
        self.assertEqual(segunda["cursos"][0]["opciones"][0]["bloques"], [{"dia": 3, "inicio": "10:00", "fin": "12:00"}])
        self.assertEqual(len(segunda["actividades"]), 1)

    def test_recibida_historica_se_consulta_cerrada_con_campos_opcionales_vacios(self):
        self.guardar({"contacto": "Contacto anterior", "categoria": "", "dedicacion": "Valor historico"})
        revision = RevisionFicha.objects.get()
        self.agregar_opcion_valida(revision)
        RevisionFicha.objects.filter(pk=revision.pk).update(actualizada_en=None)
        self.escribir("post", self.base + "/envio/", {"numero": 1})
        self.recopilacion.estado = Recopilacion.Estado.CERRADA
        self.recopilacion.save(update_fields=["estado"])
        respuesta = self.client.get(self.base + "/recibida/1/")
        self.assertEqual(respuesta.status_code, 200)
        recibida = respuesta.json()["recibida"]
        self.assertIsNone(recibida["actualizada_en"])
        self.assertIsNone(recibida["horas_dedicacion"])
        self.assertEqual(recibida["telefono"], "")
        self.assertEqual(recibida["correo"], "")
        self.assertEqual(recibida["dedicacion"], "Valor historico")
        self.assertEqual(respuesta.json()["actividades"], [])


@override_settings(ALLOWED_HOSTS=["127.0.0.1"])
class FlujoRecopilacionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario_docente = get_user_model().objects.create_user(username="docente_integracion")
        cls.usuario_responsable = get_user_model().objects.create_user(username="responsable_integracion")
        cls.usuario_responsable.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="disponibilidad",
            codename__in=["view_convocado", "change_recopilacion"],
        ))
        cls.recopilacion = Recopilacion.objects.create(
            periodo=Periodo.objects.create(codigo="TEST-INTEGRACION", denominacion="Prueba integrada"),
        )
        docente = Docente.objects.create(
            usuario=cls.usuario_docente, codigo="TEST-DOC-1", nombres="Docente de prueba",
            contacto="Contacto ficticio",
        )
        pendiente = Docente.objects.create(codigo="TEST-DOC-2", nombres="Docente pendiente", contacto="")
        Convocado.objects.create(recopilacion=cls.recopilacion, docente=docente)
        Convocado.objects.create(recopilacion=cls.recopilacion, docente=pendiente)
        cls.asignatura = Asignatura.objects.create(codigo="TEST-A", denominacion="Asignatura de prueba")
        cls.otra_asignatura = Asignatura.objects.create(codigo="TEST-B", denominacion="Otra asignatura")

    def cliente(self, usuario):
        cliente = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1")
        cliente.force_login(usuario)
        return cliente, cliente.get("/api/sesion/").json()["csrfToken"]

    def setUp(self):
        self.docente, self.token_docente = self.cliente(self.usuario_docente)
        self.responsable, self.token_responsable = self.cliente(self.usuario_responsable)
        self.base = f"/api/disponibilidad/{self.recopilacion.pk}"
        self.gestion = f"/api/gestion/recopilaciones/{self.recopilacion.pk}"
        self.datos = {"contacto": "", "categoria": "Auxiliar", "dedicacion": "TP"}

    def escribir(self, cliente, token, ruta, datos, metodo="post", estado=200):
        respuesta = getattr(cliente, metodo)(
            ruta, data=json.dumps(datos), content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(respuesta.status_code, estado, respuesta.content)
        return respuesta

    def cambiar_estado(self, accion, motivo="", estado=200):
        return self.escribir(self.responsable, self.token_responsable, self.gestion + "/estado/", {
            "accion": accion, "motivo": motivo,
        }, estado=estado)

    def fichas_guardadas(self):
        modelos = (Declaracion, RevisionFicha, CursoPropuesto, OpcionSemanal, BloqueHorario, CargaNoLectiva)
        return {modelo._meta.label: list(modelo.objects.order_by("pk").values()) for modelo in modelos}

    def test_recorrido_docente_responsable_cierre_reapertura_auditoria_y_csv(self):
        seguimiento = self.responsable.get(self.gestion + "/seguimiento/").json()
        self.assertEqual((seguimiento["total"], seguimiento["recibidas"], seguimiento["pendientes"]), (2, 0, 2))
        self.escribir(self.docente, self.token_docente, self.base + "/borrador/", self.datos, "put", 409)
        self.cambiar_estado("ABRIR")
        self.escribir(self.docente, self.token_docente, self.base + "/borrador/", self.datos, "put")
        self.assertEqual(self.responsable.get(self.gestion + "/seguimiento/").json()["recibidas"], 0)
        curso = self.escribir(self.docente, self.token_docente, self.base + "/cursos/", {
            "asignatura_id": self.asignatura.pk, "prioridad": 1,
        }, estado=201).json()["curso"]
        for dia in (1, 2):
            self.escribir(self.docente, self.token_docente, self.base + f"/cursos/{curso['id']}/opciones/", {
                "bloques": [{"dia": dia, "inicio": "08:00", "fin": "09:00"}],
            }, estado=201)
        self.escribir(self.docente, self.token_docente, self.base + "/carga-no-lectiva/", {
            "tipo": "GESTION", "actividad": "Actividad ficticia", "horas": "2.50",
        }, estado=201)
        self.escribir(self.docente, self.token_docente, self.base + "/envio/", {"numero": 1})
        enviada = self.docente.get(self.base + "/recibida/1/").json()
        seguimiento = self.responsable.get(self.gestion + "/seguimiento/").json()
        self.assertEqual((seguimiento["recibidas"], seguimiento["pendientes"]), (1, 1))
        self.assertEqual(next(item for item in seguimiento["docentes"] if item["codigo"] == "TEST-DOC-1")["revision_enviada"], 1)
        self.escribir(self.docente, self.token_docente, self.base + "/nueva-revision/", {})
        nueva = RevisionFicha.objects.get(numero=2)
        curso_nuevo = nueva.cursos_propuestos.get()
        opcion_nueva = curso_nuevo.opciones.first()
        ruta_opciones = self.base + f"/cursos/{curso_nuevo.pk}/opciones/"
        bloques = {"bloques": [{"dia": 3, "inicio": "09:00", "fin": "10:00"}]}
        self.cambiar_estado("CERRAR")
        antes = self.fichas_guardadas()
        escrituras = [
            ("put", "/borrador/", {**self.datos, "categoria": "Cambio bloqueado"}),
            ("post", "/cursos/", {"asignatura_id": self.otra_asignatura.pk, "prioridad": 2}),
            ("post", "/carga-no-lectiva/", {"tipo": "GESTION", "actividad": "Bloqueada", "horas": "1"}),
            ("post", "/envio/", {"numero": 2}),
            ("post", "/nueva-revision/", {}),
        ]
        for metodo, ruta, datos in escrituras:
            self.escribir(self.docente, self.token_docente, self.base + ruta, datos, metodo, 409)
        self.escribir(self.docente, self.token_docente, ruta_opciones, bloques, estado=409)
        self.escribir(self.docente, self.token_docente, ruta_opciones + f"{opcion_nueva.pk}/", bloques, "put", 409)
        self.assertEqual(self.fichas_guardadas(), antes)
        self.assertEqual(self.docente.get(self.base + "/recibida/1/").json(), enviada)
        self.cambiar_estado("REABRIR", "   ", estado=400)
        self.recopilacion.refresh_from_db()
        self.assertEqual(self.recopilacion.estado, "CERRADA")
        self.cambiar_estado("REABRIR", "Correccion autorizada de prueba")
        self.escribir(self.docente, self.token_docente, self.base + "/borrador/", {**self.datos, "categoria": "Actualizada"}, "put")
        self.escribir(self.docente, self.token_docente, ruta_opciones + f"{opcion_nueva.pk}/", bloques, "put")
        self.escribir(self.docente, self.token_docente, self.base + "/envio/", {"numero": 2})
        antes_reintento = Auditoria.objects.count()
        self.escribir(self.docente, self.token_docente, self.base + "/envio/", {"numero": 2})
        self.assertEqual(Auditoria.objects.count(), antes_reintento)
        self.assertEqual(self.docente.get(self.base + "/recibida/1/").json(), enviada)
        seguimiento = self.responsable.get(self.gestion + "/seguimiento/").json()
        self.assertEqual((seguimiento["recibidas"], seguimiento["pendientes"]), (1, 1))
        self.assertEqual(next(item for item in seguimiento["docentes"] if item["codigo"] == "TEST-DOC-1")["revision_enviada"], 2)
        auditoria = list(Auditoria.objects.filter(objeto_tipo="recopilacion", objeto_id=self.recopilacion.pk).order_by("pk"))
        self.assertEqual([evento.operacion for evento in auditoria], ["ABRIR_RECOPILACION", "CERRAR_RECOPILACION", "REABRIR_RECOPILACION"])
        self.assertTrue(all(evento.usuario_id == self.usuario_responsable.pk and evento.fecha and evento.periodo_id == self.recopilacion.periodo_id for evento in auditoria))
        self.assertEqual(auditoria[-1].detalle, {"estado_anterior": "CERRADA", "estado_nuevo": "ABIERTA", "motivo": "Correccion autorizada de prueba"})
        historial = self.responsable.get(self.gestion + "/historial/")
        self.assertIn("no-store", historial.headers["Cache-Control"])
        eventos = historial.json()["eventos"]
        operaciones = {evento["operacion"] for evento in eventos}
        self.assertTrue({"ABRIR_RECOPILACION", "CERRAR_RECOPILACION", "REABRIR_RECOPILACION", "GUARDAR_DATOS_DOCENTE", "AGREGAR_CURSO", "CREAR_OPCION", "ACTUALIZAR_OPCION", "AGREGAR_CARGA_NO_LECTIVA", "PREPARAR_REVISION", "ENVIAR_FICHA"} <= operaciones)
        envios = [evento for evento in eventos if evento["operacion"] == "ENVIAR_FICHA"]
        self.assertEqual(len(envios), 2)
        self.assertEqual({evento["detalle"]["revision"] for evento in envios}, {1, 2})
        self.assertTrue(all(evento["usuario"] == "docente_integracion" and evento["fecha"] and evento["detalle"]["recopilacion_id"] == self.recopilacion.pk for evento in envios))
        exportacion = self.responsable.get(self.gestion + "/disponibilidad.csv")
        self.assertEqual(exportacion.status_code, 200)
        self.assertTrue(exportacion.content.startswith(b"\xef\xbb\xbf"))
        filas = list(csv.DictReader(io.StringIO(exportacion.content.decode("utf-8-sig")), delimiter=";"))
        self.assertEqual(len(filas), 2)
        self.assertTrue(all(fila["revision"] == "2" and fila["codigo_docente"] == "TEST-DOC-1" for fila in filas))
        self.assertEqual({int(fila["bloque_id"]) for fila in filas}, set(BloqueHorario.objects.filter(opcion__curso_propuesto__revision=nueva).values_list("pk", flat=True)))
        self.assertEqual({fila["dia"] for fila in filas}, {"Martes", "Miércoles"})

    def test_gestion_y_exportacion_rechazan_rol_docente_y_cambios_sin_csrf(self):
        for ruta in ("/seguimiento/", "/disponibilidad.csv", "/historial/"):
            self.assertEqual(self.docente.get(self.gestion + ruta).status_code, 403)
            self.assertEqual(Client(HTTP_HOST="127.0.0.1").get(self.gestion + ruta).status_code, 401)
        self.escribir(self.docente, self.token_docente, self.gestion + "/estado/", {"accion": "ABRIR"}, estado=403)
        respuesta = self.responsable.post(self.gestion + "/estado/", data=json.dumps({"accion": "ABRIR"}), content_type="application/json")
        self.assertEqual(respuesta.status_code, 403)
        self.recopilacion.refresh_from_db()
        self.assertEqual(self.recopilacion.estado, "PREPARACION")
        self.assertFalse(Auditoria.objects.exists())
        self.cambiar_estado("ABRIR")
        self.cambiar_estado("ABRIR", estado=409)
        self.assertEqual(Auditoria.objects.count(), 1)

    def test_fallo_de_auditoria_revierte_el_cambio_de_estado(self):
        self.cambiar_estado("ABRIR")
        with patch("disponibilidad.views.Auditoria.objects.create", side_effect=RuntimeError("Fallo de auditoria de prueba")):
            with self.assertRaisesMessage(RuntimeError, "Fallo de auditoria de prueba"):
                self.cambiar_estado("CERRAR")
        self.recopilacion.refresh_from_db()
        self.assertEqual(self.recopilacion.estado, "ABIERTA")
        self.assertIsNone(self.recopilacion.cierre_en)
        self.assertEqual(Auditoria.objects.count(), 1)

    def test_fallo_de_auditoria_revierte_guardado_y_envio_docente(self):
        self.cambiar_estado("ABRIR")
        self.escribir(self.docente, self.token_docente, self.base + "/borrador/", self.datos, "put")
        curso = self.escribir(self.docente, self.token_docente, self.base + "/cursos/", {
            "asignatura_id": self.asignatura.pk, "prioridad": 1,
        }, estado=201).json()["curso"]
        self.escribir(self.docente, self.token_docente, self.base + f"/cursos/{curso['id']}/opciones/", {
            "bloques": [{"dia": 1, "inicio": "08:00", "fin": "09:00"}],
        }, estado=201)
        antes = self.fichas_guardadas()
        cantidad_auditoria = Auditoria.objects.count()
        with patch("disponibilidad.views.Auditoria.objects.create", side_effect=RuntimeError("Fallo de auditoria")):
            with self.assertRaisesMessage(RuntimeError, "Fallo de auditoria"):
                self.escribir(self.docente, self.token_docente, self.base + "/borrador/", {**self.datos, "categoria": "Cambio fallido"}, "put")
            with self.assertRaisesMessage(RuntimeError, "Fallo de auditoria"):
                self.escribir(self.docente, self.token_docente, self.base + "/envio/", {"numero": 1})
        self.assertEqual(self.fichas_guardadas(), antes)
        self.assertEqual(Auditoria.objects.count(), cantidad_auditoria)
        self.assertIsNone(self.docente.get(self.base + "/envio/").json()["enviada"])

    def test_historial_separa_periodos_y_las_consultas_no_crean_eventos(self):
        self.cambiar_estado("ABRIR")
        otro_periodo = Periodo.objects.create(codigo="OTRO-PERIODO", denominacion="Otro periodo")
        otra_recopilacion = Recopilacion.objects.create(periodo=otro_periodo)
        Auditoria.objects.create(
            usuario=self.usuario_responsable, operacion="ABRIR_RECOPILACION",
            periodo=otro_periodo, objeto_tipo="recopilacion", objeto_id=otra_recopilacion.pk,
        )
        cantidad = Auditoria.objects.count()
        datos = self.responsable.get(self.gestion + "/historial/").json()
        self.assertEqual(len(datos["eventos"]), 1)
        self.assertEqual(datos["eventos"][0]["objeto_id"], self.recopilacion.pk)
        self.assertEqual(Auditoria.objects.count(), cantidad)
        self.assertEqual(self.responsable.get("/api/gestion/recopilaciones/999999/historial/").status_code, 404)


@override_settings(ALLOWED_HOSTS=["127.0.0.1"])
class ConsultaGestionTests(TestCase):
    @classmethod
    def crear_revision(cls, convocado, numero=1, estado=RevisionFicha.Estado.ENVIADA):
        declaracion, _ = Declaracion.objects.get_or_create(convocado=convocado)
        revision = RevisionFicha.objects.create(
            declaracion=declaracion, numero=numero, estado=estado,
            enviada_en=datetime(2026, 11, 16, 17, numero, tzinfo=dt_timezone.utc) if estado == RevisionFicha.Estado.ENVIADA else None,
            codigo_docente=convocado.docente.codigo, nombres=convocado.docente.nombres,
            categoria=f"Categoria enviada {numero}", dedicacion="TP", correo="ficticio@example.invalid",
            telefono="900000000", horas_dedicacion=Decimal("12.50"),
        )
        curso = CursoPropuesto.objects.create(
            revision=revision, asignatura=cls.asignatura, prioridad=1, denominacion_copia="Nombre conservado del curso",
        )
        opcion = OpcionSemanal.objects.create(curso_propuesto=curso, numero=1)
        BloqueHorario.objects.create(opcion=opcion, numero=1, dia=numero, inicio=time(8), fin=time(9))
        CargaNoLectiva.objects.create(revision=revision, tipo="GESTION", actividad="Actividad ficticia conservada", horas=Decimal("0.00"))
        return revision

    @classmethod
    def setUpTestData(cls):
        cls.responsable = get_user_model().objects.create_user(username="consulta_responsable")
        cls.responsable.user_permissions.add(Permission.objects.get(content_type__app_label="disponibilidad", codename="view_convocado"))
        cls.usuario_docente = get_user_model().objects.create_user(username="consulta_docente")
        cls.recopilacion = Recopilacion.objects.create(
            periodo=Periodo.objects.create(codigo="TEST-CONSULTA", denominacion="Prueba consulta"), estado="CERRADA",
        )
        cls.asignatura = Asignatura.objects.create(codigo="CONSULTA-A", denominacion="Nombre actual del curso")
        cls.ana = Convocado.objects.create(recopilacion=cls.recopilacion, docente=Docente.objects.create(
            codigo="DOC-01", nombres="Ana María Núñez", contacto="", usuario=cls.usuario_docente,
        ))
        cls.jose = Convocado.objects.create(recopilacion=cls.recopilacion, docente=Docente.objects.create(codigo="DOC-02", nombres="José Pérez", contacto=""))
        cls.pendiente = Convocado.objects.create(recopilacion=cls.recopilacion, docente=Docente.objects.create(codigo="DOC-03", nombres="Nuria Pendiente", contacto=""))
        cls.inactivo = Convocado.objects.create(recopilacion=cls.recopilacion, activo=False, docente=Docente.objects.create(codigo="DOC-04", nombres="Docente inactivo", contacto=""))
        cls.enviada_1 = cls.crear_revision(cls.ana)
        cls.enviada_2 = cls.crear_revision(cls.ana, numero=2)
        cls.crear_revision(cls.ana, numero=3, estado="BORRADOR")
        cls.crear_revision(cls.jose)
        cls.crear_revision(cls.pendiente, estado="BORRADOR")
        cls.crear_revision(cls.inactivo)
        cls.otro_periodo = Recopilacion.objects.create(periodo=Periodo.objects.create(codigo="TEST-AJENO", denominacion="Otro periodo"))
        cls.ajeno = Convocado.objects.create(recopilacion=cls.otro_periodo, docente=cls.ana.docente)
        cls.crear_revision(cls.ajeno)

    def setUp(self):
        self.client = Client(HTTP_HOST="127.0.0.1")
        self.client.force_login(self.responsable)
        self.base = f"/api/gestion/recopilaciones/{self.recopilacion.pk}"

    def ruta_detalle(self, convocado=None, numero=2):
        return f"{self.base}/convocados/{(convocado or self.ana).pk}/recibida/{numero}/"

    def test_busqueda_por_codigo_nombre_tildes_y_estado_conserva_totales(self):
        casos = [
            ({}, [self.ana.pk, self.jose.pk, self.pendiente.pk]),
            ({"buscar": " DOC-01  NUNEZ "}, [self.ana.pk]),
            ({"buscar": "JOSE perez", "estado": "RECIBIDA"}, [self.jose.pk]),
            ({"estado": "PENDIENTE"}, [self.pendiente.pk]),
            ({"buscar": "Ana", "estado": "PENDIENTE"}, []),
            ({"buscar": "Sin coincidencia"}, []),
        ]
        for filtros, esperados in casos:
            with self.subTest(filtros=filtros):
                respuesta = self.client.get(self.base + "/seguimiento/", filtros)
                self.assertEqual(respuesta.status_code, 200)
                datos = respuesta.json()
                self.assertEqual([docente["id"] for docente in datos["docentes"]], esperados)
                self.assertEqual(datos["coincidencias"], len(esperados))
                self.assertEqual((datos["total"], datos["recibidas"], datos["pendientes"]), (3, 2, 1))
                self.assertIn("no-store", respuesta.headers["Cache-Control"])
        ana = self.client.get(self.base + "/seguimiento/", {"buscar": "DOC-01"}).json()["docentes"][0]
        self.assertEqual(ana["revision_enviada"], 2)

    def test_csv_aplica_los_mismos_filtros_y_excluye_borradores(self):
        for filtros in ({}, {"buscar": "NUNEZ"}, {"estado": "RECIBIDA"}, {"estado": "PENDIENTE"}, {"buscar": "Sin coincidencia"}, {"buscar": "Jose", "estado": "PENDIENTE"}):
            with self.subTest(filtros=filtros):
                listado = self.client.get(self.base + "/seguimiento/", filtros).json()["docentes"]
                respuesta = self.client.get(self.base + "/disponibilidad.csv", filtros)
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.content.startswith(b"\xef\xbb\xbf"))
                self.assertIn("no-store", respuesta.headers["Cache-Control"])
                lector = csv.DictReader(io.StringIO(respuesta.content.decode("utf-8-sig")), delimiter=";")
                filas = list(lector)
                self.assertEqual(len(lector.fieldnames), 14)
                self.assertEqual({fila["codigo_docente"] for fila in filas}, {docente["codigo"] for docente in listado if docente["estado"] == "RECIBIDA"})
                self.assertTrue(all(fila["periodo"] == "TEST-CONSULTA" for fila in filas))
                self.assertTrue(all(fila["revision"] == "2" for fila in filas if fila["codigo_docente"] == "DOC-01"))

    def test_detalle_es_la_revision_enviada_completa_y_conservada(self):
        cantidad = Auditoria.objects.count()
        respuesta = self.client.get(self.ruta_detalle())
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("no-store", respuesta.headers["Cache-Control"])
        datos = respuesta.json()
        self.assertEqual(datos["recibida"]["numero"], 2)
        self.assertEqual(datos["recibida"]["horas_dedicacion"], "12.50")
        self.assertEqual(datos["actividades"][0]["horas"], "0.00")
        self.assertEqual(datos["cursos"][0]["opciones"][0]["bloques"][0]["dia"], 2)
        self.assertNotIn("codigo", datos["cursos"][0])
        self.ana.docente.nombres = "Perfil cambiado"
        self.ana.docente.save(update_fields=["nombres"])
        self.asignatura.denominacion = "Catalogo cambiado"
        self.asignatura.save(update_fields=["denominacion"])
        self.assertEqual(self.client.get(self.ruta_detalle()).json(), datos)
        self.assertEqual(self.client.get(self.ruta_detalle(numero=1)).json()["recibida"]["categoria"], "Categoria enviada 1")
        self.client.force_login(self.usuario_docente)
        self.assertEqual(self.client.get(f"/api/disponibilidad/{self.recopilacion.pk}/recibida/2/").json(), datos)
        self.assertEqual(Auditoria.objects.count(), cantidad)

    def test_detalle_restringe_roles_periodo_borradores_y_convocados(self):
        self.assertEqual(Client(HTTP_HOST="127.0.0.1").get(self.ruta_detalle()).status_code, 401)
        for ruta in (self.ruta_detalle(numero=3), self.ruta_detalle(self.ajeno, 1), self.ruta_detalle(self.inactivo, 1), self.ruta_detalle(self.pendiente, 1), self.ruta_detalle(numero=99)):
            self.assertEqual(self.client.get(ruta).status_code, 404)
        self.assertEqual(self.client.post(self.ruta_detalle()).status_code, 405)
        self.client.force_login(self.usuario_docente)
        for ruta in (self.ruta_detalle(), self.base + "/seguimiento/?buscar=DOC-01", self.base + "/disponibilidad.csv?estado=RECIBIDA"):
            self.assertEqual(self.client.get(ruta).status_code, 403)

    def test_filtros_invalidos_se_rechazan_en_consulta_y_csv(self):
        for ruta in ("/seguimiento/", "/disponibilidad.csv"):
            self.assertEqual(self.client.get(self.base + ruta, {"estado": "BORRADOR"}).status_code, 400)
            self.assertEqual(self.client.get(self.base.replace(str(self.recopilacion.pk), "999999") + ruta).status_code, 404)


@override_settings(ALLOWED_HOSTS=["127.0.0.1"])
class PreparacionGestionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.responsable = get_user_model().objects.create_user(username="preparacion_responsable")
        cls.consulta = get_user_model().objects.create_user(username="preparacion_consulta")
        cls.docente_usuario = get_user_model().objects.create_user(username="preparacion_docente")
        cls.responsable.user_permissions.add(*Permission.objects.filter(content_type__app_label="disponibilidad", codename__in=["view_convocado", "change_recopilacion"]))
        cls.consulta.user_permissions.add(Permission.objects.get(content_type__app_label="disponibilidad", codename="view_convocado"))
        cls.periodo = Periodo.objects.create(codigo="PREP-BASE", denominacion="Preparacion base")
        cls.recopilacion = Recopilacion.objects.create(periodo=cls.periodo, estado="ABIERTA")
        cls.docente = Docente.objects.create(codigo="PREP-D1", nombres="Docente de preparacion", contacto="", usuario=cls.docente_usuario)
        cls.asignatura = Asignatura.objects.create(codigo="PREP-A1", denominacion="Asignatura de preparacion")

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1")
        self.client.force_login(self.responsable)
        self.token = self.client.get("/api/sesion/").json()["csrfToken"]
        self.base = f"/api/gestion/recopilaciones/{self.recopilacion.pk}"

    def escribir(self, ruta, datos, metodo="post", estado=201):
        respuesta = getattr(self.client, metodo)(ruta, data=json.dumps(datos), content_type="application/json", HTTP_X_CSRFTOKEN=self.token)
        self.assertEqual(respuesta.status_code, estado, respuesta.content)
        return respuesta

    def test_crea_nuevo_periodo_y_recopilacion_o_usa_un_periodo_registrado(self):
        nueva = self.escribir("/api/gestion/recopilaciones/", {"codigo": "PREP-NUEVO", "denominacion": "Periodo nuevo"}).json()["recopilacion"]
        self.assertEqual(nueva["estado"], "PREPARACION")
        self.assertTrue(any(item["id"] == nueva["id"] for item in self.client.get("/api/sesion/").json()["recopilaciones_gestion"]))
        periodo = Periodo.objects.create(codigo="PREP-EXISTE", denominacion="Periodo ya registrado")
        respuesta = self.escribir("/api/gestion/recopilaciones/", {"periodo_id": periodo.pk}).json()["recopilacion"]
        self.assertEqual(Recopilacion.objects.get(pk=respuesta["id"]).periodo_id, periodo.pk)
        cantidad = Recopilacion.objects.count()
        eventos = Auditoria.objects.count()
        self.escribir("/api/gestion/recopilaciones/", {"periodo_id": periodo.pk}, estado=409)
        self.escribir("/api/gestion/recopilaciones/", {"codigo": "PREP-NUEVO", "denominacion": "Duplicado"}, estado=400)
        self.assertEqual(Recopilacion.objects.count(), cantidad)
        self.assertEqual(Auditoria.objects.count(), eventos)
        self.assertEqual(list(Auditoria.objects.values_list("operacion", flat=True)), ["CREAR_RECOPILACION", "CREAR_RECOPILACION"])

    def test_convoca_existente_y_registra_nuevo_sin_duplicar_ni_crear_cuentas(self):
        self.escribir(self.base + "/convocados/", {"docente_id": self.docente.pk})
        self.escribir(self.base + "/convocados/", {"docente_id": self.docente.pk}, estado=409)
        usuarios = get_user_model().objects.count()
        nuevo = self.escribir(self.base + "/convocados/", {"codigo": "PREP-D2", "nombres": "Docente ficticio", "contacto": "Contacto"}).json()["convocado"]
        self.assertFalse(nuevo["tiene_cuenta"])
        self.assertEqual(get_user_model().objects.count(), usuarios)
        self.assertEqual(self.client.get(self.base + "/seguimiento/").json()["pendientes"], 2)
        duplicado = self.escribir(self.base + "/convocados/", {"codigo": "PREP-D2", "nombres": "Duplicado"}, estado=400)
        self.assertEqual(duplicado.json()["campos"]["codigo"][0]["message"], "Este código docente ya está registrado.")
        self.assertEqual(Convocado.objects.count(), 2)
        operaciones = list(Auditoria.objects.values_list("operacion", flat=True))
        self.assertEqual(operaciones, ["CONVOCAR_DOCENTE", "REGISTRAR_DOCENTE", "CONVOCAR_DOCENTE"])

    def test_desactiva_y_reactiva_conservando_fichas_y_sin_duplicar_auditoria(self):
        convocado = Convocado.objects.create(recopilacion=self.recopilacion, docente=self.docente)
        declaracion = Declaracion.objects.create(convocado=convocado)
        revision = RevisionFicha.objects.create(declaracion=declaracion, numero=1, estado="ENVIADA", enviada_en=datetime(2026, 11, 16, 17, tzinfo=dt_timezone.utc))
        antes = list(RevisionFicha.objects.values())
        ruta = self.base + f"/convocados/{convocado.pk}/"
        self.escribir(ruta, {"activo": False}, "put", 200)
        self.escribir(ruta, {"activo": False}, "put", 200)
        self.assertEqual(self.client.get(self.base + "/seguimiento/").json()["total"], 0)
        self.assertFalse(self.client.get(self.base + "/convocados/").json()["convocados"][0]["activo"])
        self.escribir(ruta, {"activo": True}, "put", 200)
        self.assertEqual(list(RevisionFicha.objects.values()), antes)
        self.assertEqual(self.client.get(self.base + "/seguimiento/").json()["recibidas"], 1)
        self.assertEqual(self.client.get(self.base + f"/convocados/{convocado.pk}/recibida/{revision.numero}/").status_code, 200)
        self.assertEqual(Auditoria.objects.count(), 2)
        otro = Recopilacion.objects.create(periodo=Periodo.objects.create(codigo="PREP-OTRO", denominacion="Otro periodo"))
        self.escribir(f"/api/gestion/recopilaciones/{otro.pk}/convocados/{convocado.pk}/", {"activo": False}, "put", 404)
        eventos = self.client.get(self.base + "/historial/").json()["eventos"]
        self.assertEqual([e["detalle"]["activo"] for e in eventos], [True, False])

    def test_asignatura_nueva_es_del_catalogo_compartido_y_se_audita(self):
        datos = {"codigo": "PREP-A2", "denominacion": "Nueva asignatura"}
        nueva = self.escribir(self.base + "/asignaturas/", datos).json()["asignatura"]
        self.assertTrue(nueva["activo"])
        self.escribir(self.base + "/asignaturas/", datos, estado=400)
        referencias = self.client.get("/api/gestion/preparacion/")
        self.assertIn("no-store", referencias.headers["Cache-Control"])
        self.assertIn(nueva, referencias.json()["asignaturas"])
        convocado = Convocado.objects.create(recopilacion=self.recopilacion, docente=self.docente)
        self.client.force_login(self.docente_usuario)
        self.assertTrue(any(a["id"] == nueva["id"] for a in self.client.get(f"/api/disponibilidad/{convocado.recopilacion_id}/asignaturas/").json()["asignaturas"]))
        evento = Auditoria.objects.get(operacion="REGISTRAR_ASIGNATURA")
        self.assertEqual((evento.usuario_id, evento.periodo_id, evento.objeto_id), (self.responsable.pk, self.periodo.pk, nueva["id"]))

    def test_permisos_csrf_validacion_y_metodos_de_preparacion(self):
        rutas_datos = [
            ("/api/gestion/recopilaciones/", {"codigo": "PREP-X", "denominacion": "X"}),
            (self.base + "/convocados/", {"docente_id": self.docente.pk}),
            (self.base + "/asignaturas/", {"codigo": "PREP-X", "denominacion": "X"}),
        ]
        for ruta, datos in rutas_datos:
            self.assertEqual(self.client.post(ruta, data=json.dumps(datos), content_type="application/json").status_code, 403)
            anonimo = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1")
            token = anonimo.get("/api/sesion/").json()["csrfToken"]
            self.assertEqual(anonimo.post(ruta, data=json.dumps(datos), content_type="application/json", HTTP_X_CSRFTOKEN=token).status_code, 401)
        self.client.force_login(self.consulta)
        self.token = self.client.get("/api/sesion/").json()["csrfToken"]
        self.assertEqual(self.client.get("/api/gestion/preparacion/").status_code, 200)
        for ruta, datos in rutas_datos:
            self.escribir(ruta, datos, estado=403)
        self.client.force_login(self.responsable)
        self.token = self.client.get("/api/sesion/").json()["csrfToken"]
        for ruta, datos in [
            ("/api/gestion/recopilaciones/", {"periodo_id": True}),
            ("/api/gestion/recopilaciones/", {"codigo": " ", "denominacion": ""}),
            (self.base + "/convocados/", {"docente_id": 10**30}),
            (self.base + "/asignaturas/", {"codigo": 3, "denominacion": "X"}),
        ]:
            self.escribir(ruta, datos, estado=400)
        self.escribir("/api/gestion/recopilaciones/", {"periodo_id": 999999}, estado=404)
        self.assertEqual(self.client.get("/api/gestion/recopilaciones/").status_code, 405)
        self.assertFalse(Auditoria.objects.exists())

    def test_fallo_de_auditoria_revierte_la_preparacion(self):
        for ruta, datos in [
            ("/api/gestion/recopilaciones/", {"codigo": "PREP-ERROR", "denominacion": "Error"}),
            (self.base + "/convocados/", {"codigo": "PREP-ERROR", "nombres": "Error"}),
            (self.base + "/asignaturas/", {"codigo": "PREP-ERROR", "denominacion": "Error"}),
        ]:
            with patch("disponibilidad.gestion_preparacion.Auditoria.objects.create", side_effect=RuntimeError("Auditoria fallida")):
                with self.assertRaisesMessage(RuntimeError, "Auditoria fallida"):
                    self.escribir(ruta, datos)
        self.assertFalse(Periodo.objects.filter(codigo="PREP-ERROR").exists())
        self.assertFalse(Docente.objects.filter(codigo="PREP-ERROR").exists())
        self.assertFalse(Asignatura.objects.filter(codigo="PREP-ERROR").exists())
        self.assertFalse(Convocado.objects.exists())

    def test_escrituras_docentes_revalidan_convocatoria_despues_del_bloqueo(self):
        convocado = Convocado.objects.create(recopilacion=self.recopilacion, docente=self.docente)
        revision = RevisionFicha.objects.create(declaracion=Declaracion.objects.create(convocado=convocado), numero=1)
        curso = CursoPropuesto.objects.create(revision=revision, asignatura=self.asignatura, prioridad=1, denominacion_copia="Curso")
        opcion = OpcionSemanal.objects.create(curso_propuesto=curso, numero=1)
        BloqueHorario.objects.create(opcion=opcion, numero=1, dia=1, inicio=time(8), fin=time(9))
        self.client.force_login(self.docente_usuario)
        self.token = self.client.get("/api/sesion/").json()["csrfToken"]
        base = f"/api/disponibilidad/{self.recopilacion.pk}"
        bloques = {"bloques": [{"dia": 2, "inicio": "08:00", "fin": "09:00"}]}
        def desactivar_antes_del_bloqueo(*args, **kwargs):
            Convocado.objects.filter(pk=convocado.pk).update(activo=False)
            return self.recopilacion
        for metodo, ruta, datos in [
            ("put", "/borrador/", {"contacto": "", "categoria": "Auxiliar", "dedicacion": "TP"}),
            ("post", "/cursos/", {"asignatura_id": self.asignatura.pk, "prioridad": 2}),
            ("post", f"/cursos/{curso.pk}/opciones/", bloques),
            ("put", f"/cursos/{curso.pk}/opciones/{opcion.pk}/", bloques),
            ("post", "/carga-no-lectiva/", {"tipo": "GESTION", "actividad": "Actividad", "horas": "1.00"}),
            ("post", "/envio/", {"numero": 1}),
            ("post", "/nueva-revision/", {}),
        ]:
            Convocado.objects.filter(pk=convocado.pk).update(activo=True)
            with patch("disponibilidad.views.Recopilacion.objects.select_for_update") as bloqueo:
                bloqueo.return_value.get.side_effect = desactivar_antes_del_bloqueo
                self.escribir(base + ruta, datos, metodo, 404)
        self.assertFalse(Auditoria.objects.exists())
        self.assertEqual(RevisionFicha.objects.get(pk=revision.pk).estado, "BORRADOR")
