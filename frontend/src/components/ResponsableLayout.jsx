import { useRef } from 'react'
import CabeceraInstitucional from './CabeceraInstitucional.jsx'
import './ResponsableLayout.css'

const vistas = {
  preparacion: { titulo: 'Preparar recopilación', descripcion: 'Organiza el periodo, los docentes convocados y el catálogo de asignaturas.' },
  seguimiento: { titulo: 'Seguimiento de fichas', descripcion: 'Consulta la recepción de las fichas y administra el estado de la recopilación.' },
  historial: { titulo: 'Historial de operaciones', descripcion: 'Consulta los cambios registrados en la recopilación seleccionada.' },
  programacion: { titulo: 'Programación académica', descripcion: 'Consulta la generación y las propuestas de horario de la recopilación.' },
}

export default function ResponsableLayout({
  vista, onVista, puedeProgramar, periodo, controles, children,
  onCerrar, cerrando, ocupado = false, mensajeSesion,
}) {
  const titulo = useRef(null)

  function cambiarVista(id) {
    onVista(id)
    requestAnimationFrame(() => titulo.current?.focus())
  }

  return (
    <div className="gestion-page">
      <a className="gestion-skip" href="#contenido-gestion">Ir al contenido</a>
      <CabeceraInstitucional portal="Portal del responsable">
        <button className="gestion-logout" type="button" onClick={onCerrar} disabled={cerrando || ocupado}>
          {cerrando ? 'Cerrando sesión…' : 'Cerrar sesión'}
        </button>
      </CabeceraInstitucional>
      <div className="gestion-workspace">
        <aside className="gestion-sidebar">
          <p className="gestion-area">Gestión académica</p>
          <p className="gestion-sidebar-title">Disponibilidad docente</p>
          <nav aria-label="Secciones del responsable">
            {Object.entries(vistas).filter(([id]) => id !== 'programacion' || puedeProgramar).map(([id, { titulo }]) => (
              <button key={id} type="button" aria-current={vista === id ? 'page' : undefined} onClick={() => cambiarVista(id)}>
                {titulo}
              </button>
            ))}
          </nav>
        </aside>
        <main id="contenido-gestion" className="gestion-content">
          <div className="gestion-context">{controles}</div>
          <header className="gestion-heading">
            <h1 ref={titulo} tabIndex={-1}>{vistas[vista].titulo}</h1>
            <p>{vistas[vista].descripcion}</p>
          </header>
          {mensajeSesion && <p className="gestion-notice gestion-error" role="alert">{mensajeSesion}</p>}
          {children}
        </main>
      </div>
      <footer className="gestion-footer">UNMSM · Facultad de Ciencias Contables{periodo ? ` · ${periodo}` : ''}</footer>
    </div>
  )
}
