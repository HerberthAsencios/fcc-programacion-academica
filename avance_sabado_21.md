# Avance del sábado 21 de noviembre de 2026

**Proyecto FCC–UNMSM · Módulo 1 · F4.1 Instrumento de disponibilidad docente**

La jornada se concentró en la **sección 2. Carga no lectiva** del F-03, que corresponde a docentes con dedicación exclusiva o tiempo completo. El [contexto general](CONTEXTO_PROYECTO.md) reúne el estado del proyecto y cómo retomar las pruebas.

## a. Investigación

- El título va debajo del encabezado. A la izquierda se marca un único rol por investigación: Responsable hasta 20 h, Miembro A o B hasta 15 h o Colaborador hasta 10 h. Esos topes se presentan como referencia.
- A la derecha se muestran **Docente RENACYT** y **Docente investigador**, cada uno con opciones Sí y No. Las dos respuestas corresponden al docente y se registran una vez por ficha.
- El docente ingresa las horas de cada investigación como **enteros no negativos**. El **THI** de la cabecera suma esos valores y se muestra sin decimales para datos válidos. Un borrador con horas fraccionarias de investigación requiere corrección para guardar y enviar.

## b. Centro de Responsabilidad Social y Extensión Universitaria (CERSEU)

- Se registra un rol por proyecto: **Responsable hasta 10 h** o **Miembro hasta 5 h**. Elegirlo habilita el campo de horas con su límite. El formulario y el servidor validan el máximo por proyecto.
- El docente registra las horas efectivas. Si cambia a Miembro con más de 5 h, debe corregir el valor para guardar. El subtotal **Horas CERSEU** de la cabecera suma las horas de los proyectos registrados.

## c. Gestión administrativa

| Parte | Datos que se registran |
| --- | --- |
| i) Cargo directivo | Cargo a la izquierda y número de resolución (R. N.°) a la derecha. |
| ii) Presidente o miembro | Detalle y resolución por fila para Asamblea Universitaria, Consejo de Facultad, Comisión, Comité, Director de Escuela Profesional y Coordinador de asignatura. |
| iii) Asesor de tesis | Opción Sí o No y campo de resolución. |
| iv) Tutor universitario | Opción Sí o No independiente y campo de resolución. |

En pantallas estrechas, la resolución aparece debajo de su actividad. Las horas de gestión se ingresan **una sola vez al final**. El borrador puede guardarse con el total pendiente. El envío exige un valor de **THGA**, incluido **0** cuando no hay horas que declarar. Ese mismo valor aparece arriba en la cabecera.

## Totales y conservación de revisiones

```text
THI    = suma de horas de investigación
THGA   = horas de gestión declaradas al final de la sección c
THCNL  = THI + horas CERSEU + THGA
```

El formulario actualiza los totales al editar. Django calcula el THI y el THCNL al guardar y enviar. Las revisiones ya enviadas conservan sus datos y totales históricos. El resumen del borrador, la ficha recibida y la consulta del responsable muestran los valores de la revisión correspondiente.

## Verificación y próximo paso

- Pasaron **59 pruebas de Django** en una base independiente, la compilación de Vite y ESLint. Las pruebas de regresión cubrieron topes de CERSEU, horas enteras de investigación, cálculo de totales, guardado parcial y envío con THGA informado, incluido cero.
- Se revisó la interfaz en Edge a **1360 px y 390 px** con respuestas de API simuladas. En Gestión administrativa se comprobaron las cuatro partes, las respuestas independientes, la posición de las resoluciones y la actualización del THGA y del THCNL.
- Para la próxima revisión del F-03, recorrer la ficha completa con los roles docente y responsable en la demo del **5174**, con casos DE, TC y TP. El puerto **5173** permite revisar el código vigente en el entorno local. La demo incorpora los cambios al crear una nueva instancia.
