import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, CircleCheck, Clock3, Download, Search, Users, X } from 'lucide-react'
import ResumenFicha from './ResumenFicha.jsx'

function DetalleFichaResponsable({ recopilacionId, seleccion, campos, onConsultar, onVolver }) {
  const [ficha, setFicha] = useState(null)
  const [error, setError] = useState('')
  const [intento, setIntento] = useState(0)
  const panel = useRef(null)
  const titulo = useRef(null)

  useEffect(() => {
    if (!panel.current.open) panel.current.showModal()
    titulo.current?.focus()
  }, [])

  useEffect(() => {
    const control = new AbortController()
    onConsultar(`/api/gestion/recopilaciones/${recopilacionId}/convocados/${seleccion.id}/recibida/${seleccion.revision_enviada}/`, {
      signal: control.signal, cache: 'no-store',
    })
      .then(setFicha)
      .catch((errorCarga) => {
        if (errorCarga.name !== 'AbortError') setError(errorCarga.message)
      })
    return () => control.abort()
  }, [recopilacionId, seleccion.id, seleccion.revision_enviada, intento, onConsultar])

  function reintentar() {
    setFicha(null)
    setError('')
    setIntento((actual) => actual + 1)
  }

  function cerrar(evento) {
    evento.preventDefault()
    panel.current.close()
    onVolver()
  }

  return (
    <dialog ref={panel} className="gestion-detalle" aria-labelledby="gestion-detalle-titulo" onCancel={cerrar}>
      <div className="gestion-detail-heading">
        <div>
          <h2 id="gestion-detalle-titulo" ref={titulo} tabIndex={-1}>Ficha recibida</h2>
          <p>{ficha?.recibida.nombres || seleccion.nombres}</p>
        </div>
        <button className="gestion-icon-button" type="button" onClick={cerrar} aria-label="Cerrar ficha" title="Cerrar ficha">
          <X size={20} aria-hidden="true" />
        </button>
      </div>
      {ficha === null ? (
        <div className={`gestion-notice ${error ? 'gestion-error' : ''}`}>
          <p role={error ? 'alert' : 'status'}>{error || 'Consultando la ficha recibida…'}</p>
          {error && <button type="button" onClick={reintentar}>Reintentar consulta</button>}
        </div>
      ) : (
        <>
          <div className="gestion-receipt">
            <strong>Revisión {ficha.recibida.numero}</strong>
            <span>Enviada el <time dateTime={ficha.recibida.enviada_en}>{new Date(ficha.recibida.enviada_en).toLocaleString('es-PE', { timeZone: 'America/Lima' })} (Lima)</time></span>
          </div>
          <ResumenFicha
            docente={ficha.recibida}
            cursos={ficha.cursos}
            horarioTentativo={ficha.horario_tentativo}
            cargaNoLectiva={ficha.carga_no_lectiva_f03}
            actividades={ficha.actividades}
            campos={campos}
            prefijo={`gestion-recibida-${seleccion.id}-${ficha.recibida.numero}`}
          />
        </>
      )}
    </dialog>
  )
}

export default function ConsultaFichasResponsable({ recopilacionId, datos, campos, onConsultar, children }) {
  const [buscar, setBuscar] = useState('')
  const [estado, setEstado] = useState('')
  const [filtros, setFiltros] = useState({ buscar: '', estado: '' })
  const [resultado, setResultado] = useState(null)
  const [intento, setIntento] = useState(0)
  const [seleccion, setSeleccion] = useState(null)
  const tituloListado = useRef(null)
  const parametros = new URLSearchParams()
  if (filtros.buscar) parametros.set('buscar', filtros.buscar)
  if (filtros.estado) parametros.set('estado', filtros.estado)
  const consulta = parametros.toString()

  useEffect(() => {
    if (!datos || !consulta) return
    const control = new AbortController()
    onConsultar(`/api/gestion/recopilaciones/${recopilacionId}/seguimiento/?${consulta}`, {
      signal: control.signal, cache: 'no-store',
    })
      .then((respuesta) => setResultado({ consulta, base: datos, intento, docentes: respuesta.docentes }))
      .catch((error) => {
        if (error.name !== 'AbortError') setResultado({ consulta, base: datos, intento, error: error.message })
      })
    return () => control.abort()
  }, [consulta, datos, intento, recopilacionId, onConsultar])

  function aplicar(evento) {
    evento.preventDefault()
    aplicarFiltros(buscar.trim(), estado)
  }

  function aplicarFiltros(busqueda, estadoAplicado) {
    setFiltros({ buscar: busqueda, estado: estadoAplicado })
    setIntento((actual) => actual + 1)
  }

  function filtrarPorIndicador(nuevoEstado) {
    setEstado(nuevoEstado)
    aplicarFiltros(filtros.buscar, nuevoEstado)
    tituloListado.current?.focus()
  }

  function limpiar() {
    setBuscar('')
    setEstado('')
    setFiltros({ buscar: '', estado: '' })
  }

  if (!datos) return null

  const resultadoActual = resultado?.consulta === consulta && resultado?.base === datos && resultado?.intento === intento
  const docentes = consulta ? (resultadoActual ? resultado.docentes : null) : datos.docentes
  const error = consulta && resultadoActual ? resultado.error : ''
  const cambiosPendientes = buscar.trim() !== filtros.buscar || estado !== filtros.estado
  const avance = datos.total > 0 ? Math.floor(100 * datos.recibidas / datos.total) : 0
  const indicadores = [
    { etiqueta: 'Convocados', cantidad: datos.total, estado: '', icono: <Users size={20} aria-hidden="true" /> },
    { etiqueta: 'Recibidas', cantidad: datos.recibidas, estado: 'RECIBIDA', icono: <CircleCheck size={20} aria-hidden="true" /> },
    { etiqueta: 'Pendientes', cantidad: datos.pendientes, estado: 'PENDIENTE', icono: <Clock3 size={20} aria-hidden="true" /> },
  ]

  return (
    <>
      <section className="gestion-recepcion" aria-label="Resumen de recepción">
        <div className="gestion-summary" role="group" aria-label="Filtrar fichas por estado">
          {indicadores.map(({ etiqueta, cantidad, estado: estadoIndicador, icono }) => (
            <button key={etiqueta} type="button" className="gestion-metrica" data-estado={estadoIndicador} aria-pressed={filtros.estado === estadoIndicador} onClick={() => filtrarPorIndicador(estadoIndicador)}>
              <span className="gestion-metrica-icono">{icono}</span>
              <span className="gestion-metrica-texto"><span>{etiqueta}</span><strong>{cantidad}</strong></span>
              <ArrowUpRight className="gestion-metrica-flecha" size={16} aria-hidden="true" />
            </button>
          ))}
        </div>
        <div className="gestion-avance">
          <label htmlFor="gestion-avance-recepcion">Avance de recepción</label>
          <strong aria-hidden="true">{avance}%</strong>
          <progress id="gestion-avance-recepcion" max={datos.total || 1} value={datos.recibidas} aria-valuetext={`${avance}% (${datos.recibidas} de ${datos.total} convocados)`} />
        </div>
      </section>
      {children}
      <section className="gestion-card gestion-listado" aria-labelledby="gestion-docentes-titulo">
        <div className="gestion-card-header">
          <div>
            <h2 id="gestion-docentes-titulo" ref={tituloListado} tabIndex={-1}>Fichas docentes</h2>
          </div>
          {docentes ? (
            <a className="gestion-export" href={`/api/gestion/recopilaciones/${recopilacionId}/disponibilidad.csv${consulta ? `?${consulta}` : ''}`}><Download size={17} aria-hidden="true" /> Exportar CSV</a>
          ) : <button type="button" disabled><Download size={17} aria-hidden="true" /> Exportar CSV</button>}
        </div>
        <form className="gestion-filters" onSubmit={aplicar} role="search" aria-label="Filtrar fichas docentes">
          <label>Buscar docente
            <span className="gestion-campo-busqueda">
              <Search size={17} aria-hidden="true" />
              <input type="search" value={buscar} onChange={(evento) => setBuscar(evento.target.value)} placeholder="Nombre o código" />
            </span>
          </label>
          <label>Estado de la ficha
            <select value={estado} onChange={(evento) => setEstado(evento.target.value)}>
              <option value="">Todos los estados</option><option value="RECIBIDA">Recibidas</option><option value="PENDIENTE">Pendientes</option>
            </select>
          </label>
          <div className="gestion-filter-actions">
            <button className="gestion-primary" type="submit">Aplicar filtros</button>
            <button type="button" onClick={limpiar} disabled={!buscar && !estado && !consulta}>Limpiar</button>
          </div>
        </form>
        {cambiosPendientes && <p className="gestion-filter-note">Pulsa Aplicar filtros para actualizar la consulta con los cambios.</p>}
        {error ? (
          <div className="gestion-notice gestion-error"><p role="alert">{error}</p><button type="button" onClick={() => setIntento((actual) => actual + 1)}>Reintentar consulta</button></div>
        ) : !docentes ? <p className="gestion-empty" role="status">Consultando fichas…</p> : (
          <>
            <p className="gestion-results" role="status">{docentes.length} de {datos.total} docentes{consulta ? ' coinciden con los filtros aplicados.' : ' en esta recopilación.'}</p>
            {filtros.estado === 'PENDIENTE' && <p className="gestion-results">Los docentes pendientes aún deben enviar su ficha para disponer de bloques exportables.</p>}
            {docentes.length === 0 ? (
              <p className="gestion-empty">{consulta ? 'No hay docentes que coincidan con los filtros.' : 'Aún no hay docentes convocados en esta recopilación.'}</p>
            ) : (
              <div className="gestion-table-scroll">
                <table className="gestion-docentes" aria-labelledby="gestion-docentes-titulo">
                  <thead><tr><th scope="col">Código</th><th scope="col">Docente</th><th scope="col">Estado</th><th scope="col">Revisión</th><th scope="col">Fecha de envío</th><th scope="col">Consulta</th></tr></thead>
                  <tbody>
                    {docentes.map((docente) => (
                      <tr key={docente.id}>
                        <td data-label="Código">{docente.codigo}</td>
                        <td data-label="Docente">{docente.nombres}</td>
                        <td data-label="Estado"><span className={`gestion-badge ${docente.estado === 'RECIBIDA' ? 'gestion-badge-received' : 'gestion-badge-pending'}`}>{docente.estado === 'RECIBIDA' ? 'Recibida' : 'Pendiente'}</span></td>
                        <td data-label="Revisión">{docente.revision_enviada ?? '—'}</td>
                        <td data-label="Fecha de envío">{docente.fecha_envio ? <time dateTime={docente.fecha_envio}>{new Date(docente.fecha_envio).toLocaleString('es-PE', { timeZone: 'America/Lima' })}</time> : '—'}</td>
                        <td data-label="Consulta">{docente.estado === 'RECIBIDA' ? <button type="button" onClick={() => setSeleccion(docente)} aria-label={`Ver ficha de ${docente.nombres}, revisión ${docente.revision_enviada}`}>Ver ficha <ArrowUpRight size={15} aria-hidden="true" /></button> : <span className="gestion-muted">Sin envío</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </section>
      {seleccion && <DetalleFichaResponsable key={`${seleccion.id}-${seleccion.revision_enviada}`} recopilacionId={recopilacionId} seleccion={seleccion} campos={campos} onConsultar={onConsultar} onVolver={() => setSeleccion(null)} />}
    </>
  )
}
