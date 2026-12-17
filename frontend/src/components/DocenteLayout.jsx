import { useEffect, useRef, useState } from 'react'
import { CalendarDays, CircleCheck, ClipboardCheck, Clock3, GraduationCap, NotebookPen, UserRound } from 'lucide-react'
import CabeceraInstitucional from './CabeceraInstitucional.jsx'
import './DocenteLayout.css'
import { etapasFicha } from './etapasFicha.js'

const enlacesFicha = {
  datos: { nombre: 'Datos del docente', icono: <UserRound size={18} aria-hidden="true" /> },
  asignaturas: { nombre: 'Asignaturas propuestas', icono: <GraduationCap size={18} aria-hidden="true" /> },
  horario: { nombre: 'Horario tentativo', icono: <CalendarDays size={18} aria-hidden="true" /> },
  carga: { nombre: 'Carga no lectiva', icono: <NotebookPen size={18} aria-hidden="true" /> },
  revision: { nombre: 'Revisión y envío', icono: <ClipboardCheck size={18} aria-hidden="true" /> },
}

function EstadoBorrador({ estado, fecha }) {
  const icono = estado === 'guardado' ? <CircleCheck size={17} aria-hidden="true" /> : <Clock3 size={17} aria-hidden="true" />
  const leyenda = {
    guardando: 'Guardando borrador…',
    pendiente: 'Cambios sin guardar',
    guardado: fecha ? 'Último guardado' : 'Borrador guardado',
    inicial: 'Borrador sin guardar',
  }[estado]

  return (
    <div className="docente-save-status" data-estado={estado} role="status">
      {icono}
      <span>
        <strong>{leyenda}</strong>
        {estado === 'guardado' && fecha && <time dateTime={fecha}>{new Date(fecha).toLocaleString('es-PE', { timeZone: 'America/Lima' })} (Lima)</time>}
      </span>
    </div>
  )
}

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
  revision, enviada, recibidaVisible = false, seccionesPendientes, observaciones, guardando, ocupado,
  onCerrar, cerrando, mensajeSesion, children,
}) {
  const titulo = useRef(null)
  const contenido = useRef(null)
  const barraMovil = useRef(null)
  const [seccionActiva, setSeccionActiva] = useState('datos')
  const fecha = revision?.actualizada_en
  const estado = recibidaVisible ? 'Ficha recibida' : revision ? 'Borrador' : enviada ? 'Ficha recibida' : 'Sin iniciar'
  const numero = recibidaVisible ? enviada?.numero : revision?.numero
  const seccionesBloqueadas = ocupado || !fichaCargada
  const tieneBorrador = Boolean(revision)
  const hayCambios = seccionesPendientes.length > 0
  const etapasObservadas = new Set(observaciones.map(({ etapa }) => etapa))
  const secciones = etapasFicha
    .filter(({ id }) => mostrarCarga || id !== 'carga')
    .map(({ id }) => ({
      id, ...enlacesFicha[id],
      aviso: seccionesPendientes.includes(id) ? 'Cambios sin guardar' : etapasObservadas.has(id) ? 'Por revisar' : '',
    }))
  const activa = secciones.some(({ id }) => id === seccionActiva && (tieneBorrador || id === 'datos')) ? seccionActiva : 'datos'
  const estadoBorrador = guardando ? 'guardando' : hayCambios ? 'pendiente' : tieneBorrador ? 'guardado' : 'inicial'

  useEffect(() => {
    if (recibidaVisible) titulo.current?.focus()
  }, [recibidaVisible])

  useEffect(() => {
    if (!fichaCargada || recibidaVisible) return
    const panel = contenido.current
    const barra = barraMovil.current
    const encabezados = [...panel.querySelectorAll('.docente-seccion > h2')]
    let cuadro = 0
    let alturaAnterior = -1

    function actualizarSeccion() {
      cuadro = 0
      const alturaBarra = barra.offsetHeight
      if (alturaBarra !== alturaAnterior) {
        alturaAnterior = alturaBarra
        panel.style.setProperty('--docente-desplazamiento-seccion', `${alturaBarra + 18}px`)
      }
      const umbral = Math.max(104, alturaBarra + 32)
      const encabezado = encabezados.findLast((item) => item.getBoundingClientRect().top <= umbral) ?? encabezados[0]
      if (encabezado) setSeccionActiva(encabezado.id.replace('ficha-seccion-', ''))
    }

    function programarActualizacion() {
      if (!cuadro) cuadro = requestAnimationFrame(actualizarSeccion)
    }

    const observador = new ResizeObserver(programarActualizacion)
    observador.observe(panel)
    observador.observe(barra)
    window.addEventListener('scroll', programarActualizacion, { passive: true })
    window.addEventListener('resize', programarActualizacion)
    programarActualizacion()

    return () => {
      cancelAnimationFrame(cuadro)
      panel.style.removeProperty('--docente-desplazamiento-seccion')
      observador.disconnect()
      window.removeEventListener('scroll', programarActualizacion)
      window.removeEventListener('resize', programarActualizacion)
    }
  }, [fichaCargada, mostrarCarga, recibidaVisible, tieneBorrador])

  function cambiarSeccion(id) {
    setSeccionActiva(id)
    onSeccion(id)
  }

  return (
    <div className="docente-page">
      <a className="docente-skip" href="#contenido-ficha">Ir al contenido de la ficha</a>
      <CabeceraInstitucional>
        <button className="docente-logout" type="button" onClick={onCerrar} disabled={cerrando || ocupado}>
          {cerrando ? 'Cerrando sesión…' : 'Cerrar sesión'}
        </button>
      </CabeceraInstitucional>

      <div className="docente-workspace">
        <aside className="docente-sidebar" hidden={recibidaVisible}>
          <nav aria-label="Secciones de la ficha">
            <p className="docente-sidebar-title">Secciones de la ficha</p>
            <ul className="docente-section-links">
              {secciones.map(({ id, nombre, icono, aviso }) => (
                <li key={id}>
                  <button
                    type="button"
                    aria-current={activa === id ? 'location' : undefined}
                    onClick={() => cambiarSeccion(id)}
                    disabled={seccionesBloqueadas || (!tieneBorrador && id !== 'datos')}
                  >
                    {icono}
                    <span>{nombre}
                      {aviso && <small>{aviso}</small>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          {fichaCargada && <EstadoBorrador estado={estadoBorrador} fecha={fecha} />}
        </aside>

        <main ref={contenido} className="docente-content" id="contenido-ficha">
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

          <div ref={barraMovil} className="docente-mobile-nav" hidden={recibidaVisible}>
            <nav aria-label="Secciones de la ficha">
              <label htmlFor="docente-seccion">Ir a una sección</label>
              <select id="docente-seccion" value={activa} onChange={(evento) => cambiarSeccion(evento.target.value)} disabled={seccionesBloqueadas}>
                {secciones.map(({ id, nombre, aviso }) => (
                  <option key={id} value={id} disabled={!tieneBorrador && id !== 'datos'}>
                    {nombre}{aviso && ` · ${aviso}`}
                  </option>
                ))}
              </select>
            </nav>
            {fichaCargada && <EstadoBorrador estado={estadoBorrador} fecha={fecha} />}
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
