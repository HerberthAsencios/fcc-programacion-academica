DIAS_F03 = [
    {"id": numero, "nombre": nombre}
    for numero, nombre in enumerate(("Lunes", "Martes", "Miércoles", "Jueves", "Viernes"), start=1)
]

TURNOS_F03 = [
    {
        "id": codigo,
        "nombre": nombre,
        "franjas": [
            {"id": f"{codigo}{numero}", "inicio": inicio, "fin": fin}
            for numero, (inicio, fin) in enumerate(franjas, start=1)
        ],
    }
    for codigo, nombre, franjas in (
        ("M", "Mañana", (("08:00", "09:30"), ("09:40", "11:10"), ("11:20", "12:50"))),
        ("T", "Tarde", (("13:00", "14:30"), ("14:30", "16:00"), ("16:00", "17:30"))),
        ("N", "Noche", (("18:00", "19:30"), ("19:30", "21:00"), ("21:00", "22:30"))),
    )
]

FRANJAS_F03 = {
    franja["id"]: {"turno": turno["nombre"], "inicio": franja["inicio"], "fin": franja["fin"]}
    for turno in TURNOS_F03 for franja in turno["franjas"]
}

TURNO_POR_FRANJA = {
    franja["id"]: turno["id"] for turno in TURNOS_F03 for franja in turno["franjas"]
}


def hay_franjas_fuera_del_turno(franjas, turnos):
    return any(TURNO_POR_FRANJA.get(casilla["franja"]) not in turnos for casilla in franjas)


def validar_franjas_tentativas(franjas):
    if not isinstance(franjas, list) or len(franjas) > len(DIAS_F03) * len(FRANJAS_F03):
        raise ValueError("Envía las casillas marcadas en el horario tentativo.")

    seleccion = set()
    for casilla in franjas:
        if not isinstance(casilla, dict) or set(casilla) != {"dia", "franja"}:
            raise ValueError("Cada casilla debe indicar su día y franja.")
        dia, franja = casilla["dia"], casilla["franja"]
        if type(dia) is not int or not 1 <= dia <= len(DIAS_F03):
            raise ValueError("El horario tentativo admite días de lunes a viernes.")
        if not isinstance(franja, str) or franja not in FRANJAS_F03:
            raise ValueError("Selecciona una de las franjas del horario tentativo del F-03.")
        if (dia, franja) in seleccion:
            raise ValueError("La misma casilla aparece más de una vez en el horario tentativo.")
        seleccion.add((dia, franja))

    return [
        {"dia": dia, "franja": franja, **FRANJAS_F03[franja]}
        for dia, franja in sorted(seleccion, key=lambda casilla: (casilla[0], FRANJAS_F03[casilla[1]]["inicio"]))
    ]
