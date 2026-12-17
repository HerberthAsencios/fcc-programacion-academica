import { useEffect, useLayoutEffect, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import Login from './components/Login.jsx'
import SessionGate from './components/SessionGate.jsx'
import DocenteLayout, { SeccionFicha } from './components/DocenteLayout.jsx'
import { etapasFicha } from './components/etapasFicha.js'
import AsignaturasPropuestas from './components/AsignaturasPropuestas.jsx'
import HorarioTentativo from './components/HorarioTentativo.jsx'
import CargaNoLectiva from './components/CargaNoLectiva.jsx'
import RevisionEnvio from './components/RevisionEnvio.jsx'
import FichaRecibida from './components/FichaRecibida.jsx'
import HistorialRecopilacion from './components/HistorialRecopilacion.jsx'
import ResponsableLayout from './components/ResponsableLayout.jsx'
import ConsultaFichasResponsable from './components/ConsultaFichasResponsable.jsx'
import PreparacionResponsable from './components/PreparacionResponsable.jsx'

const campos = [
  { nombre: 'categoria', etiqueta: 'Categoría', limite: 100, grupo: 'Información académica' },
  {
    nombre: 'dedicacion',
    etiqueta: 'Régimen de dedicación',
    grupo: 'Información académica',
    opciones: [
      { valor: 'DE', etiqueta: 'DE · Dedicación exclusiva' },
      { valor: 'TC', etiqueta: 'TC · Tiempo completo' },
      { valor: 'TP', etiqueta: 'TP · Tiempo parcial' },
    ],
  },
  { nombre: 'horas_dedicacion', etiqueta: 'Horas de dedicación', tipo: 'number', min: '0', max: '9999', step: '1', grupo: 'Información académica' },
  { nombre: 'telefono', etiqueta: 'Teléfono', tipo: 'tel', limite: 30, grupo: 'Información de contacto' },
  { nombre: 'correo', etiqueta: 'Correo electrónico', tipo: 'email', limite: 254, grupo: 'Información de contacto' },
]

function datosGenerales(borrador) {
  return {
    contacto: borrador?.contacto ?? '',
    ...Object.fromEntries(
      campos.map(({ nombre }) => [nombre, borrador?.[nombre] ?? '']),
    ),
  }
}

async function solicitar(ruta, opciones) {
  const respuesta = await fetch(ruta, opciones)
  const datos = await respuesta.json().catch(() => null)

  if (!respuesta.ok || datos === null) {
    const error = new Error(datos?.error ?? `Error en la solicitud (${respuesta.status}).`)
    error.campos = datos?.campos
    error.cursosConHorario = datos?.cursos_con_horario
    throw error
  }

  return datos
}

function enviarJson(ruta, method, csrfToken, datos) {
  return solicitar(ruta, {
    method,
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken,
    },
    body: JSON.stringify(datos),
  })
}
const diasSemana = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']

function AsignaturasYHorario({ convocatoria, dedicacion, onGuardarSeccion, onCambiosAsignaturas, onCambiosHorario }) {
  const [asignaturas, setAsignaturas] = useState(null)
  const [{ cursos, version }, setTabla] = useState({ cursos: [], version: null })
  const [errorCarga, setErrorCarga] = useState('')
  const [intentoCarga, setIntentoCarga] = useState(0)
  const rutaBase = `/api/disponibilidad/${convocatoria.id}`

  useEffect(() => {
    const control = new AbortController()
    const opciones = { signal: control.signal }
    Promise.all([
      solicitar(`${rutaBase}/asignaturas/`, opciones),
      solicitar(`${rutaBase}/cursos/`, opciones),
    ])
      .then(([catalogo, borrador]) => {
        setAsignaturas(catalogo.asignaturas)
        setTabla(borrador)
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setErrorCarga(error.message)
      })
    return () => control.abort()
  }, [rutaBase, intentoCarga])

  async function guardarCursos(propuestas, quitar_con_horario = []) {
    const tabla = await onGuardarSeccion(`${rutaBase}/cursos/`, 'PUT', {
      cursos: propuestas, version, quitar_con_horario,
    })
    setTabla(tabla)
  }

  return (
    <>
      <SeccionFicha id="asignaturas">
        {asignaturas === null ? (
          <div className="docente-card">
            <p role={errorCarga ? 'alert' : 'status'}>{errorCarga || 'Cargando el catálogo y las asignaturas guardadas…'}</p>
            {errorCarga && <button type="button" onClick={() => {
              setErrorCarga('')
              setIntentoCarga((actual) => actual + 1)
            }}>Reintentar carga</button>}
          </div>
        ) : (
          <AsignaturasPropuestas
            asignaturas={asignaturas}
            cursos={cursos}
            dedicacion={dedicacion}
            abierta={convocatoria.estado === 'ABIERTA'}
            onGuardar={guardarCursos}
            onCambios={onCambiosAsignaturas}
          />
        )}
      </SeccionFicha>
      <SeccionFicha id="horario">
        <HorarioTentativo
          convocatoria={convocatoria}
          dedicacion={dedicacion}
          turnosPropuestos={asignaturas === null ? null : cursos.map(({ turno }) => turno).filter(Boolean)}
          onConsultar={solicitar}
          onGuardar={onGuardarSeccion}
          onCambios={onCambiosHorario}
        />
      </SeccionFicha>
    </>
  )
}

function ConsultaRecibida({ convocatoria, numero }) {
  const [ficha, setFicha] = useState(null)
  const [errorCarga, setErrorCarga] = useState('')
  const [intento, setIntento] = useState(0)
  const ruta = `/api/disponibilidad/${convocatoria.id}/recibida/${numero}/`

  useEffect(() => {
    const control = new AbortController()
    solicitar(ruta, { signal: control.signal })
      .then((datos) => {
        if (!control.signal.aborted) setFicha(datos)
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setErrorCarga(error.message)
      })
    return () => control.abort()
  }, [ruta, intento])

  return (
    <FichaRecibida
      ficha={ficha}
      campos={campos}
      errorCarga={errorCarga}
      onReintentar={() => {
        setErrorCarga('')
        setIntento((actual) => actual + 1)
      }}
    />
  )
}

function Ficha({ convocatoria, convocatorias, onRecopilacion, csrfToken, onCerrar, cerrando, mensajeSesion }) {
  const [datos, setDatos] = useState(null)
  const [identidad, setIdentidad] = useState(null)
  const [docente, setDocente] = useState(null)
  const [enviada, setEnviada] = useState(null)
  const [verRecibida, setVerRecibida] = useState(() => new URLSearchParams(window.location.search).get('vista') === 'recibida')
  const [mensaje, setMensaje] = useState('')
  const [mensajeEnvio, setMensajeEnvio] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [guardadosPendientes, setGuardadosPendientes] = useState(0)
  const [cambiosGuardados, setCambiosGuardados] = useState(0)
  const [resultadoRevision, setResultadoRevision] = useState(null)
  const [intentoRevision, setIntentoRevision] = useState(0)
  const [hayCambiosAsignaturas, setHayCambiosAsignaturas] = useState(false)
  const [hayCambiosHorario, setHayCambiosHorario] = useState(false)
  const [hayCambiosCarga, setHayCambiosCarga] = useState(false)
  const [enviando, setEnviando] = useState(false)
  const [preparando, setPreparando] = useState(false)
  const [destino, setDestino] = useState(() => {
    const paso = new URLSearchParams(window.location.search).get('paso')
    if (paso === 'alternativas') return { paso: 'horario' }
    return etapasFicha.some(({ id }) => id === paso) ? { paso } : null
  })

  const rutaBase = `/api/disponibilidad/${convocatoria.id}`
  const rutaBorrador = `${rutaBase}/borrador/`
  const rutaEnvio = `${rutaBase}/envio/`
  const rutaRevision = `${rutaBase}/revision/`
  const abierta = convocatoria.estado === 'ABIERTA'
  const ocupado = guardando || guardadosPendientes > 0 || enviando || preparando
  const viendoRecibida = Boolean(enviada && (!identidad || verRecibida))
  const formularioVisible = datos !== null && !viendoRecibida
  const base = datosGenerales(identidad ?? docente)
  const hayCambiosSinGuardar = (identidad !== null || !enviada) && datos !== null && campos.some(
    ({ nombre }) => datos[nombre] !== base[nombre],
  )
  const seccionesPendientes = [
    hayCambiosSinGuardar && 'datos', hayCambiosAsignaturas && 'asignaturas', hayCambiosHorario && 'horario',
    hayCambiosCarga && 'carga',
  ].filter(Boolean)
  const aplicaCarga = ['TC', 'DE'].includes(identidad?.dedicacion)
  const marcaRevision = identidad ? `${identidad.numero}-${identidad.actualizada_en}-${cambiosGuardados}-${intentoRevision}` : null
  const revisionActual = resultadoRevision?.marca === marcaRevision ? resultadoRevision : null
  const resumen = revisionActual?.resumen ?? null
  const observaciones = resumen?.borrador && resumen.borrador.numero === identidad?.numero ? resumen.observaciones : []

  useEffect(() => {
    const control = new AbortController()
    const opciones = { signal: control.signal }
    const url = new URL(window.location.href)
    url.searchParams.set('recopilacion', convocatoria.id)
    window.history.replaceState(window.history.state, '', url)

    Promise.all([solicitar(rutaBorrador, opciones), solicitar(rutaEnvio, opciones)])
      .then(([ficha, envio]) => {
        setDatos(datosGenerales(ficha.borrador ?? ficha.docente))
        setDocente(ficha.docente)
        setIdentidad(ficha.borrador)
        setEnviada(envio.enviada)
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setMensaje(error.message)
      })
    return () => control.abort()
  }, [rutaBorrador, rutaEnvio, convocatoria.id])

  useEffect(() => {
    if (!marcaRevision) return
    const control = new AbortController()
    solicitar(rutaRevision, { signal: control.signal })
      .then((datos) => {
        if (control.signal.aborted) return
        setResultadoRevision({ marca: marcaRevision, resumen: datos })
        setIdentidad((actual) => {
          const fecha = datos.borrador?.actualizada_en
          if (!actual || actual.numero !== datos.borrador?.numero || !fecha || actual.actualizada_en >= fecha) return actual
          return { ...actual, actualizada_en: fecha }
        })
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setResultadoRevision({ marca: marcaRevision, error: error.message })
      })
    return () => control.abort()
  }, [rutaRevision, marcaRevision])

  useLayoutEffect(() => {
    if (!formularioVisible || !destino) return
    const titulo = document.getElementById(`ficha-seccion-${destino.paso}`)
    titulo?.focus({ preventScroll: true })
    titulo?.scrollIntoView({ block: 'start' })
  }, [destino, formularioVisible])

  function irASeccion(paso) {
    const url = new URL(window.location.href)
    url.searchParams.set('paso', paso)
    url.searchParams.set('recopilacion', convocatoria.id)
    url.searchParams.delete('vista')
    window.history.replaceState(window.history.state, '', url)
    setDestino({ paso })
    setVerRecibida(false)
  }

  function mostrarRecibida() {
    const url = new URL(window.location.href)
    url.searchParams.set('vista', 'recibida')
    window.history.replaceState(window.history.state, '', url)
    setVerRecibida(true)
  }

  async function guardarSeccion(ruta, metodo, valores) {
    setGuardadosPendientes((cantidad) => cantidad + 1)
    try {
      const respuesta = await enviarJson(ruta, metodo, csrfToken, valores)
      setMensajeEnvio('')
      try {
        const { borrador } = await solicitar(rutaBorrador)
        setIdentidad((actual) => actual && borrador?.numero === actual.numero
          && (!actual.actualizada_en || borrador.actualizada_en > actual.actualizada_en)
          ? { ...actual, actualizada_en: borrador.actualizada_en, tiene_carga_no_lectiva: borrador.tiene_carga_no_lectiva } : actual)
      } catch {
        setCambiosGuardados((cantidad) => cantidad + 1)
      }
      return respuesta
    } finally {
      setGuardadosPendientes((cantidad) => cantidad - 1)
    }
  }

  async function guardar(evento) {
    evento.preventDefault()
    const dejaDeAplicar = aplicaCarga && !['TC', 'DE'].includes(datos.dedicacion)
    if (dejaDeAplicar && (identidad.tiene_carga_no_lectiva || hayCambiosCarga)) {
      const aviso = 'La carga no lectiva se ocultará al guardar este régimen. Los datos ya guardados se recuperan al volver a TC o DE.'
      const pendiente = hayCambiosCarga ? ' Los cambios sin guardar de esa sección se descartarán.' : ''
      if (!window.confirm(`${aviso}${pendiente} ¿Confirmas el cambio?`)) return
    }
    setGuardando(true)
    setMensaje('')
    setMensajeEnvio('')
    try {
      const { borrador } = await enviarJson(rutaBorrador, 'PUT', csrfToken, datos)
      setDatos(datosGenerales(borrador))
      setIdentidad(borrador)
      if (dejaDeAplicar) setHayCambiosCarga(false)
      setMensaje(`Borrador guardado. Revisión ${borrador.numero}.`)
    } catch (error) {
      setMensaje(error.message)
    } finally {
      setGuardando(false)
    }
  }

  async function enviarFicha(numero) {
    setEnviando(true)
    setMensajeEnvio('')
    try {
      const respuesta = await enviarJson(rutaEnvio, 'POST', csrfToken, { numero })
      setEnviada(respuesta.enviada)
      setIdentidad(null)
      mostrarRecibida()
      requestAnimationFrame(() => document.getElementById('ficha-recibida')?.focus())
    } catch (error) {
      setMensajeEnvio(error.message)
    } finally {
      setEnviando(false)
    }
  }

  async function prepararRevision() {
    setPreparando(true)
    setMensajeEnvio('')
    try {
      const { borrador } = await enviarJson(`${rutaBase}/nueva-revision/`, 'POST', csrfToken, {})
      setDatos(datosGenerales(borrador))
      setIdentidad(borrador)
      setMensaje(`Borrador de la revisión ${borrador.numero} listo para editar.`)
      irASeccion('datos')
    } catch (error) {
      setMensajeEnvio(error.message)
    } finally {
      setPreparando(false)
    }
  }

  return (
    <DocenteLayout
      convocatoria={convocatoria}
      convocatorias={convocatorias}
      onRecopilacion={onRecopilacion}
      onSeccion={irASeccion}
      fichaCargada={datos !== null}
      mostrarCarga={aplicaCarga}
      revision={identidad}
      enviada={enviada}
      recibidaVisible={viendoRecibida}
      seccionesPendientes={seccionesPendientes}
      observaciones={observaciones}
      guardando={guardando || guardadosPendientes > 0}
      ocupado={ocupado}
      onCerrar={onCerrar}
      cerrando={cerrando}
      mensajeSesion={mensajeSesion}
    >
      {datos === null ? (
        <div className="docente-card" role="status">{mensaje || 'Cargando ficha…'}</div>
      ) : (
        <>
          {enviada && (
            <section className="docente-receipt" aria-label="Última ficha recibida">
              <div>
                <strong id="ficha-recibida" tabIndex={-1}>Ficha recibida · Revisión {enviada.numero}</strong>
                <p>{new Date(enviada.enviada_en).toLocaleString('es-PE', { timeZone: 'America/Lima' })} (Lima)</p>
              </div>
              <div className="docente-receipt-actions">
                {identidad && (
                  <button type="button" onClick={viendoRecibida ? () => irASeccion(destino?.paso ?? 'datos') : mostrarRecibida} disabled={ocupado}>
                    {viendoRecibida ? 'Volver al borrador' : 'Ver ficha recibida'}
                  </button>
                )}
                {abierta && !identidad && (
                  <button type="button" onClick={prepararRevision} disabled={preparando}>
                    {preparando ? 'Preparando…' : 'Preparar nueva revisión'}
                  </button>
                )}
              </div>
            </section>
          )}
          {!identidad && enviada && mensajeEnvio && <p className="docente-notice" role="alert">{mensajeEnvio}</p>}
          {viendoRecibida && (
            <ConsultaRecibida key={enviada.numero} convocatoria={convocatoria} numero={enviada.numero} />
          )}

          <div className="docente-formulario" hidden={viendoRecibida}>
            {(identidad || !enviada) && (
              <SeccionFicha id="datos">
                <form onSubmit={guardar}>
                  <p className="docente-form-note">Puedes guardar el borrador aunque queden campos por completar.</p>
                  <fieldset disabled={!abierta || ocupado}>
                    <div className="docente-card">
                      <h3>Información académica</h3>
                      <div className="docente-field-grid">
                        <label className="docente-field-wide">Apellidos y nombres
                          <input value={(identidad ?? docente)?.nombres ?? ''} readOnly />
                        </label>
                        <label>Código docente
                          <input value={(identidad ?? docente)?.codigo_docente ?? ''} readOnly />
                        </label>
                        {campos.filter(({ grupo }) => grupo === 'Información académica').map(
                          ({ nombre, etiqueta, limite, tipo, min, max, step, opciones }) => (
                            <label key={nombre} htmlFor={`docente-${nombre}`}>{etiqueta}
                              {opciones ? (
                                <select id={`docente-${nombre}`} value={datos[nombre]} onChange={(evento) => setDatos({ ...datos, [nombre]: evento.target.value })}>
                                  <option value="">Selecciona un régimen</option>
                                  {datos[nombre] && !opciones.some(({ valor }) => valor === datos[nombre]) && (
                                    <option value={datos[nombre]}>{datos[nombre]} (valor registrado)</option>
                                  )}
                                  {opciones.map(({ valor, etiqueta }) => <option key={valor} value={valor}>{etiqueta}</option>)}
                                </select>
                              ) : (
                                <input id={`docente-${nombre}`} type={tipo ?? 'text'} value={datos[nombre]} maxLength={limite} min={min} max={max} step={step}
                                  inputMode={nombre === 'horas_dedicacion' ? 'numeric' : undefined}
                                  aria-describedby={nombre === 'horas_dedicacion' ? 'docente-horas-enteras' : undefined}
                                  onChange={(evento) => setDatos({ ...datos, [nombre]: evento.target.value })}
                                />
                              )}
                              {nombre === 'horas_dedicacion' && <span className="docente-field-help" id="docente-horas-enteras">Ingresa las horas en números enteros.</span>}
                            </label>
                          ),
                        )}
                      </div>
                      <p className="docente-field-help">DE: dedicación exclusiva · TC: tiempo completo · TP: tiempo parcial.</p>
                    </div>
                    <div className="docente-card">
                      <h3>Información de contacto</h3>
                      <div className="docente-field-grid">
                        {campos.filter(({ grupo }) => grupo === 'Información de contacto').map(({ nombre, etiqueta, tipo, limite }) => (
                          <label key={nombre} htmlFor={`docente-${nombre}`}>{etiqueta}
                            <input id={`docente-${nombre}`} type={tipo} value={datos[nombre]} maxLength={limite} onChange={(evento) => setDatos({ ...datos, [nombre]: evento.target.value })} />
                          </label>
                        ))}
                      </div>
                      {datos.contacto && <p className="docente-field-help">Contacto anterior conservado: {datos.contacto}</p>}
                    </div>
                    <div className="docente-save-actions">
                      <button className="docente-primary" type="submit">{guardando ? 'Guardando…' : 'Guardar borrador'}</button>
                      <p role="status">{mensaje}</p>
                    </div>
                  </fieldset>
                </form>
              </SeccionFicha>
            )}

            {identidad && (
              <>
                <div className="docente-formulario" inert={enviando}>
                  <AsignaturasYHorario
                    key={identidad.numero}
                    convocatoria={convocatoria}
                    dedicacion={identidad.dedicacion}
                    onGuardarSeccion={guardarSeccion}
                    onCambiosAsignaturas={setHayCambiosAsignaturas}
                    onCambiosHorario={setHayCambiosHorario}
                  />
                  {aplicaCarga && <SeccionFicha id="carga">
                    <CargaNoLectiva key={identidad.numero} convocatoria={convocatoria} onConsultar={solicitar} onGuardar={guardarSeccion} onCambios={setHayCambiosCarga} />
                  </SeccionFicha>}
                  {abierta && !aplicaCarga && identidad.dedicacion !== 'TP' && (
                    <div className="docente-notice docente-carga-aviso">
                      <p>Para ver la carga no lectiva, selecciona Tiempo completo (TC) o Dedicación exclusiva (DE) y guarda el borrador.</p>
                      <button type="button" onClick={() => irASeccion('datos')} disabled={ocupado}>Ir a Datos del docente</button>
                    </div>
                  )}
                </div>
                <SeccionFicha id="revision">
                  <RevisionEnvio
                    resumen={resumen}
                    errorCarga={revisionActual?.error}
                    campos={campos}
                    numeroRevision={identidad.numero}
                    seccionesPendientes={seccionesPendientes}
                    ocupado={ocupado}
                    enviando={enviando}
                    mensajeEnvio={mensajeEnvio}
                    onEtapa={irASeccion}
                    onEnviar={enviarFicha}
                    onActualizar={() => {
                      setMensajeEnvio('')
                      setIntentoRevision((actual) => actual + 1)
                    }}
                  />
                </SeccionFicha>
              </>
            )}
            {!identidad && !enviada && abierta && (
              <p className="docente-notice">Guarda tus datos para habilitar las demás secciones de la ficha.</p>
            )}
          </div>
        </>
      )}
    </DocenteLayout>
  )
}

function DetallePropuesta({ propuestaId, csrfToken }) {
  const [propuesta, setPropuesta] = useState(null)
  const [mensaje, setMensaje] = useState('')
  const [guardando, setGuardando] = useState(false)
  const ruta = `/api/programacion/propuestas/${propuestaId}/`
  const versionElegida =
    propuesta && !propuesta.es_version_trabajo ? String(propuesta.version) : ''

  useEffect(() => {
    const control = new AbortController()

    solicitar(ruta, { signal: control.signal, cache: 'no-store' })
      .then(setPropuesta)
      .catch((error) => {
        if (error.name !== 'AbortError') setMensaje(error.message)
      })

    return () => control.abort()
  }, [ruta])

  async function actualizarHorario(numero = versionElegida) {
    const rutaConsulta = numero ? `${ruta}?version=${numero}` : ruta
    const actual = await solicitar(rutaConsulta, { cache: 'no-store' })
    setPropuesta(actual)
  }

  async function verVersion(numero) {
    setGuardando(true)
    setMensaje('')

    try {
      await actualizarHorario(numero)
    } catch (error) {
      setMensaje(error.message)
    } finally {
      setGuardando(false)
    }
  }

  async function cambiarSalon(evento, asignacionId) {
    evento.preventDefault()
    if (guardando) return

    const formulario = new FormData(evento.currentTarget)
    const franjaId = Number(formulario.get('franja_id'))
    if (!franjaId) return

    setGuardando(true)
    setMensaje('')

    let ajuste
    try {
      ajuste = await enviarJson(`${ruta}ajustes/salon/`, 'POST', csrfToken, {
        version_base_id: propuesta.version_id,
        asignacion_id: asignacionId,
        franja_id: franjaId,
      })
      await actualizarHorario()
      setMensaje(`Cambio guardado en la versión ${ajuste.version}.`)
    } catch (error) {
      setMensaje(ajuste
        ? `La versión ${ajuste.version} se guardó. Pulsa Actualizar horario para verla.`
        : error.message)
    } finally {
      setGuardando(false)
    }
  }

  if (!propuesta) return <p role="status">{mensaje || 'Cargando horario…'}</p>

  return (
    <section>
      <h4>Horario propuesto · Versión {propuesta.version}</h4>
      <label>
        Versión del horario{' '}
        <select
          value={versionElegida}
          disabled={guardando}
          onChange={(evento) => verVersion(evento.target.value)}
        >
          <option value="">Versión de trabajo</option>
          {propuesta.versiones?.map(({ numero }) => (
            <option key={numero} value={numero}>
              Versión {numero}
            </option>
          ))}
        </select>
      </label>{' '}
      <button
        type="button"
        disabled={guardando}
        onClick={() => verVersion(versionElegida)}
      >
        Actualizar horario
      </button>
      {!propuesta.es_version_trabajo && (
        <p>Versión histórica · Solo lectura</p>
      )}
      
      <p role="status">{mensaje}</p>

      <table>
        <thead>
          <tr>
            <th scope="col">Asignatura</th>
            <th scope="col">Docente</th>
            <th scope="col">Grupo</th>
            <th scope="col">Día</th>
            <th scope="col">Horario</th>
            <th scope="col">Salón</th>
            {propuesta.puede_ajustar && <th scope="col">Ajuste</th>}
          </tr>
        </thead>
        <tbody>
          {propuesta.sesiones.map((sesion) => (
            <tr key={sesion.id}>
              <td>{sesion.asignatura}</td>
              <td>{sesion.docente}</td>
              <td>{sesion.grupo}</td>
              <td>{diasSemana[sesion.dia - 1]}</td>
              <td>{sesion.inicio} a {sesion.fin}</td>
              <td>{sesion.salon}</td>
              {propuesta.puede_ajustar && (
                <td>
                  {sesion.salones_alternativos.length === 0 ? (
                    'Sin otro salón disponible'
                  ) : (
                    <form onSubmit={(evento) => cambiarSalon(evento, sesion.id)}>
                      <label>
                        Nuevo salón{' '}
                        <select name="franja_id" defaultValue="" required disabled={guardando}>
                          <option value="">Selecciona un salón</option>
                          {sesion.salones_alternativos.map(({ franja_id, salon }) => (
                            <option key={franja_id} value={franja_id}>{salon}</option>
                          ))}
                        </select>
                      </label>{' '}
                      <button type="submit" disabled={guardando}>Cambiar salón</button>
                    </form>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>

      {propuesta.pendientes.length > 0 && (
        <p>Ofertas pendientes en esta versión: {propuesta.pendientes.join(', ')}</p>
      )}
    </section>
  )
}

function GeneracionHorario({ conjuntos, csrfToken, ultimaEjecucionId, recopilacionId }) {
  const [seleccion, setSeleccion] = useState('')
  const [ejecucion, setEjecucion] = useState(null)
  const [clave, setClave] = useState('')
  const [solicitando, setSolicitando] = useState(false)
  const [mensaje, setMensaje] = useState('')
  const [restaurando, setRestaurando] = useState(Boolean(ultimaEjecucionId))
  const claveHistorial = `fcc.propuestaHistorial.${recopilacionId}`
  const [historial, setHistorial] = useState(null)
  const [errorHistorial, setErrorHistorial] = useState('')
  const [propuestaElegida, setPropuestaElegida] = useState(
    () => sessionStorage.getItem(claveHistorial) ?? '',)
  const conjuntoId = seleccion || String(conjuntos[0]?.id ?? '')
  const ejecucionId = ejecucion?.id
  const enProceso =
    ejecucion?.estado === 'EN_COLA' || ejecucion?.estado === 'EJECUTANDO'
  
  
    useEffect(() => {
    if (!ultimaEjecucionId) return

    const control = new AbortController()

    solicitar(`/api/programacion/ejecuciones/${ultimaEjecucionId}/`, {
      signal: control.signal,
      cache: 'no-store',
    })
      .then((actual) => {
        setEjecucion(actual)
        setSeleccion(String(actual.conjunto_id))
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setMensaje(error.message)
      })
      .finally(() => {
        if (!control.signal.aborted) setRestaurando(false)
      })

    return () => control.abort()
  }, [ultimaEjecucionId])

  useEffect(() => {
    if (!ejecucionId || !enProceso) return

    const control = new AbortController()
    let temporizador

    async function consultar() {
      try {
        const actual = await solicitar(`/api/programacion/ejecuciones/${ejecucionId}/`, {
          signal: control.signal,
          cache: 'no-store',
        })
        setEjecucion(actual)
        setMensaje('')
      } catch (error) {
        if (error.name !== 'AbortError') setMensaje(error.message)
      } finally {
        if (!control.signal.aborted) {
          temporizador = setTimeout(consultar, 1500)
        }
      }
    }

    temporizador = setTimeout(consultar, 1500)

    return () => {
      control.abort()
      clearTimeout(temporizador)
    }
  }, [ejecucionId, enProceso])

  const propuestaRecienteId = ejecucion?.propuesta_id

  useEffect(() => {
    const control = new AbortController()

    solicitar(`/api/programacion/recopilaciones/${recopilacionId}/propuestas/`, {
      signal: control.signal,
      cache: 'no-store',
    })
      .then(({ propuestas }) => {
        setHistorial(propuestas)
        setErrorHistorial('')
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setErrorHistorial(error.message)
      })

    return () => control.abort()
  }, [recopilacionId, propuestaRecienteId])

  const propuestaDelHistorial = historial?.find(
    ({ id }) => String(id) === propuestaElegida,
  )
  const propuestaVisibleId = propuestaElegida && historial === null && !errorHistorial
    ? null
    : (propuestaDelHistorial?.id ?? propuestaRecienteId)

  function seleccionarPropuesta(id) {
    setPropuestaElegida(id)
    if (id) {
      sessionStorage.setItem(claveHistorial, id)
    } else {
      sessionStorage.removeItem(claveHistorial)
    }
  }
  async function generar(evento) {
    evento.preventDefault()
    if (!conjuntoId || solicitando || enProceso) return

    const claveSolicitud = clave || crypto.randomUUID()
    setClave(claveSolicitud)
    setSolicitando(true)
    setMensaje('')

    try {
      const respuesta = await enviarJson(
        '/api/programacion/ejecuciones/',
        'POST',
        csrfToken,
        {
          conjunto_id: Number(conjuntoId),
          clave_solicitud: claveSolicitud,
        },
      )
      setEjecucion(respuesta)
      seleccionarPropuesta('')
      setClave('')
    } catch (error) {
      setMensaje(error.message)
    } finally {
      setSolicitando(false)
    }
  }

  return (
    <section>
      <h3>Generación de horario</h3>

      {conjuntos.length === 0 ? (
        <p>Esta recopilación aún no tiene conjuntos congelados.</p>
      ) : (
        <form onSubmit={generar}>
          <fieldset disabled={restaurando || solicitando || enProceso}>
            <label>
              Conjunto de insumos{' '}
              <select
                value={conjuntoId}
                onChange={(evento) => {
                  setSeleccion(evento.target.value)
                  setClave('')
                  setEjecucion(null)
                  setMensaje('')
                }}
              >
                {conjuntos.map(({ id, numero }) => (
                  <option key={id} value={id}>Conjunto {numero}</option>
                ))}
              </select>
            </label>{' '}
            <button type="submit">
              {solicitando ? 'Solicitando…' : 'Generar horario'}
            </button>
          </fieldset>
        </form>
      )}

      {ejecucion && (
        <div role="status">
          <p>
            Ejecución {ejecucion.id} · <strong>{ejecucion.estado}</strong>
            {ejecucion.resultado && ` · ${ejecucion.resultado}`}
          </p>
          {ejecucion.propuesta_id && <p>Propuesta guardada: {ejecucion.propuesta_id}</p>}
          {ejecucion.pendientes.length > 0 && (
            <p>Ofertas pendientes: {ejecucion.pendientes.join(', ')}</p>
          )}
        </div>
       )}
            <h4>Historial de propuestas</h4>
      {errorHistorial && <p role="status">{errorHistorial}</p>}
      {historial?.length === 0 && <p>Aún no tienes propuestas guardadas.</p>}

      {historial?.length > 0 && (
        <label>
          Abrir propuesta{' '}
          <select
            value={propuestaDelHistorial ? propuestaElegida : ''}
            onChange={(evento) => seleccionarPropuesta(evento.target.value)}
          >
            <option value="">Propuesta de la última ejecución</option>
            {historial.map(({ id, conjunto_numero, creada_en }) => (
              <option key={id} value={id}>
                Propuesta {id} · Conjunto {conjunto_numero} ·{' '}
                {new Date(creada_en).toLocaleString('es-PE')}
              </option>
            ))}
          </select>
        </label>
      )}

      {propuestaVisibleId && (
        <DetallePropuesta
          key={propuestaVisibleId}
          propuestaId={propuestaVisibleId}
          csrfToken={csrfToken}
        />
      )}
      


      {mensaje && <p role="status">{mensaje}</p>}
    </section>
  )
}

function SeguimientoGestion({ recopilaciones, puedeCambiarEstado, csrfToken, onCerrar, cerrando, mensajeSesion, onCrearRecopilacion }) {
  const [seleccion, setSeleccion] = useState(
    () => sessionStorage.getItem('fcc.recopilacionSeguimiento') ?? '',
  )
  const [datos, setDatos] = useState(null)
  const [mensaje, setMensaje] = useState('')
  const recopilacionId = String(
    (recopilaciones.find(({ id }) => String(id) === seleccion) ?? recopilaciones[0])?.id ?? '',
  )
  const [cambiando, setCambiando] = useState(false)
  const [motivo, setMotivo] = useState('')
  const [mensajeEstado, setMensajeEstado] = useState('')
  const [historial, setHistorial] = useState(null)
  const [errorHistorial, setErrorHistorial] = useState('')
  const [intentoSeguimiento, setIntentoSeguimiento] = useState(0)
  const [vista, setVista] = useState(() => recopilaciones.length === 0 ? 'preparacion' : 'seguimiento')
  const [preparando, setPreparando] = useState(false)

  useEffect(() => {
    if (!recopilacionId) return

    const control = new AbortController()
    solicitar(`/api/gestion/recopilaciones/${recopilacionId}/seguimiento/`, {
      signal: control.signal,
      cache:'no-store'
    })
      .then(setDatos)
      .catch((error) => {
        if (error.name !== 'AbortError') setMensaje(error.message)
      })

    solicitar(`/api/gestion/recopilaciones/${recopilacionId}/historial/`, {
      signal: control.signal,
      cache: 'no-store',
    })
      .then(({ eventos }) => setHistorial(eventos))
      .catch((error) => {
        if (error.name !== 'AbortError') setErrorHistorial(error.message)
      })

    return () => control.abort()
  }, [recopilacionId, intentoSeguimiento])

  function cambiarRecopilacion(evento) {
    setVista('seguimiento')
    setDatos(null)
    setMensaje('')
    setMotivo('')
    setMensajeEstado('')
    setHistorial(null)
    setErrorHistorial('')
    setSeleccion(evento.target.value)
    sessionStorage.setItem('fcc.recopilacionSeguimiento', evento.target.value)
  }

  function actualizarSeguimiento() {
    setDatos(null)
    setMensaje('')
    setHistorial(null)
    setErrorHistorial('')
    setIntentoSeguimiento((actual) => actual + 1)
  }

  function incorporarRecopilacion(nueva) {
    onCrearRecopilacion(nueva)
    setSeleccion(String(nueva.id))
    sessionStorage.setItem('fcc.recopilacionSeguimiento', String(nueva.id))
    actualizarSeguimiento()
    setVista('preparacion')
  }

  const accionActual = {
    PREPARACION: { codigo: 'ABRIR', texto: 'Abrir recopilación' },
    ABIERTA: { codigo: 'CERRAR', texto: 'Cerrar recopilación' },
    CERRADA: { codigo: 'REABRIR', texto: 'Reabrir recopilación' },
  }[datos?.estado]

  async function cambiarEstado(evento) {
    evento.preventDefault()
    if (!accionActual || cambiando) return

    setCambiando(true)
    setMensajeEstado('')

    try {
      const respuesta = await enviarJson(
        `/api/gestion/recopilaciones/${recopilacionId}/estado/`,
        'POST',
        csrfToken,
        { accion: accionActual.codigo, motivo: motivo.trim() },
      )
      setDatos((actuales) => ({ ...actuales, estado: respuesta.estado }))
      setMotivo('')
      setMensajeEstado('Estado actualizado.')
      setHistorial(null)
      setErrorHistorial('')
      setIntentoSeguimiento((actual) => actual + 1)
    } catch (error) {
      setMensajeEstado(error.message)
    } finally {
      setCambiando(false)
    }
  }

  const vistaActual = vista === 'programacion' && !datos?.puede_generar ? 'seguimiento' : vista
  const descripcionEstado = {
    PREPARACION: 'La recopilación está en preparación. Puedes abrirla para recibir fichas docentes.',
    ABIERTA: 'Los docentes convocados pueden guardar y enviar sus fichas. El cierre bloquea sus modificaciones.',
    CERRADA: 'La edición docente está cerrada. Las fichas enviadas siguen disponibles para consulta.',
  }[datos?.estado]
  const etiquetaEstado = {
    PREPARACION: 'En preparación', ABIERTA: 'Abierta', CERRADA: 'Cerrada',
  }[datos?.estado]

  return (
    <ResponsableLayout
      vista={vistaActual}
      onVista={setVista}
      puedeProgramar={datos?.puede_generar}
      periodo={datos?.periodo}
      onCerrar={onCerrar}
      cerrando={cerrando}
      ocupado={cambiando || preparando}
      mensajeSesion={mensajeSesion}
      controles={recopilaciones.length > 0 && (
        <>
          <div className="gestion-periodo">
            <label htmlFor="gestion-periodo">Periodo</label>
            <select id="gestion-periodo" value={recopilacionId} onChange={cambiarRecopilacion} disabled={cambiando || preparando}>
              {recopilaciones.map(({ id, periodo }) => <option key={id} value={id}>{periodo}</option>)}
            </select>
          </div>
          {datos && <span className={`gestion-badge ${datos.estado === 'ABIERTA' ? 'gestion-badge-open' : ''}`}>{etiquetaEstado}</span>}
          <button className="gestion-icon-button" type="button" onClick={actualizarSeguimiento} disabled={cambiando || preparando} aria-label="Actualizar seguimiento" title="Actualizar seguimiento">
            <RefreshCw size={18} aria-hidden="true" />
          </button>
        </>
      )}
    >
      {recopilaciones.length > 0 && (
        <div hidden={vistaActual !== 'seguimiento'}>
          <ConsultaFichasResponsable key={recopilacionId} recopilacionId={recopilacionId} datos={datos} campos={campos} onConsultar={solicitar}>
            {datos && (
              <details className="gestion-card gestion-estado">
                <summary>Estado de la recopilación</summary>
                <div className="gestion-state-row">
                  <div className="gestion-state-copy"><p>{descripcionEstado}</p></div>
                  {puedeCambiarEstado && accionActual && (
                    <form className="gestion-state-form" onSubmit={cambiarEstado}>
                      <fieldset disabled={cambiando || preparando}>
                        {accionActual.codigo === 'REABRIR' && (
                          <label>Motivo de reapertura
                            <textarea required value={motivo} onChange={(evento) => setMotivo(evento.target.value)} />
                          </label>
                        )}
                        <button className="gestion-primary" type="submit" disabled={accionActual.codigo === 'REABRIR' && !motivo.trim()}>
                          {cambiando ? 'Guardando…' : accionActual.texto}
                        </button>
                      </fieldset>
                      <p role="status">{mensajeEstado}</p>
                    </form>
                  )}
                </div>
              </details>
            )}
          </ConsultaFichasResponsable>
        </div>
      )}
      {recopilaciones.length === 0 ? (
        vista !== 'preparacion' && <p className="gestion-notice">Aún no hay recopilaciones registradas.</p>
      ) : datos === null ? (
        <div className={`gestion-notice ${mensaje ? 'gestion-error' : ''}`} role={mensaje ? 'alert' : 'status'}>
          <p>{mensaje || 'Cargando seguimiento…'}</p>
          {mensaje && <button type="button" onClick={actualizarSeguimiento}>Reintentar consulta</button>}
        </div>
      ) : (
        <>
          <div hidden={vistaActual !== 'historial'}>
            <HistorialRecopilacion eventos={historial} error={errorHistorial} onActualizar={actualizarSeguimiento} />
          </div>
          {datos.puede_generar && (
            <div className="gestion-card gestion-programacion" hidden={vistaActual !== 'programacion'}>
              <GeneracionHorario
                key={recopilacionId}
                recopilacionId={recopilacionId}
                conjuntos={datos.conjuntos_congelados}
                csrfToken={csrfToken}
                ultimaEjecucionId={datos.ultima_ejecucion_id}
              />
            </div>
          )}
        </>
      )}
      <div hidden={vistaActual !== 'preparacion'}>
        <PreparacionResponsable recopilacionId={recopilacionId} puedePreparar={puedeCambiarEstado}
          ocupado={preparando || cambiando} onOcupado={setPreparando} onConsultar={solicitar}
          onEnviar={(rutaPreparacion, metodo, datosPreparacion) => enviarJson(rutaPreparacion, metodo, csrfToken, datosPreparacion)}
          onCrear={incorporarRecopilacion} onActualizar={actualizarSeguimiento} />
      </div>
    </ResponsableLayout>
  )
}

export default function App() {
  const [sesion, setSesion] = useState(null)
  const [intentoSesion, setIntentoSesion] = useState(0)
  const [ruta, setRuta] = useState(() => window.location.pathname)
  const [seleccion, setSeleccion] = useState(
    () => new URLSearchParams(window.location.search).get('recopilacion') ?? '',
  )
  const [mensaje, setMensaje] = useState('')
  const [ingresando, setIngresando] = useState(false)
  const [cerrandoSesion, setCerrandoSesion] = useState(false)

  useEffect(() => {
    const actualizarRuta = () => setRuta(window.location.pathname)
    window.addEventListener('popstate', actualizarRuta)
    return () => window.removeEventListener('popstate', actualizarRuta)
  }, [])

  useEffect(() => {
    const control = new AbortController()

    solicitar('/api/sesion/', { signal: control.signal })
      .then(setSesion)
      .catch((error) => {
        if (error.name !== 'AbortError') setMensaje('No se pudo comprobar la sesión. Revisa tu conexión e inténtalo nuevamente.')
      })

    return () => control.abort()
  }, [intentoSesion])

  function abrirPortal() {
    const url = new URL(window.location.href)
    url.pathname = '/disponibilidad'
    url.hash = ''
    window.history.pushState(window.history.state, '', url)
    setRuta(url.pathname)
    setMensaje('')
  }

  async function ingresar(evento) {
    evento.preventDefault()
    const formulario = new FormData(evento.currentTarget)
    setIngresando(true)
    setMensaje('')

    try {
      const resultado = await enviarJson('/api/sesion/', 'POST', sesion.csrfToken, {
        usuario: formulario.get('usuario'),
        clave: formulario.get('clave'),
      })
      setSesion(resultado)
      abrirPortal()
    } catch (error) {
      setMensaje(error instanceof TypeError || error instanceof SyntaxError
        ? 'No se pudo conectar con el sistema. Inténtalo nuevamente.'
        : error.message)
    } finally {
      setIngresando(false)
    }
  }
  async function cerrarSesion() {
    setCerrandoSesion(true)
    setMensaje('')
    try {
      const resultado = await enviarJson('/api/sesion/', 'DELETE', sesion.csrfToken, {})
      setSesion(resultado)
      setSeleccion('')
      window.history.replaceState(window.history.state, '', '/login')
      setRuta('/login')
    } catch {
      setMensaje('No se pudo cerrar la sesión. Inténtalo nuevamente.')
    } finally {
      setCerrandoSesion(false)
    }
  }

  const puedeGestionar = Array.isArray(sesion?.recopilaciones_gestion)
  const convocatorias = sesion?.convocatorias ?? []
  const convocatoria =
    convocatorias.find(({ id }) => String(id) === seleccion) ?? convocatorias[0]

  return (
    <SessionGate
      sesion={sesion}
      ruta={ruta}
      mensaje={mensaje}
      login={(
        <Login
          sesion={sesion}
          mensaje={mensaje}
          ingresando={ingresando}
          onIngresar={ingresar}
          onContinuar={abrirPortal}
          onReintentar={() => {
            setMensaje('')
            setIntentoSesion((actual) => actual + 1)
          }}
        />
      )}
    >
    <>
      {!convocatoria && !puedeGestionar && (
        <>
          <h1>Disponibilidad docente</h1>
          <button type="button" onClick={cerrarSesion} disabled={cerrandoSesion}>
            {cerrandoSesion ? 'Cerrando sesión…' : 'Cerrar sesión'}
          </button>
          {mensaje && <p role="alert">{mensaje}</p>}
          {!puedeGestionar && <p>No tienes convocatorias asignadas.</p>}
        </>
      )}
      {puedeGestionar && (
        <SeguimientoGestion
          recopilaciones={sesion.recopilaciones_gestion}
          puedeCambiarEstado={sesion.puede_cambiar_estado}
          csrfToken={sesion.csrfToken}
          onCerrar={cerrarSesion}
          cerrando={cerrandoSesion}
          mensajeSesion={mensaje}
          onCrearRecopilacion={(nueva) => setSesion((actual) => ({
            ...actual,
            recopilaciones_gestion: [...actual.recopilaciones_gestion, { id: nueva.id, periodo: nueva.periodo }],
          }))}
        />
      )}

      {convocatoria && (
        <Ficha
          key={convocatoria.id}
          convocatoria={convocatoria}
          convocatorias={convocatorias}
          csrfToken={sesion.csrfToken}
          onCerrar={cerrarSesion}
          cerrando={cerrandoSesion}
          mensajeSesion={mensaje}
          onRecopilacion={(id) => {
            const url = new URL(window.location.href)
            url.searchParams.set('recopilacion', id)
            url.searchParams.delete('paso')
            url.searchParams.delete('vista')
            window.history.replaceState(window.history.state, '', url)
            setSeleccion(id)
          }}
        />
      )}
    </>
    </SessionGate>
  )
}
