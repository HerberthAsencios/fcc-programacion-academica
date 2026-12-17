import './CabeceraInstitucional.css'

export default function CabeceraInstitucional({ children, portal = 'Portal docente' }) {
  return (
    <header className="institutional-header">
      <div className="institutional-header-inner">
        <img
          className="institutional-logo"
          src="/identidad/unmsm-blanco.png"
          width="180"
          height="66.4"
          alt="Universidad Nacional Mayor de San Marcos"
        />
        <div className="institutional-faculty">
          <p>Facultad de Ciencias Contables</p>
          <span>Departamento Académico de Contabilidad</span>
        </div>
        <div className="institutional-actions">
          <span className="institutional-portal-label">{portal}</span>
          {children}
        </div>
      </div>
    </header>
  )
}
