import { useEffect, useId, useState } from 'react'
import { Check } from 'lucide-react'
import './CargaNoLectiva.css'

const etiquetaTotal = {
  thi: 'THI · Total de horas de investigación',
  thga: 'THGA · Total de horas de gestión administrativa',
  thcnl: 'THCNL · Total de carga no lectiva',
}

const nombresGestion = {
  'Dirección de Escuela Profesional': 'Director de Escuela Profesional',
  'Coordinación de asignatura': 'Coordinador de asignatura',
  'Asesoría de tesis': 'Asesor de tesis',
  'Tutoría universitaria': 'Tutor universitario',
}

function sumarHoras(valores) {
  const horas = valores.filter((valor) => valor != null && valor !== '').map(Number)
  if (!horas.length || horas.some((valor) => !Number.isFinite(valor) || valor < 0 || valor > 9999.99)) return ''
  const centesimas = horas.reduce((suma, valor) => suma + Math.round(valor * 100), 0)
  return (centesimas / 100).toFixed(2)
}

function formatearHorasInvestigacion(horas) {
  return horas.replace(/\.00$/, '')
}

function TotalHoras({ etiqueta, horas }) {
  return <p className="carga-f03-declarado">{etiqueta} <output aria-label={etiqueta}>{horas ? `${horas} h` : '—'}</output></p>
}

function CabeceraApartado({ id, titulo, total, abierta, sinAsignacion, onAsignacion }) {
  return (
    <>
      <div className="carga-f03-cabecera">
        <h3 id={`carga-f03-${id}`}>{titulo}</h3>
        {total}
      </div>
      {abierta ? (
        <button className="carga-f03-sin-asignacion" type="button" aria-pressed={sinAsignacion}
          aria-label={`No tengo actividades asignadas en ${titulo}`} onClick={() => onAsignacion(id)}>
          {sinAsignacion && <Check size={16} aria-hidden="true" />}
          No tengo actividades asignadas
        </button>
      ) : sinAsignacion && <p className="carga-f03-sin-asignacion-texto">Sin actividades asignadas.</p>}
    </>
  )
}

function CampoCarga({ campo, valor, onChange, clase, obligatorio, ayuda }) {
  const props = { value: valor, onChange: (evento) => onChange(evento.target.value) }
  const horasFraccionarias = campo.enteras && valor !== '' && !Number.isInteger(Number(valor))
  return <label className={clase}>{campo.titulo}{campo.tipo === 'horas' ? ' (h)' : ''}
    {campo.opciones ? (
      <select {...props}>
        <option value="">Selecciona</option>
        {valor && !campo.opciones.includes(valor) && <option>{valor}</option>}
        {campo.opciones.map((opcion) => <option key={opcion}>{opcion}</option>)}
      </select>
    ) : campo.tipo === 'horas' ? (
      <input {...props} type="number" min="0" max={campo.enteras ? 9999 : 9999.99}
        step={campo.enteras ? 1 : 0.01} aria-invalid={horasFraccionarias || undefined} aria-required={obligatorio} />
    ) : <input {...props} type="text" />}
    {horasFraccionarias && <span className="carga-f03-error">Ingresa un número entero de horas.</span>}
    {ayuda && <span className="docente-field-help">{ayuda}</span>}
  </label>
}

function OpcionesCarga({ campo, nombre, valor, onChange, topes, tipo, puedeQuitar = true }) {
  return (
    <fieldset className="carga-f03-condicion">
      <legend>{campo.titulo}</legend>
      <div className={`carga-f03-opciones${topes ? ' carga-f03-roles' : ''}`}>
        {campo.opciones.map((opcion) => (
          <label key={opcion}>
            <input type="radio" name={nombre} value={opcion} checked={opcion === valor} onChange={() => onChange(opcion)} />
            {tipo === 'cerseu'
              ? `${opcion.toUpperCase()} HASTA ${topes[opcion]} h`
              : opcion + (topes ? ` hasta ${topes[opcion]} H.` : '')}
          </label>
        ))}
      </div>
      {topes && valor && puedeQuitar && <button type="button" className="carga-f03-quitar-rol" onClick={() => onChange('')}>Quitar selección</button>}
    </fieldset>
  )
}

function HorasCerseu({ horas, tope, onChange }) {
  const ayudaId = useId()
  const superaTope = tope != null && Number(horas) > tope
  const ayuda = tope == null ? 'Selecciona un rol para editar las horas.' : `Máximo ${tope} h para este rol.`
  return (
    <div>
      <label>Horas (h)
        <input type="number" value={horas} min="0" max={tope} step="0.01" disabled={tope == null}
          aria-invalid={superaTope || undefined} aria-describedby={ayudaId}
          onChange={(evento) => onChange(evento.target.value)} />
      </label>
      <p id={ayudaId} className={superaTope ? 'carga-f03-error' : 'docente-field-help'}>{ayuda}</p>
    </div>
  )
}

function ActividadConRol({ campos, actividad, numero, tipo, nombreRegistro, topes, onCambiar, onQuitar, children }) {
  const primera = numero === 1
  const Contenedor = primera ? 'div' : 'fieldset'
  const rol = ['Miembro A', 'Miembro B'].includes(actividad.rol) ? 'Miembro A o B' : actividad.rol
  const esCerseu = tipo === 'cerseu'
  const horas = actividad.horas ?? ''

  function campo(id) {
    return <CampoCarga campo={campos[id]} valor={actividad[id] ?? ''} onChange={(valor) => onCambiar(id, valor)} />
  }

  return (
    <Contenedor className={primera ? 'carga-f03-actividad-inicial' : 'carga-f03-actividad'}>
      {!primera && <legend>{nombreRegistro[0].toUpperCase() + nombreRegistro.slice(1)} {numero}</legend>}
      {campo('actividad')}
      <div className={children ? 'carga-f03-investigacion-columnas' : 'carga-f03-actividad-rol'}>
        <OpcionesCarga campo={campos.rol} nombre={`carga-${tipo}-rol-${numero}`} valor={rol} tipo={tipo}
          onChange={(valor) => onCambiar('rol', valor)} topes={topes} puedeQuitar={!esCerseu || horas === ''} />
        {children}
      </div>
      <div className="docente-field-grid carga-f03-actividad-campos">
        {esCerseu ? <HorasCerseu horas={horas} tope={topes[rol]} onChange={(valor) => onCambiar('horas', valor)} /> : campo('horas')}
        {campo('resolucion')}
      </div>
      {onQuitar && <button className="carga-f03-quitar" type="button" onClick={onQuitar}>Quitar {nombreRegistro} {numero}</button>}
    </Contenedor>
  )
}

function ApartadoConRol({ apartado, valores, abierta, total, sinAsignacion, onAsignacion, onCambiar }) {
  const { id, titulo, campos, condiciones = [], topes_horas } = apartado
  const tipo = id === 'INVESTIGACION' ? 'investigacion' : 'cerseu'
  const nombreRegistro = id === 'INVESTIGACION' ? 'investigación' : 'proyecto'
  const camposPorId = Object.fromEntries(campos.map((campo) => [campo.id, campo]))
  const registradas = valores[id]
  const filas = sinAsignacion ? [] : abierta && registradas.length === 0 ? [{}] : registradas
  const respuestasDistintas = condiciones.some(({ id: clave }) => !valores[clave]
    && new Set(registradas.map((fila) => fila[clave]).filter(Boolean)).size > 1)
  const preguntas = condiciones.length > 0 && <div className="carga-f03-condiciones">
    {condiciones.map((campo) => <OpcionesCarga key={campo.id} campo={campo}
      nombre={`carga-investigacion-${campo.id}`} valor={valores[campo.id]} onChange={(valor) => onCambiar(campo.id, valor)} />)}
    {respuestasDistintas && <p className="carga-f03-condiciones-aviso">Las investigaciones anteriores tienen respuestas distintas. Revisa las condiciones del docente.</p>}
  </div>

  return (
    <section className="docente-card" aria-labelledby={`carga-f03-${id}`}>
      <CabeceraApartado id={id} titulo={titulo} total={total} abierta={abierta} sinAsignacion={sinAsignacion} onAsignacion={onAsignacion} />
      {filas.map((actividad, indice) => (
        <ActividadConRol
          key={indice}
          campos={camposPorId}
          actividad={actividad}
          numero={indice + 1}
          tipo={tipo}
          nombreRegistro={nombreRegistro}
          topes={topes_horas}
          onCambiar={(campo, valor) => onCambiar(id, filas.map((fila, posicion) => posicion === indice ? { ...fila, [campo]: valor } : fila))}
          onQuitar={abierta && registradas.length > 0 ? () => onCambiar(id, filas.filter((_, posicion) => posicion !== indice)) : undefined}
        >
          {indice === 0 && preguntas}
        </ActividadConRol>
      ))}
      {filas.length === 0 && preguntas}
      {abierta && !sinAsignacion && <button type="button" className="carga-f03-agregar" onClick={() => onCambiar(id, [...filas, {}])}>Agregar {nombreRegistro}</button>}
    </section>
  )
}

function RegistroGestion({ campos, fila, titulo, mostrarCargo, respuestaBinaria, onCambiar, onQuitar }) {
  const nombreRespuesta = useId()

  function campo(id, texto = campos[id].titulo, clase) {
    return <CampoCarga campo={{ ...campos[id], titulo: texto }} valor={fila[id] ?? ''}
      clase={clase} onChange={(valor) => onCambiar(id, valor)} />
  }

  return (
    <fieldset className="carga-f03-gestion-fila">
      <legend className="login-sr-only">{titulo}</legend>
      <div className="carga-f03-gestion-columnas">
        <div className="carga-f03-gestion-detalle">
          {mostrarCargo && campo('cargo')}
          {respuestaBinaria ? (
            <OpcionesCarga campo={{ ...campos.respuesta, titulo }} nombre={nombreRespuesta} valor={fila.respuesta}
              onChange={(valor) => onCambiar('respuesta', valor)} />
          ) : campo('actividad', mostrarCargo ? 'Detalle' : titulo, 'carga-f03-gestion-en-linea')}
          {fila.rol && !respuestaBinaria && campo('rol', 'Participación')}
        </div>
        {campo('resolucion', 'R. N.°', 'carga-f03-gestion-en-linea carga-f03-gestion-resolucion')}
      </div>
      {onQuitar && <button className="carga-f03-quitar" type="button" onClick={onQuitar}>Quitar registro</button>}
    </fieldset>
  )
}

function GestionAdministrativa({ apartado, filas, abierta, total, horas, sinAsignacion, onAsignacion, onHoras, onCambiar }) {
  const { id, titulo, grupos } = apartado
  const campos = Object.fromEntries(apartado.campos.map((campo) => [campo.id, campo]))
  const registros = filas.map((fila, indice) => ({ fila, indice }))
  const sinCargo = registros.filter(({ fila }) => !campos.cargo.opciones.includes(fila.cargo))

  function registro({ fila, indice }, nombre, cargo, respuestaBinaria = false) {
    return <RegistroGestion key={nombre} campos={campos} fila={fila} titulo={nombre}
      mostrarCargo={!cargo} respuestaBinaria={respuestaBinaria}
      onCambiar={(campo, valor) => {
        if (indice == null) {
          onCambiar([...filas, { cargo, [campo]: valor }])
        } else {
          onCambiar(filas.map((actual, posicion) => posicion === indice ? { ...actual, [campo]: valor } : actual))
        }
      }}
      onQuitar={abierta && indice != null ? () => onCambiar(filas.filter((_, posicion) => posicion !== indice)) : undefined} />
  }

  return (
    <section className="docente-card" aria-labelledby={`carga-f03-${id}`}>
      <CabeceraApartado id={id} titulo={titulo} total={total} abierta={abierta} sinAsignacion={sinAsignacion} onAsignacion={onAsignacion} />
      {!sinAsignacion && <>
        {grupos.map((grupo) => (
          <div key={grupo.cargos[0]} className="carga-f03-gestion-grupo">
            {grupo.titulo && <h4>{grupo.numero} {grupo.titulo}</h4>}
            {grupo.cargos.map((cargo) => {
              const etiqueta = nombresGestion[cargo] ?? cargo
              const nombre = grupo.titulo ? etiqueta : `${grupo.numero} ${etiqueta}`
              const asignados = registros.filter(({ fila }) => fila.cargo === cargo)
              const visibles = asignados.length ? asignados : [{ fila: {} }]
              return <div key={cargo} className="carga-f03-gestion-cargo">
                {visibles.map((dato, indice) => registro(dato, indice === 0 ? nombre : `${nombre} ${indice + 1}`, cargo, grupo.respuesta_binaria))}
                {abierta && grupo.titulo && asignados.length > 0 && <button type="button" aria-label={`Agregar otro registro de ${etiqueta}`}
                  onClick={() => onCambiar([...filas, { cargo }])}>Agregar otro registro</button>}
              </div>
            })}
          </div>
        ))}
        {sinCargo.map((dato, indice) => registro(dato, `Actividad sin clasificar ${indice + 1}`))}
        <div className="carga-f03-gestion-horas">
          <CampoCarga campo={{ ...campos.horas, titulo: 'Horas de gestión administrativa' }} valor={horas} onChange={onHoras}
            obligatorio ayuda="Obligatorio para enviar. Ingresa 0 si no registras horas." />
        </div>
      </>}
    </section>
  )
}

export default function CargaNoLectiva({ convocatoria, onConsultar, onGuardar, onCambios }) {
  const ruta = `/api/disponibilidad/${convocatoria.id}/carga-no-lectiva/f03/`
  const [guardado, setGuardado] = useState(null)
  const [valores, setValores] = useState(null)
  const [sinAsignacion, setSinAsignacion] = useState([])
  const [intento, setIntento] = useState(0)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [guardando, setGuardando] = useState(false)
  const abierta = convocatoria.estado === 'ABIERTA'
  const apartadosGuardados = guardado?.valores.sin_asignacion ?? []
  const cambioAsignacion = sinAsignacion.length !== apartadosGuardados.length
    || sinAsignacion.some((id) => !apartadosGuardados.includes(id))
  const hayCambios = guardado !== null && (valores !== guardado.valores || cambioAsignacion)

  useEffect(() => {
    const control = new AbortController()
    onConsultar(ruta, { signal: control.signal }).then((carga) => {
      if (control.signal.aborted) return
      setGuardado(carga)
      setValores(carga.valores)
      setSinAsignacion(carga.valores.sin_asignacion ?? [])
    }).catch((fallo) => {
      if (fallo.name !== 'AbortError') setError(fallo.message)
    })
    return () => control.abort()
  }, [ruta, onConsultar, intento])

  useEffect(() => { onCambios(hayCambios) }, [hayCambios, onCambios])

  function cambiar(id, valor) {
    setValores((actual) => ({ ...actual, [id]: valor }))
    setError('')
    setMensaje('')
  }

  function cambiarAsignacion(id) {
    const marcado = sinAsignacion.includes(id)
    const hayDatos = [valores, guardado.valores].some((datos) =>
      datos[id].some((fila) => Object.values(fila).some((valor) => valor?.trim()))
      || (id === 'GESTION' && datos.thga && Number(datos.thga) !== 0),
    )
    if (!marcado && hayDatos && !window.confirm('Este apartado contiene datos. Al guardar la carga, se sustituirán por la declaración sin actividades asignadas. ¿Continuar?')) return
    setSinAsignacion((actual) => marcado ? actual.filter((apartado) => apartado !== id) : [...actual, id])
    setError('')
    setMensaje('')
  }

  async function guardar(evento) {
    evento.preventDefault()
    setGuardando(true)
    setError('')
    setMensaje('')
    try {
      const declaracion = { ...valores, sin_asignacion: sinAsignacion }
      for (const id of sinAsignacion) declaracion[id] = []
      if (sinAsignacion.includes('GESTION')) declaracion.thga = '0'
      const resultado = await onGuardar(ruta, 'PUT', { version: guardado.version, valores: declaracion })
      setGuardado(resultado)
      setValores(resultado.valores)
      setSinAsignacion(resultado.valores.sin_asignacion ?? [])
      setMensaje('Carga no lectiva guardada en el borrador.')
    } catch (fallo) {
      setError(fallo.message)
    } finally {
      setGuardando(false)
    }
  }

  if (!guardado) return <div className="docente-card">
    <p role={error ? 'alert' : 'status'}>{error || 'Cargando la carga no lectiva…'}</p>
    {error && <button type="button" onClick={() => { setError(''); setIntento((n) => n + 1) }}>Reintentar carga</button>}
  </div>

  const horasInvestigacion = sinAsignacion.includes('INVESTIGACION') ? ['0'] : valores.INVESTIGACION.map(({ horas }) => horas)
  const horasCerseu = sinAsignacion.includes('EXTENSION') ? ['0'] : valores.EXTENSION.map(({ horas }) => horas)
  const horasGestion = sinAsignacion.includes('GESTION') ? '0' : valores.thga
  const subtotales = {
    INVESTIGACION: formatearHorasInvestigacion(sumarHoras(horasInvestigacion)),
    EXTENSION: sumarHoras(horasCerseu),
    GESTION: sumarHoras([horasGestion]),
  }
  const thcnl = sumarHoras([...horasInvestigacion, ...horasCerseu, horasGestion])

  return (
    <form className="carga-f03" onSubmit={guardar} aria-busy={guardando}>
      <fieldset disabled={!abierta || guardando}>
        <legend className="login-sr-only">Carga no lectiva para TC y DE</legend>
        {guardado.apartados.map((apartado) => {
          const { id, total: totalApartado } = apartado
          const total = <TotalHoras etiqueta={totalApartado ? etiquetaTotal[totalApartado] : 'Horas CERSEU'} horas={subtotales[id]} />
          const declarada = sinAsignacion.includes(id)
          if (id === 'GESTION') return <GestionAdministrativa key={id} apartado={apartado} filas={valores[id]}
            abierta={abierta} total={total} horas={horasGestion} sinAsignacion={declarada} onAsignacion={cambiarAsignacion} onHoras={(horas) => cambiar('thga', horas)}
            onCambiar={(filas) => cambiar(id, filas)} />
          return <ApartadoConRol key={id} apartado={apartado} valores={valores} abierta={abierta} total={total}
            sinAsignacion={declarada} onAsignacion={cambiarAsignacion} onCambiar={cambiar} />
        })}
        <div className="docente-card">
          <TotalHoras etiqueta={etiquetaTotal.thcnl} horas={thcnl} />
          <p className="docente-field-help">THI + horas CERSEU + THGA</p>
        </div>
        {abierta && <div className="docente-save-actions">
          <button className="docente-primary" type="submit" disabled={!hayCambios}>{guardando ? 'Guardando…' : 'Guardar carga no lectiva'}</button>
          <p role="status">{mensaje}</p>
        </div>}
      </fieldset>
      {error && <p className="carga-f03-error" role="alert">{error}</p>}
    </form>
  )
}

export function ResumenCargaF03({ carga, subtitulo }) {
  const Subtitulo = subtitulo
  const { apartados, valores } = carga
  const sinAsignacion = valores.sin_asignacion ?? []
  const subtotalCerseu = sinAsignacion.includes('EXTENSION') ? '0.00' : sumarHoras(valores.EXTENSION.map(({ horas }) => horas))
  return <div className="carga-f03-resumen">
    {apartados.map(({ id, campos, condiciones = [], titulo, total }) => (
      <div key={id}>
        <Subtitulo>{titulo}</Subtitulo>
        {condiciones.length > 0 && <dl className="revision-data-grid carga-f03-item">
          {condiciones.map(({ id: clave, titulo: texto }) => (
            <div key={clave}><dt>{texto}</dt><dd>{valores[clave] || 'Sin responder'}</dd></div>
          ))}
        </dl>}
        {valores[id].length === 0 && <p className="revision-empty">
          {sinAsignacion.includes(id) ? 'Sin actividades asignadas.' : 'Sin actividades registradas.'}
        </p>}
        {valores[id].map((actividad, indice) => (
          <dl key={indice} className="revision-data-grid carga-f03-item">
            {[...campos, ...condiciones.filter((campo) => !valores[campo.id])]
              .filter((campo) => actividad[campo.id] != null).map((campo) => (
              <div key={campo.id}><dt>{campo.titulo}</dt><dd>{campo.enteras ? formatearHorasInvestigacion(actividad[campo.id]) : actividad[campo.id]}{campo.tipo === 'horas' ? ' h' : ''}</dd></div>
            ))}
          </dl>
        ))}
        {id === 'EXTENSION' && subtotalCerseu && <p className="carga-f03-declarado">Horas CERSEU <strong>{subtotalCerseu} h</strong></p>}
        {total && <p className="carga-f03-declarado">{etiquetaTotal[total]} <strong>{valores[total] ? `${total === 'thi' ? formatearHorasInvestigacion(valores[total]) : valores[total]} h` : 'Sin declarar'}</strong></p>}
      </div>
    ))}
    <p className="carga-f03-declarado">{etiquetaTotal.thcnl} <strong>{valores.thcnl ? `${valores.thcnl} h` : 'Sin total registrado'}</strong></p>
  </div>
}
