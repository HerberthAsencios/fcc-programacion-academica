export default function SessionGate({ sesion, ruta, mensaje, login, children }) {
  if (!sesion && !mensaje) {
    return (
      <main className="session-loading" role="status">
        <p>Comprobando sesión…</p>
      </main>
    )
  }

  if (ruta !== '/disponibilidad' || !sesion?.autenticado) return login

  return children
}
