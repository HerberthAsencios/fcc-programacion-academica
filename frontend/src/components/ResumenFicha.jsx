import { diasSemana } from './opcionesSemanales.js'
import { turnosAsignatura } from './asignaturas.js'
import { ResumenCargaF03 } from './CargaNoLectiva.jsx'
import './RevisionEnvio.css'

const tiposCarga = { INVESTIGACION: 'Investigación', EXTENSION: 'Extensión', GESTION: 'Gestión' }

export default function ResumenFicha({ docente, cursos, horarioTentativo = [], cargaNoLectiva, actividades, campos, prefijo, onEtapa, ocupado = false }) {
  const Titulo = onEtapa ? 'h3' : 'h2'
  const Subtitulo = onEtapa ? 'h4' : 'h3'
  const TituloOpcion = onEtapa ? 'h5' : 'h4'
  const horarioPorDia = new Map()
  for (const casilla of horarioTentativo) {
    const franjas = horarioPorDia.get(casilla.dia) ?? []
    franjas.push(casilla)
    horarioPorDia.set(casilla.dia, franjas)
  }

  return (
    <>
      <section className="docente-card" aria-labelledby={`${prefijo}-datos`}>
        <div className="revision-heading">
          <Titulo id={`${prefijo}-datos`}>Datos del docente</Titulo>
          {onEtapa && <button type="button" onClick={() => onEtapa('datos')} disabled={ocupado}>Revisar datos</button>}
        </div>
        <dl className="revision-data-grid">
          <div className="revision-data-wide"><dt>Apellidos y nombres</dt><dd>{docente.nombres || 'Sin registrar'}</dd></div>
          <div><dt>Código docente</dt><dd>{docente.codigo_docente || 'Sin registrar'}</dd></div>
          {campos.map(({ nombre, etiqueta, opciones }) => (
            <div key={nombre}>
              <dt>{etiqueta}</dt>
              <dd>{opciones?.find(({ valor }) => valor === docente[nombre])?.etiqueta || docente[nombre] || 'Sin registrar'}</dd>
            </div>
          ))}
          {docente.contacto && <div className="revision-data-wide"><dt>Contacto anterior</dt><dd>{docente.contacto}</dd></div>}
        </dl>
      </section>

      <section className="docente-card" aria-labelledby={`${prefijo}-asignaturas`}>
        <div className="revision-heading">
          <Titulo id={`${prefijo}-asignaturas`}>A. Asignaturas propuestas</Titulo>
          {onEtapa && <button type="button" onClick={() => onEtapa('asignaturas')} disabled={ocupado}>Revisar asignaturas</button>}
        </div>
        {cursos.length === 0 ? <p className="revision-empty">Sin asignaturas registradas.</p> : (
          <ol className="revision-course-list">
            {cursos.map(({ id, codigo, denominacion_copia, prioridad, turno, plan_ref, opciones }) => (
              <li className="revision-course" key={id}>
                <div className="revision-course-heading">
                  <div>
                    <p className="revision-course-code">{codigo && `${codigo} · `}Prioridad {prioridad}</p>
                    <Subtitulo>{denominacion_copia}</Subtitulo>
                    <p className="docente-field-help">Turno {turnosAsignatura[turno] ?? 'sin registrar'} · Plan {plan_ref || 'sin registrar'}</p>
                  </div>
                </div>
                {opciones.length > 0 && (
                  <div className="revision-options">
                    <p className="revision-empty">Alternativas semanales registradas anteriormente</p>
                    {opciones.map(({ id: opcionId, numero, bloques }) => (
                      <section className="revision-option" key={opcionId} aria-label={`Opción ${numero} de ${denominacion_copia}`}>
                        <TituloOpcion>Opción {numero}</TituloOpcion>
                        {bloques.length === 0 ? <p className="revision-empty">Sin bloques horarios registrados.</p> : (
                          <table className="revision-table">
                            <caption className="login-sr-only">Bloques guardados de {denominacion_copia}, opción {numero}</caption>
                            <thead>
                              <tr><th scope="col">Día</th><th scope="col">Inicio</th><th scope="col">Fin</th></tr>
                            </thead>
                            <tbody>
                              {bloques.map(({ dia, inicio, fin }, indice) => (
                                <tr key={indice}>
                                  <th scope="row">{diasSemana[dia - 1]}</th>
                                  <td>{inicio}</td>
                                  <td>{fin}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        )}
                      </section>
                    ))}
                  </div>
                )}
              </li>
            ))}
          </ol>
        )}
      </section>

      <section className="docente-card" aria-labelledby={`${prefijo}-horario`}>
        <div className="revision-heading">
          <Titulo id={`${prefijo}-horario`}>B. Horario tentativo para la carga lectiva</Titulo>
          {onEtapa && <button type="button" onClick={() => onEtapa('horario')} disabled={ocupado}>Revisar horario tentativo</button>}
        </div>
        {horarioPorDia.size === 0 ? <p className="revision-empty">Sin franjas de disponibilidad registradas.</p> : (
          <table className="revision-table revision-horario" aria-labelledby={`${prefijo}-horario`}>
            <thead><tr><th scope="col">Día</th><th scope="col">Franjas seleccionadas</th></tr></thead>
            <tbody>
              {[...horarioPorDia].map(([dia, franjas]) => (
                <tr key={dia}>
                  <th scope="row">{diasSemana[dia - 1]}</th>
                  <td><ul>{franjas.map(({ franja, turno, inicio, fin }) => (
                    <li key={franja}>{turno} {inicio}–{fin}</li>
                  ))}</ul></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {(cargaNoLectiva || (!onEtapa && actividades.length > 0)) && <section className="docente-card" aria-labelledby={`${prefijo}-carga`}>
        <div className="revision-heading">
          <Titulo id={`${prefijo}-carga`}>2. Carga no lectiva</Titulo>
          {onEtapa && <button type="button" onClick={() => onEtapa('carga')} disabled={ocupado}>Revisar actividades</button>}
        </div>
        {cargaNoLectiva ? <ResumenCargaF03 carga={cargaNoLectiva} subtitulo={Subtitulo} /> : (
          <ul className="revision-activity-list">
            {actividades.map(({ id, tipo, actividad, horas }) => (
              <li key={id}>
                <div><Subtitulo>{tiposCarga[tipo] || tipo}</Subtitulo><p>{actividad}</p></div>
                <span className="revision-hours">{horas} h</span>
              </li>
            ))}
          </ul>
        )}
      </section>}
    </>
  )
}
