import { useEffect, useState } from 'react'
import './HorarioTentativo.css'

function idCasilla(dia, franja) {
  return `${dia}:${franja}`
}

function casillasMarcadas(franjas) {
  return new Set(franjas.map(({ dia, franja }) => idCasilla(dia, franja)))
}

export default function HorarioTentativo({ convocatoria, dedicacion, turnosPropuestos, onConsultar, onGuardar, onCambios }) {
  const [datos, setDatos] = useState(null)
  const [marcadas, setMarcadas] = useState(() => new Set())
  const [intentoCarga, setIntentoCarga] = useState(0)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const ruta = `/api/disponibilidad/${convocatoria.id}/horario-tentativo/`
  const abierta = convocatoria.estado === 'ABIERTA'
  const originales = casillasMarcadas(datos?.franjas ?? [])
  const hayCambios = marcadas.size !== originales.size || [...marcadas].some((id) => !originales.has(id))
  const diasMarcados = new Set([...marcadas].map((id) => id.split(':')[0])).size
  const referencia = dedicacion === 'TP' ? 4 : ['DE', 'TC'].includes(dedicacion) ? 5 : null
  const habilitados = new Set(turnosPropuestos ?? datos?.turnos_habilitados ?? [])
  const franjasFuera = new Set((datos?.turnos ?? [])
    .filter(({ id }) => !habilitados.has(id)).flatMap(({ franjas }) => franjas.map(({ id }) => id)))
  const hayFuera = [...marcadas].some((id) => franjasFuera.has(id.split(':')[1]))

  useEffect(() => {
    const control = new AbortController()
    onConsultar(ruta, { signal: control.signal })
      .then((horario) => {
        if (control.signal.aborted) return
        setDatos(horario)
        setMarcadas(casillasMarcadas(horario.franjas))
      })
      .catch((fallo) => {
        if (fallo.name !== 'AbortError') setError(fallo.message)
      })
    return () => control.abort()
  }, [ruta, onConsultar, intentoCarga])

  useEffect(() => {
    onCambios(hayCambios)
  }, [onCambios, hayCambios])

  function marcar(id, marcada) {
    setMarcadas((anteriores) => {
      const seleccion = new Set(anteriores)
      if (marcada) seleccion.add(id)
      else seleccion.delete(id)
      return seleccion
    })
    setError('')
    setMensaje('')
  }

  async function guardar(evento) {
    evento.preventDefault()
    if (hayFuera) return
    setGuardando(true)
    setError('')
    setMensaje('')
    const franjas = [...marcadas].map((id) => {
      const [dia, franja] = id.split(':')
      return { dia: Number(dia), franja }
    })
    try {
      const horario = await onGuardar(ruta, 'PUT', { version: datos.version, franjas })
      setDatos(horario)
      setMarcadas(casillasMarcadas(horario.franjas))
      setMensaje('Horario tentativo guardado en el borrador.')
    } catch (fallo) {
      setError(fallo.message)
    } finally {
      setGuardando(false)
    }
  }

  if (datos === null) {
    return (
      <div className="docente-card">
        <p role={error ? 'alert' : 'status'}>{error || 'Cargando el horario tentativo…'}</p>
        {error && <button type="button" onClick={() => {
          setError('')
          setIntentoCarga((intento) => intento + 1)
        }}>Reintentar carga</button>}
      </div>
    )
  }

  return (
    <div className="docente-card horario-panel">
      <p className="horario-ayuda">{habilitados.size > 0
        ? `Turnos habilitados por tus propuestas guardadas: ${datos.turnos.filter(({ id }) => habilitados.has(id)).map(({ nombre }) => nombre).join(', ')}.`
        : 'Guarda al menos un turno en Asignaturas propuestas para habilitar sus casillas.'}</p>
      {hayFuera && <p className="docente-notice horario-aviso" id="horario-aviso">
        {abierta ? 'Desmarca las casillas resaltadas para poder guardar. Sus turnos ya no figuran en tus propuestas.' : 'Las casillas resaltadas pertenecen a turnos que ya no figuran en tus propuestas.'}
      </p>}
      <p className="horario-contador" aria-live="polite" aria-atomic="true">
        <strong>{diasMarcados} {diasMarcados === 1 ? 'día seleccionado' : 'días seleccionados'}</strong>
        {referencia !== null && <span>Referencia para {dedicacion}: {referencia} días</span>}
      </p>
      <form onSubmit={guardar} aria-busy={guardando}>
        <fieldset disabled={!abierta || guardando}>
          <legend className="login-sr-only">Disponibilidad general para el semestre</legend>
          <table className="horario-cuadricula" aria-label="Horario tentativo por día y franja" role="table">
            <colgroup><col className="horario-columna-dia" /></colgroup>
            {datos.turnos.map(({ id, franjas }) => <colgroup key={id} span={franjas.length} />)}
            <thead role="rowgroup">
              <tr role="row">
                <th rowSpan={2} scope="col" role="columnheader">Día</th>
                {datos.turnos.map(({ id, nombre, franjas }) => <th key={id} scope="colgroup" role="columnheader" colSpan={franjas.length}>{nombre}</th>)}
              </tr>
              <tr role="row">
                {datos.turnos.flatMap(({ franjas }) => franjas.map(({ id, inicio, fin }) => <th key={id} scope="col" role="columnheader">{inicio}–{fin}</th>))}
              </tr>
            </thead>
            <tbody role="rowgroup">
              {datos.dias.map(({ id: dia, nombre }) => (
                <tr key={dia} role="row">
                  <th scope="row" role="rowheader">{nombre}</th>
                  {datos.turnos.flatMap(({ id: codigo, nombre: turno, franjas }) => franjas.map(({ id: franja, inicio, fin }, index) => {
                    const id = idCasilla(dia, franja)
                    const marcada = marcadas.has(id)
                    const fuera = !habilitados.has(codigo)
                    return (
                      <td key={franja} role="cell">
                        {index === 0 && <span className="horario-turno-movil" aria-hidden="true">{turno}</span>}
                        <label className={`horario-casilla${fuera && marcada ? ' horario-casilla-fuera' : ''}`}>
                          <span className="horario-rango-movil" aria-hidden="true">{inicio}–{fin}</span>
                          <input
                            type="checkbox"
                            aria-label={`${nombre}, ${turno.toLowerCase()}, ${inicio} a ${fin}`}
                            checked={marcada}
                            disabled={fuera && !marcada}
                            aria-describedby={fuera && marcada ? 'horario-aviso' : undefined}
                            onChange={(evento) => marcar(id, evento.target.checked)}
                          />
                        </label>
                      </td>
                    )
                  }))}
                </tr>
              ))}
            </tbody>
          </table>
          {abierta && <div className="docente-save-actions horario-acciones">
            <button type="submit" className="docente-primary" disabled={!hayCambios || hayFuera}>{guardando ? 'Guardando…' : 'Guardar horario tentativo'}</button>
            <p role="status">{mensaje}</p>
          </div>}
        </fieldset>
        {error && <p className="horario-error" role="alert">{error}</p>}
      </form>
    </div>
  )
}
