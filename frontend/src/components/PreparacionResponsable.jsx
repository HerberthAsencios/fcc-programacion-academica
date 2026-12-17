import { useEffect, useState } from 'react'

const camposPeriodo = [
  { nombre: 'codigo', etiqueta: 'Código del periodo', limite: 20 },
  { nombre: 'denominacion', etiqueta: 'Nombre del periodo', limite: 100 },
]
const camposDocente = [
  { nombre: 'codigo', etiqueta: 'Código docente', limite: 30 },
  { nombre: 'nombres', etiqueta: 'Apellidos y nombres', limite: 200 },
  { nombre: 'contacto', etiqueta: 'Contacto (opcional)', limite: 254, opcional: true },
]
const camposAsignatura = [
  { nombre: 'codigo', etiqueta: 'Código de asignatura', limite: 30 },
  { nombre: 'denominacion', etiqueta: 'Nombre de asignatura', limite: 200 },
]

function textoBusqueda(valor) {
  return valor.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('es').trim()
}

function FormularioRegistro({ campos, textoBoton, ocupado, onGuardar }) {
  const [error, setError] = useState('')
  const [errores, setErrores] = useState({})
  const [guardando, setGuardando] = useState(false)

  async function guardar(evento) {
    evento.preventDefault()
    if (ocupado || guardando) return
    const formulario = evento.currentTarget
    setGuardando(true)
    setError('')
    setErrores({})
    try {
      await onGuardar(Object.fromEntries(new FormData(formulario)))
      formulario.reset()
    } catch (fallo) {
      setError(fallo.message)
      setErrores(fallo.campos || {})
      const primerCampo = Object.keys(fallo.campos || {})[0]
      formulario.elements.namedItem(primerCampo)?.focus()
    } finally {
      setGuardando(false)
    }
  }

  return (
    <form className="gestion-prep-form" onSubmit={guardar}>
      <fieldset disabled={ocupado}>
        <div className="gestion-prep-fields">
          {campos.map(({ nombre, etiqueta, limite, opcional, opciones }) => (
            <label key={nombre}>{etiqueta}
              {opciones ? (
                <select name={nombre} required defaultValue="" aria-invalid={Boolean(errores[nombre])}>
                  <option value="">Selecciona una opción</option>
                  {opciones.map(({ valor, texto }) => <option key={valor} value={valor}>{texto}</option>)}
                </select>
              ) : <input name={nombre} maxLength={limite} required={!opcional} aria-invalid={Boolean(errores[nombre])} />}
              {errores[nombre] && <span className="gestion-field-error">{errores[nombre].map(({ message }) => message).join(' ')}</span>}
            </label>
          ))}
        </div>
        <button className="gestion-primary" type="submit">{guardando ? 'Guardando…' : textoBoton}</button>
      </fieldset>
      {error && <p className="gestion-notice gestion-error" role="alert">{error}</p>}
    </form>
  )
}

export default function PreparacionResponsable({ recopilacionId, puedePreparar, ocupado, onOcupado, onConsultar, onEnviar, onCrear, onActualizar }) {
  const [resultado, setResultado] = useState(null)
  const [intento, setIntento] = useState(0)
  const [aviso, setAviso] = useState(null)
  const [errorCambio, setErrorCambio] = useState(null)
  const [tipoPeriodo, setTipoPeriodo] = useState('nuevo')
  const [buscarDocente, setBuscarDocente] = useState('')
  const [buscarAsignatura, setBuscarAsignatura] = useState('')

  useEffect(() => {
    const control = new AbortController()
    const peticiones = [onConsultar('/api/gestion/preparacion/', { signal: control.signal, cache: 'no-store' })]
    if (recopilacionId) peticiones.push(onConsultar(`/api/gestion/recopilaciones/${recopilacionId}/convocados/`, { signal: control.signal, cache: 'no-store' }))
    Promise.all(peticiones)
      .then(([referencias, convocatoria]) => setResultado({ recopilacionId, intento, referencias, convocados: convocatoria?.convocados || [] }))
      .catch((error) => {
        if (error.name !== 'AbortError') setResultado((anterior) => ({
          ...(anterior?.recopilacionId === recopilacionId ? anterior : {}),
          recopilacionId, intento, error: error.message,
        }))
      })
    return () => control.abort()
  }, [recopilacionId, intento, onConsultar])

  async function escribir(ruta, datos, confirmacion, metodo = 'POST') {
    onOcupado(true)
    setAviso(null)
    setErrorCambio(null)
    try {
      const respuesta = await onEnviar(ruta, metodo, datos)
      setAviso({ recopilacionId: respuesta.recopilacion ? String(respuesta.recopilacion.id) : recopilacionId, texto: confirmacion })
      setIntento((actual) => actual + 1)
      if (respuesta.recopilacion) onCrear(respuesta.recopilacion)
      else onActualizar()
      return respuesta
    } finally {
      onOcupado(false)
    }
  }

  async function cambiarConvocado(convocado) {
    try {
      await escribir(`/api/gestion/recopilaciones/${recopilacionId}/convocados/${convocado.id}/`, { activo: !convocado.activo },
        `Convocatoria de ${convocado.nombres} ${convocado.activo ? 'desactivada' : 'activada'}.`, 'PUT')
    } catch (error) {
      setErrorCambio({ recopilacionId, texto: error.message })
    }
  }

  const actual = resultado?.recopilacionId === recopilacionId ? resultado : null
  if (!actual?.referencias) {
    return <div className={`gestion-notice ${actual?.error ? 'gestion-error' : ''}`}>
      <p role={actual?.error ? 'alert' : 'status'}>{actual?.error || 'Consultando los datos de preparación…'}</p>
      {actual?.error && <button type="button" onClick={() => setIntento((valor) => valor + 1)}>Reintentar consulta</button>}
    </div>
  }

  const { referencias, convocados } = actual
  const bloqueado = ocupado || actual.intento !== intento || Boolean(actual.error)
  const periodoActual = referencias.periodos.find((periodo) => String(periodo.recopilacion__id) === recopilacionId)
  const periodosDisponibles = referencias.periodos.filter((periodo) => !periodo.recopilacion__id)
  const palabrasDocente = textoBusqueda(buscarDocente).split(/\s+/).filter(Boolean)
  const disponibles = referencias.docentes.filter((docente) => !convocados.some((convocado) => convocado.docente_id === docente.id)
    && palabrasDocente.every((palabra) => textoBusqueda(`${docente.codigo} ${docente.nombres}`).includes(palabra)))
  const palabrasAsignatura = textoBusqueda(buscarAsignatura).split(/\s+/).filter(Boolean)
  const asignaturas = referencias.asignaturas.filter(({ codigo, denominacion }) => palabrasAsignatura.every((palabra) => textoBusqueda(`${codigo} ${denominacion}`).includes(palabra)))

  return (
    <div className="gestion-preparacion">
      {actual.intento !== intento && <p className="gestion-notice" role="status">Actualizando preparación…</p>}
      {actual.error && <div className="gestion-notice gestion-error"><p role="alert">{actual.error}</p><button type="button" onClick={() => setIntento((valor) => valor + 1)}>Reintentar consulta</button></div>}
      {aviso?.recopilacionId === recopilacionId && <p className="gestion-notice gestion-success" role="status">{aviso.texto}</p>}
      {errorCambio?.recopilacionId === recopilacionId && <p className="gestion-notice gestion-error" role="alert">{errorCambio.texto}</p>}
      <section className="gestion-card" aria-labelledby="prep-recopilacion">
        <h2 id="prep-recopilacion">Recopilación</h2>
        {periodoActual && <p className="gestion-prep-description">{periodoActual.codigo} · {periodoActual.denominacion}</p>}
        {puedePreparar && (
          <details className="gestion-prep-details" open={!recopilacionId}>
            <summary>Crear recopilación</summary>
            <p className="gestion-prep-description">La recopilación se crea en preparación. Podrás abrirla desde Seguimiento de fichas.</p>
            <label>Periodo de la nueva recopilación
              <select value={tipoPeriodo} onChange={(evento) => setTipoPeriodo(evento.target.value)} disabled={bloqueado}>
                <option value="nuevo">Registrar un periodo nuevo</option><option value="existente">Usar un periodo registrado</option>
              </select>
            </label>
            <FormularioRegistro key={tipoPeriodo} ocupado={bloqueado} textoBoton="Crear recopilación"
              campos={tipoPeriodo === 'nuevo' ? camposPeriodo : [{ nombre: 'periodo_id', etiqueta: 'Periodo registrado', opciones: periodosDisponibles.map(({ id, codigo, denominacion }) => ({ valor: id, texto: `${codigo} · ${denominacion}` })) }]}
              onGuardar={(datos) => escribir('/api/gestion/recopilaciones/', tipoPeriodo === 'nuevo' ? datos : { periodo_id: Number(datos.periodo_id) }, 'Recopilación creada en preparación.')} />
            {tipoPeriodo === 'existente' && periodosDisponibles.length === 0 && <p className="gestion-prep-description">Todos los periodos registrados ya tienen una recopilación.</p>}
          </details>
        )}
      </section>

      {recopilacionId && <>
        <section className="gestion-card" aria-labelledby="prep-convocados">
          <h2 id="prep-convocados">Docentes convocados</h2>
          <p className="gestion-prep-description">Las convocatorias activas cuentan en el seguimiento y permiten al docente acceder a su ficha. Al desactivarlas se conservan sus datos.</p>
          {puedePreparar && <>
            <label>Buscar docente para convocar<input type="search" placeholder="Nombre o código" value={buscarDocente} onChange={(evento) => setBuscarDocente(evento.target.value)} /></label>
            {disponibles.length > 0 ? <FormularioRegistro ocupado={bloqueado} textoBoton="Convocar docente"
              campos={[{ nombre: 'docente_id', etiqueta: 'Docente registrado', opciones: disponibles.map(({ id, codigo, nombres }) => ({ valor: id, texto: `${codigo} · ${nombres}` })) }]}
              onGuardar={(datos) => escribir(`/api/gestion/recopilaciones/${recopilacionId}/convocados/`, { docente_id: Number(datos.docente_id) }, 'Docente incorporado a la convocatoria.')} />
              : <p className="gestion-empty">{buscarDocente ? 'No hay docentes disponibles que coincidan con la búsqueda.' : 'Todos los docentes registrados ya figuran en esta convocatoria.'}</p>}
            <details className="gestion-prep-details">
              <summary>Registrar y convocar un docente nuevo</summary>
              <p className="gestion-prep-description">Para ingresar a su ficha, el docente necesita una cuenta vinculada. Este registro prepara sus datos y su convocatoria.</p>
              <FormularioRegistro campos={camposDocente} ocupado={bloqueado} textoBoton="Registrar y convocar"
                onGuardar={(datos) => escribir(`/api/gestion/recopilaciones/${recopilacionId}/convocados/`, datos, 'Docente registrado y convocado.')} />
            </details>
          </>}
          {convocados.length === 0 ? <p className="gestion-empty">Aún no hay docentes convocados.</p> : <div className="gestion-table-scroll">
            <table className="gestion-docentes" aria-labelledby="prep-convocados">
              <thead><tr><th scope="col">Código</th><th scope="col">Docente</th><th scope="col">Convocatoria</th><th scope="col">Cuenta</th>{puedePreparar && <th scope="col">Acción</th>}</tr></thead>
              <tbody>{convocados.map((convocado) => <tr key={convocado.id}>
                <td data-label="Código">{convocado.codigo}</td><td data-label="Docente">{convocado.nombres}</td>
                <td data-label="Convocatoria"><span className={`gestion-badge ${convocado.activo ? 'gestion-badge-open' : ''}`}>{convocado.activo ? 'Activa' : 'Inactiva'}</span></td>
                <td data-label="Cuenta">{convocado.tiene_cuenta ? 'Vinculada' : 'Pendiente de vincular'}</td>
                {puedePreparar && <td data-label="Acción"><button type="button" disabled={bloqueado} onClick={() => cambiarConvocado(convocado)} aria-label={`${convocado.activo ? 'Desactivar' : 'Activar'} convocatoria de ${convocado.nombres}`}>{convocado.activo ? 'Desactivar' : 'Activar'}</button></td>}
              </tr>)}</tbody>
            </table>
          </div>}
        </section>

        <section className="gestion-card" aria-labelledby="prep-asignaturas">
          <h2 id="prep-asignaturas">Catálogo de asignaturas</h2>
          <p className="gestion-prep-description">Las asignaturas activas de este catálogo están disponibles para todas las recopilaciones.</p>
          {puedePreparar && <details className="gestion-prep-details">
            <summary>Registrar asignatura</summary>
            <FormularioRegistro campos={camposAsignatura} ocupado={bloqueado} textoBoton="Registrar asignatura"
              onGuardar={(datos) => escribir(`/api/gestion/recopilaciones/${recopilacionId}/asignaturas/`, datos, 'Asignatura registrada en el catálogo.')} />
          </details>}
          <label>Buscar asignatura<input type="search" placeholder="Nombre o código" value={buscarAsignatura} onChange={(evento) => setBuscarAsignatura(evento.target.value)} /></label>
          <p className="gestion-results">{asignaturas.length} {asignaturas.length === 1 ? 'asignatura' : 'asignaturas'}</p>
          {asignaturas.length === 0 ? <p className="gestion-empty">No hay asignaturas que coincidan con la búsqueda.</p> : <div className="gestion-table-scroll">
            <table aria-labelledby="prep-asignaturas"><thead><tr><th scope="col">Código</th><th scope="col">Asignatura</th><th scope="col">Estado</th></tr></thead>
              <tbody>{asignaturas.map(({ id, codigo, denominacion, activo }) => <tr key={id}><td>{codigo}</td><td>{denominacion}</td><td>{activo ? 'Activa' : 'Inactiva'}</td></tr>)}</tbody>
            </table>
          </div>}
        </section>
      </>}
    </div>
  )
}
