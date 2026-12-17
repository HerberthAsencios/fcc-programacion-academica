import { useEffect, useState } from 'react'
import { planesAsignatura, turnosAsignatura } from './asignaturas.js'
import './AsignaturasPropuestas.css'

const filaVacia = { asignatura_id: '', turno: '', plan_ref: '' }

function valoresFila(curso) {
  return curso ? {
    asignatura_id: String(curso.asignatura_id),
    turno: curso.turno ?? '',
    plan_ref: curso.plan_ref ?? '',
  } : filaVacia
}

export default function AsignaturasPropuestas({ asignaturas, cursos, dedicacion, abierta, onGuardar, onCambios }) {
  const [ediciones, setEdiciones] = useState({})
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const limite = dedicacion === 'TP' ? 4 : 5
  const guardadas = new Map(cursos.map((curso) => [curso.prioridad, curso]))
  const prioridades = [...new Set([
    ...Array.from({ length: limite }, (_, i) => i + 1), ...guardadas.keys(), ...Object.keys(ediciones).map(Number),
  ])].sort((a, b) => a - b)
  const filas = prioridades.map((prioridad) => {
    const original = valoresFila(guardadas.get(prioridad))
    const valores = ediciones[prioridad] ?? original
    const cambio = Object.keys(original).some((campo) => valores[campo] !== original[campo])
    return { prioridad, ...valores, cambio }
  }).filter(({ prioridad, asignatura_id, turno, plan_ref }) => (
    prioridad <= limite || guardadas.has(prioridad) || asignatura_id || turno || plan_ref
  ))
  const hayCambios = filas.some(({ cambio }) => cambio)

  useEffect(() => {
    onCambios(hayCambios)
  }, [hayCambios, onCambios])

  function cambiar(fila, campo, valor) {
    const { prioridad, asignatura_id, turno, plan_ref } = fila
    let valores = { asignatura_id, turno, plan_ref, [campo]: valor }
    if (campo === 'asignatura_id') {
      const anterior = valoresFila(cursos.find((curso) => String(curso.asignatura_id) === valor))
      valores = valor ? {
        asignatura_id: valor,
        turno: (!asignatura_id && turno) || anterior.turno,
        plan_ref: (!asignatura_id && plan_ref) || anterior.plan_ref,
      } : filaVacia
    }
    setEdiciones((actuales) => ({ ...actuales, [prioridad]: valores }))
    setError('')
    setConfirmacion('')
  }

  async function guardar(evento) {
    evento.preventDefault()
    const incompleta = filas.find(({ asignatura_id, turno, plan_ref }) => !asignatura_id && (turno || plan_ref))
    if (incompleta) {
      setError(`Selecciona la asignatura de la fila ${incompleta.prioridad} para guardar su turno o plan.`)
      evento.currentTarget.elements.namedItem(`asignatura-${incompleta.prioridad}`)?.focus()
      return
    }
    const propuestas = filas.filter(({ asignatura_id }) => asignatura_id).map(({ prioridad, asignatura_id, turno, plan_ref }) => ({
      prioridad, asignatura_id: Number(asignatura_id), turno, plan_ref,
    }))
    setGuardando(true)
    setError('')
    setConfirmacion('')
    try {
      try {
        await onGuardar(propuestas)
      } catch (fallo) {
        const conHorarios = fallo.cursosConHorario
        if (!conHorarios?.length) throw fallo
        const nombres = conHorarios.map(({ nombre }) => nombre).join(', ')
        if (!window.confirm(`Se retirarán las alternativas semanales del borrador de: ${nombres}. ¿Confirmas el cambio?`)) return
        await onGuardar(propuestas, conHorarios.map(({ id }) => id))
      }
      setEdiciones({})
      setConfirmacion('Asignaturas guardadas en el borrador.')
    } catch (fallo) {
      setError(fallo.message)
    } finally {
      setGuardando(false)
    }
  }

  return (
    <div className="docente-card asignaturas-panel">
      <p className="asignaturas-descripcion">Elige tus asignaturas en orden de prioridad. Puedes guardar con filas vacías.</p>
      {filas.some(({ prioridad }) => prioridad > limite) && (
        <p className="docente-notice">Tu dedicación tiene {limite} filas para propuestas nuevas. Puedes corregir los datos de las filas adicionales o retirarlas.</p>
      )}
      <form onSubmit={guardar} aria-busy={guardando}>
        <fieldset disabled={!abierta || guardando}>
          <legend className="login-sr-only">Asignaturas de especialidad propuestas por prioridad</legend>
          <table className="asignaturas-tabla" aria-label="Asignaturas propuestas por prioridad" role="table">
            <thead role="rowgroup">
              <tr role="row"><th scope="col" role="columnheader">N.°</th><th scope="col" role="columnheader">Asignatura</th><th scope="col" role="columnheader">Turno</th><th scope="col" role="columnheader">Plan de estudios</th></tr>
            </thead>
            <tbody role="rowgroup">
              {filas.map((fila) => {
                const { prioridad, asignatura_id, turno, plan_ref } = fila
                const anterior = cursos.find((curso) => String(curso.asignatura_id) === asignatura_id)
                const fueraDelCatalogo = anterior && !asignaturas.some(({ id }) => id === anterior.asignatura_id)
                return (
                  <tr key={prioridad} role="row">
                    <th scope="row" role="rowheader" className="asignaturas-prioridad"><span className="asignaturas-etiqueta" aria-hidden="true">Prioridad </span>{prioridad}</th>
                    <td role="cell" className="asignaturas-curso">
                      <label><span className="asignaturas-etiqueta" aria-hidden="true">Asignatura</span>
                        <select name={`asignatura-${prioridad}`} aria-label={`Asignatura, prioridad ${prioridad}`} value={asignatura_id} onChange={(e) => cambiar(fila, 'asignatura_id', e.target.value)}>
                          <option value="">Selecciona una asignatura</option>
                          {fueraDelCatalogo && <option value={asignatura_id}>{anterior.denominacion_copia} (registrada)</option>}
                          {asignaturas.filter(({ id }) => prioridad <= limite || String(id) === asignatura_id).map(({ id, codigo, denominacion }) => (
                            <option key={id} value={id}>{codigo} · {denominacion}</option>
                          ))}
                        </select>
                      </label>
                    </td>
                    <td role="cell">
                      <label><span className="asignaturas-etiqueta" aria-hidden="true">Turno</span>
                        <select aria-label={`Turno, prioridad ${prioridad}`} value={turno} onChange={(e) => cambiar(fila, 'turno', e.target.value)}>
                          <option value="">Selecciona</option>
                          {Object.entries(turnosAsignatura).map(([codigo, nombre]) => <option key={codigo} value={codigo}>{nombre}</option>)}
                        </select>
                      </label>
                    </td>
                    <td role="cell">
                      <label><span className="asignaturas-etiqueta" aria-hidden="true">Plan de estudios</span>
                        <select aria-label={`Plan de estudios, prioridad ${prioridad}`} value={plan_ref} onChange={(e) => cambiar(fila, 'plan_ref', e.target.value)}>
                          <option value="">Selecciona</option>
                          {plan_ref && !planesAsignatura.includes(plan_ref) && <option value={plan_ref}>{plan_ref} (registrado)</option>}
                          {planesAsignatura.map((plan) => <option key={plan}>{plan}</option>)}
                        </select>
                      </label>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          {abierta && <div className="asignaturas-acciones">
            <button className="docente-primary" type="submit" disabled={!hayCambios}>{guardando ? 'Guardando…' : 'Guardar asignaturas'}</button>
            <p role="status">{confirmacion}</p>
          </div>}
        </fieldset>
        {error && <p className="asignaturas-error" role="alert">{error}</p>}
      </form>
    </div>
  )
}
