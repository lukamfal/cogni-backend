// Roda todos os testes da API em ordem: node tests/api/run-all.mjs
// Precisa da API rodando (docker compose up) e do Node.js 20 ou mais novo.
import { spawnSync } from 'node:child_process'
import { readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const dir = path.dirname(fileURLToPath(import.meta.url))
const files = readdirSync(dir).filter(f => f.endsWith('.test.mjs')).sort()
let failed = 0
for (const f of files) {
  const r = spawnSync(process.execPath, [path.join(dir, f)], { stdio: 'inherit' })
  if (r.status !== 0) failed++
}
console.log(failed ? `\n${failed} arquivo(s) com falha` : '\nTodos os testes passaram.')
process.exitCode = failed ? 1 : 0
