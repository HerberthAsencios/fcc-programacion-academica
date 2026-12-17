import assert from 'node:assert/strict'
import { validarBloques, opcionesCoherentes } from '../src/components/opcionesSemanales.js'

const bloque = (clave, dia, inicio, fin) => ({ clave, dia, inicio, fin })
const casos = [
  ['Exige al menos un bloque', [], ['opcion']],
  ['Acepta sábado y bloques consecutivos', [bloque('a', '6', '08:00', '09:00'), bloque('b', '6', '09:00', '10:00')], []],
  ['Acepta iguales horas en días distintos', [bloque('a', '1', '08:00', '10:00'), bloque('b', '2', '08:00', '10:00')], []],
  ['Señala campos incompletos', [bloque('a', '', '', '')], ['a']],
  ['Rechaza domingo', [bloque('a', '7', '08:00', '10:00')], ['a']],
  ['Rechaza horas fuera del día', [bloque('a', '1', '24:00', '25:00')], ['a']],
  ['Rechaza fin igual al inicio', [bloque('a', '1', '10:00', '10:00')], ['a']],
  ['Rechaza fin anterior al inicio', [bloque('a', '1', '10:00', '09:00')], ['a']],
  ['Detecta superposición aun con filas desordenadas', [bloque('a', '2', '10:00', '12:00'), bloque('b', '2', '09:00', '11:00')], ['a', 'b']],
  ['Señala todos los bloques que se superponen', [bloque('a', '1', '08:00', '12:00'), bloque('b', '1', '09:00', '10:00'), bloque('c', '1', '11:00', '13:00')], ['a', 'b', 'c']],
]
for (const [nombre, bloques, claves] of casos) {
  assert.deepEqual(Object.keys(validarBloques(bloques)).sort(), claves.sort(), nombre)
  console.log(`OK: ${nombre}`)
}
const opcion = (bloques) => ({ bloques })
assert.equal(opcionesCoherentes([
  opcion([bloque('a', 1, '08:00', '10:00'), bloque('b', 2, '08:00', '09:00')]),
  opcion([bloque('c', 3, '10:00', '11:00'), bloque('d', 4, '08:00', '10:00')]),
]), true, 'Las mismas duraciones en distinto orden son coherentes')
assert.equal(opcionesCoherentes([opcion([bloque('a', 1, '08:00', '10:00')]), opcion([bloque('b', 2, '08:00', '09:00')])]), false, 'Detecta duraciones diferentes')
assert.equal(opcionesCoherentes([]), true, 'Una propuesta vacía no genera un aviso de incoherencia')
console.log('OK: Coherencia entre alternativas sin imponer un bloqueo de guardado')
