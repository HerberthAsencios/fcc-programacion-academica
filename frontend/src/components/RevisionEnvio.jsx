import ResumenFicha from './ResumenFicha.jsx'
import './RevisionEnvio.css'

const accionesEtapa = {
  datos: 'Revisar datos', asignaturas: 'Revisar asignaturas', horario: 'Revisar horario tentativo', carga: 'Revisar carga no lectiva',
}
const nombresSeccion = { datos: 'Datos del docente', asignaturas: 'Asignaturas propuestas', horario: 'Horario tentativo', carga: 'Carga no lectiva' }

export default function RevisionEnvio({
  resumen, errorCarga, onActualizar, campos, numeroRevision, seccionesPendientes,
  ocupado, enviando, mensajeEnvio, onEtapa, onEnviar,
}) {
  if (resumen === null) {
    return (
      <section className="docente-card revision-load" aria-label="Revisión de la ficha">
        <p role={errorCarga ? 'alert' : 'status'}>{errorCarga || 'Consultando la ficha guardada y sus observaciones…'}</p>
        {errorCarga && <button type="button" onClick={onActualizar}>Reintentar consulta</button>}
      </section>
    )
  }

  const { borrador, cursos, horario_tentativo, actividades, observaciones, estado_recopilacion } = resumen
  if (!borrador || borrador.numero !== numeroRevision) {
    return (
      <section className="docente-card" aria-label="Borrador actualizado">
        <h3>El borrador cambió</h3>
        <p>Recarga la ficha para consultar su estado actual.</p>
        <button type="button" className="revision-reload" onClick={() => window.location.reload()}>Recargar ficha</button>
      </section>
    )
  }

  const abierta = estado_recopilacion === 'ABIERTA'
  const cambiosPendientes = seccionesPendientes.length > 0
  const puedeEnviar = abierta && observaciones.length === 0 && !cambiosPendientes && !ocupado

  return (
    <section className="revision-panel" aria-label="Resumen y envío de la ficha">
      <div className="revision-intro">
        <p>El resumen incluye la información guardada en el borrador de la revisión {borrador.numero}.</p>
        <button type="button" onClick={onActualizar} disabled={ocupado}>Actualizar revisión</button>
      </div>

      {(!abierta || cambiosPendientes || observaciones.length > 0) && (
        <div className="docente-card revision-observations">
          <h3>Antes de enviar</h3>
          {!abierta && <p className="docente-notice">La recopilación está cerrada para edición y envío.</p>}
          {seccionesPendientes.map((etapa) => (
            <div className="revision-observation" key={etapa}>
              <p>Guarda los cambios de {nombresSeccion[etapa]} antes de enviar la ficha.</p>
              <button type="button" onClick={() => onEtapa(etapa)} disabled={ocupado}>{accionesEtapa[etapa]}</button>
            </div>
          ))}
          {observaciones.length > 0 && (
            <ul className="revision-observation-list">
              {observaciones.map(({ etapa, mensaje }, indice) => (
                <li className="revision-observation" key={`${etapa}-${indice}`}>
                  <p>{mensaje}</p>
                  <button type="button" onClick={() => onEtapa(etapa)} disabled={ocupado}>{accionesEtapa[etapa]}</button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <ResumenFicha
        docente={borrador}
        cursos={cursos}
        horarioTentativo={horario_tentativo}
        cargaNoLectiva={resumen.carga_no_lectiva_f03}
        actividades={actividades}
        campos={campos}
        prefijo="revision"
        onEtapa={onEtapa}
        ocupado={ocupado}
      />

      <section className="docente-card revision-submit" aria-labelledby="revision-enviar">
        <h3 id="revision-enviar">Enviar ficha</h3>
        <p>{observaciones.length === 0 && !cambiosPendientes && abierta
          ? 'La información guardada cumple las validaciones de envío. Revisa el resumen antes de enviarla.'
          : 'Revisa las observaciones y guarda las correcciones para poder enviar la ficha.'}</p>
        <p>La revisión enviada quedará registrada. Si necesitas actualizarla después, podrás preparar una nueva revisión mientras la recopilación esté abierta.</p>
        <button type="button" className="docente-primary" onClick={() => onEnviar(borrador.numero)} disabled={!puedeEnviar}>
          {enviando ? 'Enviando ficha…' : 'Enviar ficha'}
        </button>
        {mensajeEnvio && <p className="revision-send-error" role="alert">{mensajeEnvio}</p>}
      </section>
    </section>
  )
}
