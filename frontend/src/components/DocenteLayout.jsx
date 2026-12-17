import { useEffect, useRef } from 'react'
import CabeceraInstitucional from './CabeceraInstitucional.jsx'
import './DocenteLayout.css'
import { etapasFicha } from './etapasFicha.js'

export function SeccionFicha({ id, children }) {
  const { titulo } = etapasFicha.find((etapa) => etapa.id === id)
  const encabezado = `ficha-seccion-${id}`

  return (
    <section className="docente-seccion" aria-labelledby={encabezado}>
      <h2 id={encabezado} tabIndex={-1}>{titulo}</h2>
      {children}
    </section>
  )
}

export default function DocenteLayout({
  convocatoria, convocatorias, onRecopilacion, onSeccion, fichaCargada, mostrarCarga,
  revision, enviada, recibidaVisible = false, hayCambios, ocupado, onCerrar, cerrando, mensajeSesion, children,
}) {
  const titulo = useRef(null)
  const fecha = revision?.actualizada_en
  const estado = recibidaVisible ? 'Ficha recibida' : revision ? 'Borrador' : enviada ? 'Ficha recibida' : 'Sin iniciar'
  const numero = recibidaVisible ? enviada?.numero : revision?.numero
  const seccionesBloqueadas = ocupado || !fichaCargada
  const secciones = mostrarCarga ? etapasFicha : etapasFicha.filter(({ id }) => id !== 'carga')

  useEffect(() => {
    if (recibidaVisible) titulo.current?.focus()
  }, [recibidaVisible])

  return (
    <div className="docente-page">
      <a className="docente-skip" href="#contenido-ficha">Ir al contenido de la ficha</a>
      <CabeceraInstitucional>
        <button className="docente-logout" type="button" onClick={onCerrar} disabled={cerrando || ocupado}>
          {cerrando ? 'Cerrando sesión…' : 'Cerrar sesión'}
        </button>
      </CabeceraInstitucional>

      <div className="docente-workspace">
        <aside className="docente-sidebar">
          <p className="docente-eyebrow">Ficha docente</p>
          <p className="docente-periodo">{convocatoria.periodo}</p>
          <nav className="docente-desktop-nav" aria-label="Secciones de la ficha" hidden={recibidaVisible}>
            <ul className="docente-section-links">
              {secciones.map(({ id, titulo }) => (
                <li key={id}>
                  <button
                    type="button"
                    onClick={() => onSeccion(id)}
                    disabled={seccionesBloqueadas || (!revision && id !== 'datos')}
                  >
                    {titulo}
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <nav className="docente-mobile-nav" aria-label="Secciones de la ficha" hidden={recibidaVisible}>
            <label htmlFor="docente-seccion">Ir a una sección
              <select id="docente-seccion" value="" onChange={(evento) => onSeccion(evento.target.value)} disabled={seccionesBloqueadas}>
                <option value="" disabled>Elige una sección</option>
                {secciones.map(({ id, titulo }) => <option key={id} value={id} disabled={!revision && id !== 'datos'}>{titulo}</option>)}
              </select>
            </label>
          </nav>
        </aside>

        <main className="docente-content" id="contenido-ficha">
          <div className="docente-context">
            <label htmlFor="docente-recopilacion">Recopilación
              <select
                id="docente-recopilacion"
                value={String(convocatoria.id)}
                onChange={(evento) => onRecopilacion(evento.target.value)}
                disabled={ocupado || hayCambios}
              >
                {convocatorias.map(({ id, periodo }) => <option key={id} value={id}>{periodo}</option>)}
              </select>
            </label>
            <div className="docente-badges">
              <span className={`docente-badge ${convocatoria.estado === 'ABIERTA' ? 'docente-badge-open' : ''}`}>
                Recopilación {convocatoria.estado.toLowerCase()}
              </span>
              <span className="docente-badge docente-badge-draft">{estado}{numero ? ` · Revisión ${numero}` : ''}</span>
            </div>
          </div>

          <div className="docente-title-block">
            <h1 ref={titulo} tabIndex={-1}>{recibidaVisible ? 'Ficha recibida' : 'Disponibilidad docente'}</h1>
          </div>

          <div className="docente-save-status" role="status" hidden={recibidaVisible}>
            <span className={`docente-status-dot ${hayCambios ? 'docente-status-pending' : ''}`} aria-hidden="true" />
            <span>{hayCambios ? 'Hay cambios sin guardar en la ficha.' : 'Último guardado del borrador: '}
              {!hayCambios && (fecha
                ? <time dateTime={fecha}>{new Date(fecha).toLocaleString('es-PE', { timeZone: 'America/Lima' })} (Lima)</time>
                : 'No registrado')}
            </span>
          </div>
          {mensajeSesion && <p className="docente-notice" role="alert">{mensajeSesion}</p>}
          {convocatoria.estado !== 'ABIERTA' && <p className="docente-notice">La recopilación está cerrada para edición. Puedes consultar la ficha guardada.</p>}

          {children}

        </main>
      </div>
      <footer className="docente-footer">UNMSM · Facultad de Ciencias Contables · Instrumento de disponibilidad docente</footer>
    </div>
  )
}
