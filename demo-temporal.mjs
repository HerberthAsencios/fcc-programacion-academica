import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { join } from 'node:path'
import { setTimeout as esperar } from 'node:timers/promises'
import { fileURLToPath } from 'node:url'

const raiz = fileURLToPath(new URL('.', import.meta.url))
const frontend = join(raiz, 'frontend')
const compilado = join(frontend, 'dist', 'demo-temporal')
const nombre = 'fcc-demo-temporal'
const etiqueta = 'fcc.demo.temporal=true'
const url = 'http://127.0.0.1:5174'
const dockerLocal = join(process.env.LOCALAPPDATA ?? '', 'Programs', 'DockerDesktop', 'resources', 'bin', 'docker.exe')
const docker = existsSync(dockerLocal) ? dockerLocal : 'docker'

function ejecutar(programa, argumentos, cwd = raiz, mostrar = false) {
  const { stdout, stderr, status, error } = spawnSync(programa, argumentos, {
    cwd,
    encoding: 'utf8',
    stdio: mostrar ? 'inherit' : 'pipe',
    windowsHide: true,
  })
  if (error) throw error
  if (status !== 0) throw new Error(stderr?.trim() || `${programa} terminó con código ${status}.`)
  return stdout?.trim() ?? ''
}

async function main(accion) {
  if (!['iniciar', 'detener'].includes(accion)) throw new Error('Uso: node demo-temporal.mjs [iniciar|detener]')
  let contenedor = ejecutar(docker, ['ps', '--quiet', '--filter', `name=^/${nombre}$`, '--filter', `label=${etiqueta}`])
  if (accion === 'detener') {
    if (contenedor) ejecutar(docker, ['stop', contenedor])
    console.log('Demostración cerrada.')
    return
  }

  if (!contenedor) {
    const proyecto = JSON.parse(ejecutar(docker, ['compose', 'config', '--format', 'json']))
    let imagen = proyecto.services.backend.image ?? `${proyecto.name}-backend`
    if (spawnSync(docker, ['image', 'inspect', imagen], { stdio: 'ignore', windowsHide: true }).status !== 0) {
      imagen = 'fcc-demo-temporal-backend'
      ejecutar(docker, ['build', '--tag', imagen, './backend'], raiz, true)
    }
    ejecutar(process.execPath, [
      'node_modules/vite/bin/vite.js', 'build', '--configLoader', 'native', '--outDir', 'dist/demo-temporal',
    ], frontend, true)
    contenedor = ejecutar(docker, [
      'run', '--rm', '--detach', '--init', '--read-only', '--stop-signal', 'SIGINT',
      '--name', nombre, '--label', etiqueta, '--publish', '127.0.0.1:5174:8000',
      '--mount', `type=bind,source=${join(raiz, 'backend')},target=/app,readonly`,
      '--mount', `type=bind,source=${compilado},target=/demo/frontend,readonly`,
      imagen, 'timeout', '--signal=INT', '--kill-after=5s', '2h', 'python', '-B', '-u', 'demo_temporal.py',
    ])
  }

  for (let intento = 0; intento < 30; intento += 1) {
    const respuesta = await fetch(`${url}/api/estado/`, { signal: AbortSignal.timeout(1000) }).catch(() => null)
    if (respuesta?.ok) {
      const accesos = ejecutar(docker, ['logs', contenedor]).split(/\r?\n/)
        .filter((linea) => /^(Docente|Responsable):/.test(linea))
      if (accesos.length === 2) {
        console.log(`Demostración temporal: ${url}\n${accesos.join('\n')}`)
        return
      }
    }
    await esperar(300)
  }
  throw new Error(`La demostración no respondió. Consulta los registros del contenedor ${nombre}.`)
}

try {
  await main(process.argv[2] ?? 'iniciar')
} catch (error) {
  console.error(error.message)
  process.exitCode = 1
}
