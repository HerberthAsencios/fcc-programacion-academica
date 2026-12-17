import { useEffect, useRef, useState } from 'react'
import { diasSemana, nuevoBloque, validarBloques, opcionesCoherentes } from './opcionesSemanales.js'
import './OpcionesSemanales.css'

export default function OpcionesSemanales({ curso, codigo, opciones, errorCarga, onReintentar, onGuardar, abierta }) {
  const [bloques, setBloques] = useState(() => [nuevoBloque()])
  const [enEdicion, setEnEdicion] = useState(null)
  const [errores, setErrores] = useState({})
  const [errorEnvio, setErrorEnvio] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const [guardando, setGuardando] = useState(false)
  const formulario = useRef(null)
  const tituloEditor = useRef(null)
  const aviso = useRef(null)
  const agregarBoton = useRef(null)
  const focoPendiente = useRef(null)
  const prefijo = `curso-${curso.id}`

  useEffect(() => {
    if (errorEnvio) aviso.current?.focus()
  }, [errorEnvio])

  useEffect(() => {
    if (enEdicion) tituloEditor.current?.focus()
  }, [enEdicion])

  useEffect(() => {
    if (focoPendiente.current) {
      formulario.current?.elements.namedItem(focoPendiente.current)?.focus()
      focoPendiente.current = null
    }
  }, [bloques])

  function limpiarMensajes() {
    setErrores({})
    setErrorEnvio('')
    setConfirmacion('')
  }

  function actualizar(clave, campo, valor) {
    setBloques((actuales) => actuales.map((bloque) => bloque.clave === clave ? { ...bloque, [campo]: valor } : bloque))
    limpiarMensajes()
  }

  function agregarBloque() {
    const nuevo = nuevoBloque()
    focoPendiente.current = `${nuevo.clave}-dia`
    setBloques((actuales) => [...actuales, nuevo])
    limpiarMensajes()
  }

  function quitarBloque(clave) {
    setBloques((actuales) => actuales.filter((bloque) => bloque.clave !== clave))
    limpiarMensajes()
    agregarBoton.current?.focus()
  }

  function editar(opcion) {
    limpiarMensajes()
    setEnEdicion(opcion)
    setBloques(opcion.bloques.map((bloque) => ({ ...nuevoBloque(), ...bloque, dia: String(bloque.dia) })))
  }

  function cancelar() {
    setEnEdicion(null)
    setBloques([nuevoBloque()])
    limpiarMensajes()
    tituloEditor.current?.focus()
  }

  async function guardar(evento) {
    evento.preventDefault()
    if (guardando) return
    const problemas = validarBloques(bloques)
    setErrores(problemas)
    setErrorEnvio('')
    setConfirmacion('')
    if (problemas.opcion) {
      setErrorEnvio(problemas.opcion)
      return
    }
    const primero = bloques.find(({ clave }) => problemas[clave])
    if (primero) {
      const error = problemas[primero.clave]
      const campo = error.dia ? 'dia' : error.inicio || error.cruce ? 'inicio' : 'fin'
      formulario.current?.elements.namedItem(`${primero.clave}-${campo}`)?.focus()
      return
    }

    setGuardando(true)
    try {
      const opcion = await onGuardar({
        id: enEdicion?.id,
        bloques: bloques.map(({ dia, inicio, fin }) => ({ dia: Number(dia), inicio, fin })),
      })
      setConfirmacion(`Opción ${opcion.numero} ${enEdicion ? 'actualizada' : 'guardada'} en el borrador de ${curso.denominacion_copia}.`)
      setEnEdicion(null)
      setBloques([nuevoBloque()])
    } catch (error) {
      setErrorEnvio(error.message)
    } finally {
      setGuardando(false)
    }
  }

  return (
    <article className="docente-card alternativas-course" aria-labelledby={`${prefijo}-titulo`}>
      <div className="alternativas-course-heading">
        <div>
          <p className="alternativas-course-code">{codigo ? `${codigo} · ` : ''}Prioridad {curso.prioridad}</p>
          <h3 id={`${prefijo}-titulo`}>{curso.denominacion_copia}</h3>
        </div>
        {opciones && <span className="alternativas-count">{opciones.length} {opciones.length === 1 ? 'opción guardada' : 'opciones guardadas'}</span>}
      </div>

      {opciones === null ? (
        <div className="alternativas-load-state">
          <p role={errorCarga ? 'alert' : 'status'}>{errorCarga || 'Cargando las opciones guardadas…'}</p>
          {errorCarga && <button type="button" onClick={onReintentar}>Reintentar carga</button>}
        </div>
      ) : (
        <>
          {opciones.length === 0 ? (
            <div className="alternativas-empty"><strong>Aún no hay alternativas para esta asignatura</strong><p>{abierta ? 'Crea una opción con todos los bloques que propones para la semana.' : 'No se registraron opciones en el borrador.'}</p></div>
          ) : (
            <div className="alternativas-saved-list">
              {opciones.map((opcion) => (
                <section className={`alternativas-saved-option${enEdicion?.id === opcion.id ? ' alternativas-editing' : ''}`} key={opcion.id} aria-label={`Opción ${opcion.numero} de ${curso.denominacion_copia}`}>
                  <div className="alternativas-option-heading">
                    <h4>Opción {opcion.numero} <span>· {opcion.bloques.length} {opcion.bloques.length === 1 ? 'bloque' : 'bloques'}</span></h4>
                    {abierta && <button type="button" onClick={() => editar(opcion)} disabled={guardando || enEdicion !== null} aria-label={`Editar opción ${opcion.numero} de ${curso.denominacion_copia}`}>Editar opción</button>}
                  </div>
                  <table className="alternativas-table">
                    <caption className="login-sr-only">Bloques guardados de la opción {opcion.numero}</caption>
                    <thead><tr><th scope="col">Día</th><th scope="col">Inicio</th><th scope="col">Fin</th></tr></thead>
                    <tbody>{opcion.bloques.map(({ dia, inicio, fin }, posicion) => <tr key={posicion}><th scope="row">{diasSemana[dia - 1]}</th><td>{inicio}</td><td>{fin}</td></tr>)}</tbody>
                  </table>
                  <p className="alternativas-saved-label">{enEdicion?.id === opcion.id ? 'En edición · los datos guardados se conservan hasta actualizar.' : 'Guardada en el borrador'}</p>
                </section>
              ))}
            </div>
          )}
          {!opcionesCoherentes(opciones) && <p className="docente-notice">Las alternativas tienen distinta cantidad o duración de bloques. Antes de enviar la ficha, ajusta las opciones de esta asignatura para que coincidan en ambos aspectos.</p>}

          {abierta && (
            <div className="alternativas-editor">
              <h4 ref={tituloEditor} tabIndex={-1}>{enEdicion ? `Editar opción ${enEdicion.numero}` : 'Nueva opción semanal'}</h4>
              <p className="alternativas-description">Cada opción reúne una alternativa completa para esta asignatura. Registra los bloques de lunes a sábado; puedes agregar más de un bloque.</p>
              <form ref={formulario} onSubmit={guardar} noValidate aria-busy={guardando}>
                <fieldset disabled={guardando}>
                  <legend className="login-sr-only">Bloques de la opción de {curso.denominacion_copia}</legend>
                  {bloques.map((bloque, indice) => {
                    const error = errores[bloque.clave] ?? {}
                    const id = `${prefijo}-${bloque.clave}`
                    return (
                      <fieldset className="alternativas-block" key={bloque.clave}>
                        <legend>Bloque {indice + 1}</legend>
                        <div className="alternativas-block-grid">
                          <div>
                            <label htmlFor={`${id}-dia`}>Día</label>
                            <select id={`${id}-dia`} name={`${bloque.clave}-dia`} value={bloque.dia} required aria-invalid={Boolean(error.dia)} aria-describedby={error.dia ? `${id}-error-dia` : undefined} onChange={(evento) => actualizar(bloque.clave, 'dia', evento.target.value)}>
                              <option value="">Selecciona un día</option>
                              {diasSemana.map((dia, posicion) => <option key={dia} value={posicion + 1}>{dia}</option>)}
                            </select>
                            {error.dia && <p id={`${id}-error-dia`} className="alternativas-field-error" role="alert">{error.dia}</p>}
                          </div>
                          {['inicio', 'fin'].map((campo) => (
                            <div key={campo}>
                              <label htmlFor={`${id}-${campo}`}>{campo === 'inicio' ? 'Hora de inicio' : 'Hora de fin'}</label>
                              <input id={`${id}-${campo}`} name={`${bloque.clave}-${campo}`} type="time" step="60" required value={bloque[campo]} aria-invalid={Boolean(error[campo] || error.cruce)} aria-describedby={[error[campo] && `${id}-error-${campo}`, error.cruce && `${id}-error-cruce`].filter(Boolean).join(' ') || undefined} onChange={(evento) => actualizar(bloque.clave, campo, evento.target.value)} />
                              {error[campo] && <p id={`${id}-error-${campo}`} className="alternativas-field-error" role="alert">{error[campo]}</p>}
                            </div>
                          ))}
                        </div>
                        {error.cruce && <p id={`${id}-error-cruce`} className="alternativas-field-error" role="alert">{error.cruce}</p>}
                        {bloques.length > 1 && <button className="alternativas-remove" type="button" onClick={() => quitarBloque(bloque.clave)} aria-label={`Quitar bloque ${indice + 1} de ${curso.denominacion_copia}`}>Quitar bloque</button>}
                      </fieldset>
                    )
                  })}
                  <button ref={agregarBoton} className="alternativas-add" type="button" onClick={agregarBloque}>+ Agregar bloque</button>
                  <div className="alternativas-editor-actions">
                    <button className="docente-primary" type="submit">{guardando ? 'Guardando opción…' : enEdicion ? 'Actualizar opción' : 'Guardar opción'}</button>
                    {enEdicion && <button type="button" onClick={cancelar}>Cancelar edición</button>}
                  </div>
                </fieldset>
              </form>
            </div>
          )}
          <p className="alternativas-success" role="status">{confirmacion}</p>
          {errorEnvio && <div className="alternativas-submit-error" role="alert" ref={aviso} tabIndex={-1}><strong>No se pudo guardar la opción</strong><p>{errorEnvio}</p><p>Los bloques escritos se conservan para que puedas corregirlos.</p></div>}
        </>
      )}
    </article>
  )
}
