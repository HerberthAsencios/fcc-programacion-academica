import assert from 'node:assert/strict'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
import react from '@vitejs/plugin-react'

// Comprueba que la sesión persistente y la recarga nunca mezclen acceso y ficha.
// Se usan las dependencias existentes, sin iniciar un navegador ni un servidor HTTP.
const server = await createServer({
  configFile: false,
  plugins: [react()],
  server: { middlewareMode: true, ws: false },
  appType: 'custom',
})

try {
  const { default: SessionGate } = await server.ssrLoadModule('/src/components/SessionGate.jsx')
  const { default: Login } = await server.ssrLoadModule('/src/components/Login.jsx')
  const scenarios = [
    { name: 'Recarga inicial del acceso', sesion: null, ruta: '/', expected: 'carga' },
    { name: 'Recarga inicial de la ficha', sesion: null, ruta: '/disponibilidad', expected: 'carga' },
    { name: 'Acceso sin sesión', sesion: { autenticado: false }, ruta: '/', expected: 'login' },
    { name: 'Inicio con sesión anterior', sesion: { autenticado: true }, ruta: '/', expected: 'login' },
    { name: 'Login con sesión anterior', sesion: { autenticado: true }, ruta: '/login', expected: 'login' },
    { name: 'Ficha sin sesión', sesion: { autenticado: false }, ruta: '/disponibilidad', expected: 'login' },
    { name: 'Ficha con sesión restaurada', sesion: { autenticado: true }, ruta: '/disponibilidad', expected: 'ficha' },
    { name: 'Error al comprobar sesión', sesion: null, ruta: '/disponibilidad', mensaje: 'Sin conexión', expected: 'login' },
  ]

  for (const scenario of scenarios) {
    const html = renderToStaticMarkup(createElement(SessionGate, {
      ...scenario,
      login: createElement(Login, { sesion: scenario.sesion, mensaje: scenario.mensaje }),
      children: createElement('main', null, 'Ficha recibida'),
    }))
    assert.equal(html.includes('Comprobando sesión'), scenario.expected === 'carga', scenario.name)
    assert.equal(html.includes('Iniciar sesión'), scenario.expected === 'login', scenario.name)
    assert.equal(html.includes('Ficha recibida'), scenario.expected === 'ficha', scenario.name)
    if (scenario.expected === 'login' && scenario.sesion?.autenticado) {
      assert.ok(html.includes('Continuar con mi sesión'), scenario.name)
    }
    console.log(`OK: ${scenario.name}`)
  }
} finally {
  await server.close()
}
