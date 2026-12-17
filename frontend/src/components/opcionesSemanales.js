export const diasSemana = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']

export function nuevoBloque() {
  return { clave: crypto.randomUUID(), dia: '', inicio: '', fin: '' }
}

function minutos(hora) {
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(hora)) return null
  const [horas, minutos] = hora.split(':').map(Number)
  return horas * 60 + minutos
}

export function validarBloques(bloques) {
  if (bloques.length === 0) return { opcion: 'Agrega al menos un bloque a la opción.' }
  const errores = {}
  const validos = []
  for (const bloque of bloques) {
    const campos = {}
    const dia = Number(bloque.dia)
    const inicio = minutos(bloque.inicio)
    const fin = minutos(bloque.fin)
    if (!Number.isInteger(dia) || dia < 1 || dia > 6) campos.dia = 'Selecciona un día de lunes a sábado.'
    if (inicio === null) campos.inicio = 'Indica una hora de inicio válida.'
    if (fin === null) campos.fin = 'Indica una hora de fin válida.'
    if (inicio !== null && fin !== null && inicio >= fin) campos.fin = 'La hora de fin debe ser posterior a la de inicio.'
    if (Object.keys(campos).length) errores[bloque.clave] = campos
    else validos.push({ clave: bloque.clave, dia, inicio, fin })
  }

  validos.sort((a, b) => a.dia - b.dia || a.inicio - b.inicio)
  for (let i = 0; i < validos.length; i += 1) {
    for (let j = i + 1; j < validos.length; j += 1) {
      const anterior = validos[i]
      const actual = validos[j]
      if (anterior.dia !== actual.dia || actual.inicio >= anterior.fin) break
      const mensaje = 'Este horario se superpone con otro bloque de la misma opción.'
      errores[anterior.clave] = { ...errores[anterior.clave], cruce: mensaje }
      errores[actual.clave] = { ...errores[actual.clave], cruce: mensaje }
    }
  }
  return errores
}

export function opcionesCoherentes(opciones) {
  const firmas = opciones.map(({ bloques }) => bloques.map(({ inicio, fin }) => minutos(fin) - minutos(inicio)).sort((a, b) => a - b).join(','))
  return firmas.every((firma) => firma === firmas[0])
}
