import { useRef } from 'react'
import { CalendarDays, ClipboardCheck, FolderOpen, History, LogOut } from 'lucide-react'
import CabeceraInstitucional from './CabeceraInstitucional.jsx'
import './ResponsableLayout.css'

const vistas = {
  preparacion: { titulo: 'Preparar recopilación', etiqueta: 'Preparación', icono: <FolderOpen size={18} aria-hidden="true" /> },
  seguimiento: { titulo: 'Seguimiento de fichas', etiqueta: 'Seguimiento', icono: <ClipboardCheck size={18} aria-hidden="true" /> },
  historial: { titulo: 'Historial de operaciones', etiqueta: 'Historial', icono: <History size={18} aria-hidden="true" /> },
  programacion: { titulo: 'Programación académica', etiqueta: 'Programación', icono: <CalendarDays size={18} aria-hidden="true" /> },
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
          <LogOut size={17} aria-hidden="true" />
          {cerrando ? 'Cerrando sesión…' : 'Cerrar sesión'}
        </button>
      </CabeceraInstitucional>
      <div className="gestion-workspace">
        <aside className="gestion-sidebar">
          <p className="gestion-sidebar-title">Disponibilidad docente</p>
          <nav aria-label="Secciones del responsable">
            {Object.entries(vistas).filter(([id]) => id !== 'programacion' || puedeProgramar).map(([id, { etiqueta, icono }]) => (
              <button key={id} type="button" aria-current={vista === id ? 'page' : undefined} onClick={() => cambiarVista(id)}>
                {icono}
                {etiqueta}
              </button>
            ))}
          </nav>
        </aside>
        <main id="contenido-gestion" className="gestion-content">
          <header className="gestion-heading">
            <h1 ref={titulo} tabIndex={-1}>{vistas[vista].titulo}</h1>
            {controles && <div className="gestion-context">{controles}</div>}
          </header>
          {mensajeSesion && <p className="gestion-notice gestion-error" role="alert">{mensajeSesion}</p>}
          {children}
        </main>
      </div>
      <footer className="gestion-footer">UNMSM · Facultad de Ciencias Contables{periodo ? ` · ${periodo}` : ''}</footer>
    </div>
  )
}
