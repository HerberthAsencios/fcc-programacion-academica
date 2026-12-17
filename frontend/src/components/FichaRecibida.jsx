import ResumenFicha from './ResumenFicha.jsx'

export default function FichaRecibida({ ficha, campos, errorCarga, onReintentar }) {
  if (ficha === null) {
    return (
      <div className="docente-card revision-load">
        <p role={errorCarga ? 'alert' : 'status'}>{errorCarga || 'Consultando el contenido de la ficha recibida…'}</p>
        {errorCarga && <button type="button" onClick={onReintentar}>Reintentar consulta</button>}
      </div>
    )
  }

  return (
    <section aria-label={`Ficha recibida de ${ficha.recopilacion.periodo}, revisión ${ficha.recibida.numero}`}>
      <ResumenFicha
        docente={ficha.recibida}
        cursos={ficha.cursos}
        horarioTentativo={ficha.horario_tentativo}
        cargaNoLectiva={ficha.carga_no_lectiva_f03}
        actividades={ficha.actividades}
        campos={campos}
        prefijo={`recibida-${ficha.recibida.numero}`}
      />
    </section>
  )
}
