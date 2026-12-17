const operaciones = {
  ABRIR_RECOPILACION: 'Apertura de recopilación',
  CERRAR_RECOPILACION: 'Cierre de recopilación',
  REABRIR_RECOPILACION: 'Reapertura de recopilación',
  GUARDAR_DATOS_DOCENTE: 'Guardado de datos del docente',
  AGREGAR_CURSO: 'Asignatura agregada',
  GUARDAR_ASIGNATURAS: 'Asignaturas guardadas',
  GUARDAR_HORARIO_TENTATIVO: 'Horario tentativo guardado',
  CREAR_OPCION: 'Alternativa creada',
  ACTUALIZAR_OPCION: 'Alternativa actualizada',
  AGREGAR_CARGA_NO_LECTIVA: 'Actividad no lectiva agregada',
  GUARDAR_CARGA_NO_LECTIVA_F03: 'Carga no lectiva guardada',
  PREPARAR_REVISION: 'Nueva revisión preparada',
  ENVIAR_FICHA: 'Ficha enviada',
  CREAR_RECOPILACION: 'Recopilación creada',
  REGISTRAR_DOCENTE: 'Docente registrado',
  CONVOCAR_DOCENTE: 'Docente convocado',
  CAMBIAR_CONVOCATORIA: 'Estado de convocatoria actualizado',
  REGISTRAR_ASIGNATURA: 'Asignatura registrada',
}

const objetos = { recopilacion: 'Recopilación', convocado: 'Convocatoria', docente: 'Docente', asignatura: 'Asignatura' }

export default function HistorialRecopilacion({ eventos, error, onActualizar }) {
  return (
    <section className="gestion-card gestion-history" aria-label="Historial de operaciones">
      {eventos === null ? (
        <>
          <p role={error ? 'alert' : 'status'}>{error || 'Consultando el historial…'}</p>
          {error && <button type="button" onClick={onActualizar}>Reintentar consulta</button>}
        </>
      ) : eventos.length === 0 ? <p>Aún no hay operaciones registradas.</p> : (
        <div className="gestion-table-scroll" tabIndex={0} role="region" aria-label="Tabla de operaciones, desplazamiento horizontal">
          <table>
            <caption>Operaciones registradas en la recopilación</caption>
            <thead>
              <tr><th scope="col">Fecha (Lima)</th><th scope="col">Usuario</th><th scope="col">Operación</th><th scope="col">Objeto</th><th scope="col">Motivo</th></tr>
            </thead>
            <tbody>
              {eventos.map(({ id, fecha, usuario, operacion, objeto_tipo, objeto_id, detalle }) => (
                <tr key={id}>
                  <td><time dateTime={fecha}>{new Date(fecha).toLocaleString('es-PE', { timeZone: 'America/Lima' })}</time></td>
                  <td>{usuario}</td>
                  <td>{operacion === 'CAMBIAR_CONVOCATORIA'
                    ? (detalle.activo ? 'Convocatoria activada' : 'Convocatoria desactivada')
                    : operaciones[operacion] || operacion}</td>
                  <td>{objeto_tipo === 'revision_ficha'
                    ? `Ficha ${objeto_id}${detalle.revision ? ` · revisión ${detalle.revision}` : ''}`
                    : `${objetos[objeto_tipo] || objeto_tipo} ${objeto_id}${detalle.codigo ? ` · ${detalle.codigo}` : ''}`}</td>
                  <td>{detalle.motivo || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
