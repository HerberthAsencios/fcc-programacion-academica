import { useEffect, useRef, useState } from 'react'
import './Login.css'
import CabeceraInstitucional from './CabeceraInstitucional.jsx'

export default function Login({ sesion, mensaje, ingresando, onIngresar, onReintentar, onContinuar }) {
  const [mostrarClave, setMostrarClave] = useState(false)
  const aviso = useRef(null)

  useEffect(() => {
    if (mensaje) aviso.current?.focus()
  }, [mensaje])

  return (
    <div className="login-page">
      <a className="login-skip" href="#acceso">Ir al acceso</a>

      <CabeceraInstitucional />

      <main className="login-main" id="acceso" tabIndex={-1}>
        <section className="login-intro" aria-labelledby="portal-title">
          <p className="login-eyebrow">Disponibilidad docente</p>
          <h1 id="portal-title">Tu disponibilidad,<br /> el primer paso para<br className="login-desktop-break" /> planificar el semestre.</h1>
          <p className="login-description">
            Registra tu propuesta de asignaturas y alternativas de horario
            para el periodo académico al que estás convocado.
          </p>
          <div className="login-intro-note">
            <span className="login-note-line" aria-hidden="true" />
            <p>Puedes guardar tu ficha como borrador y continuar después, antes de enviarla para su revisión.</p>
          </div>
        </section>

        <section className="login-card" aria-labelledby="login-title">
          <p className="login-card-eyebrow">Acceso al sistema</p>
          <h2 id="login-title">Iniciar sesión</h2>
          <p className="login-card-description">Ingresa con tu usuario y contraseña asignados.</p>

          {sesion?.autenticado && (
            <div className="login-active-session">
              <p>Ya tienes una sesión iniciada en este navegador.</p>
              <button className="login-continue" type="button" onClick={onContinuar}>
                Continuar con mi sesión
              </button>
              <p>Para ingresar con otra cuenta, utiliza el formulario.</p>
            </div>
          )}

          {mensaje && (
            <div className="login-error" role="alert" tabIndex={-1} ref={aviso}>
              <strong>{sesion ? 'No pudimos iniciar sesión' : 'No pudimos conectar con el sistema'}</strong>
              <p>{mensaje}</p>
            </div>
          )}

          {!sesion ? (
            <div className="login-session-state">
              {mensaje ? (
                <button className="login-submit" type="button" onClick={onReintentar}>Reintentar conexión</button>
              ) : (
                <p role="status">Comprobando sesión…</p>
              )}
            </div>
          ) : (
            <form onSubmit={onIngresar} aria-busy={ingresando}>
              <fieldset className="login-fields" disabled={ingresando}>
                <legend className="login-sr-only">Credenciales de acceso</legend>
                <div className="login-field">
                  <label htmlFor="login-usuario">Usuario</label>
                  <input
                    id="login-usuario"
                    name="usuario"
                    autoComplete="username"
                    autoCapitalize="none"
                    spellCheck={false}
                    placeholder="Ingresa tu usuario"
                    required
                  />
                </div>
                <div className="login-field">
                  <label htmlFor="login-clave">Contraseña</label>
                  <div className="login-password">
                    <input
                      id="login-clave"
                      name="clave"
                      type={mostrarClave ? 'text' : 'password'}
                      autoComplete="current-password"
                      placeholder="Ingresa tu contraseña"
                      required
                    />
                    <button
                      className="login-password-toggle"
                      type="button"
                      aria-label={mostrarClave ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                      aria-controls="login-clave"
                      aria-pressed={mostrarClave}
                      onClick={() => setMostrarClave((actual) => !actual)}
                    >
                      {mostrarClave ? 'Ocultar' : 'Mostrar'}
                    </button>
                  </div>
                </div>
                <button className="login-submit" type="submit" disabled={ingresando}>
                  {ingresando ? 'Ingresando…' : 'Ingresar'}
                </button>
              </fieldset>
              <span className="login-sr-only" role="status">{ingresando ? 'Verificando credenciales…' : ''}</span>
            </form>
          )}

          <div className="login-help">
            <h3>¿Necesitas ayuda para ingresar?</h3>
            <p>Comunícate con el responsable académico de tu departamento.</p>
          </div>
        </section>
      </main>

      <footer className="login-footer">
        <p>UNMSM · Facultad de Ciencias Contables</p>
        <p>Instrumento de disponibilidad docente</p>
      </footer>
    </div>
  )
}
