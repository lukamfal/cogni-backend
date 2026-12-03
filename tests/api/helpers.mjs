// Shared helpers for the CogniMente API tests.
// The tests talk to a running API (docker compose up) over HTTP, like the app does.
import { execSync } from 'node:child_process'
import { deflateSync } from 'node:zlib'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

export const API = process.env.API_URL || 'http://localhost:8000/api'
export const BASE = API.replace(/\/api$/, '')
export const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const stamp = Date.now()

/** Calls the API and returns { status, data }. */
export async function call(route, { method = 'GET', token, json, form, raw } = {}) {
  const headers = {}
  if (token) headers.Authorization = 'Bearer ' + token
  let body
  if (json) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(json) }
  if (form) body = form
  const r = await fetch((raw ? BASE : API) + route, { method, headers, body })
  let data = null
  try { data = await r.json() } catch {}
  return { status: r.status, data }
}

/** Creates a throwaway account; each run uses new e-mails. */
export async function register(tag, extra = {}) {
  const email = `teste-${tag}-${stamp}@exemplo.com`
  const r = await call('/auth/register', { method: 'POST', json: { name: 'Teste ' + tag, email, password: 'senha123', ...extra } })
  return { ...r, email, token: r.data?.access_token, user: r.data?.user }
}

/** Collects results; `done()` prints a summary and sets the exit code. */
export function suite(name) {
  const results = []
  console.log(`\n== ${name}`)
  return {
    check(id, title, ok, detail) {
      results.push(ok)
      console.log(`${ok ? 'PASSOU' : 'FALHOU'}  ${id}  ${title} — ${detail}`)
    },
    done() {
      const failed = results.filter(r => !r).length
      console.log(`-- ${results.length - failed}/${results.length} passaram`)
      if (failed) process.exitCode = 1
      return failed
    },
  }
}

/** In development without RESEND_API_KEY the reset code is printed in the API log. */
export function resetCodeFromLogs(email) {
  const logs = execSync('docker compose logs api --since 5m', { cwd: REPO, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] })
  const pattern = new RegExp(`para ${email.replace(/[.+]/g, '\\$&')} \\| Seu código do CogniMente: (\\d{5})`, 'g')
  return [...logs.matchAll(pattern)].at(-1)?.[1]
}

export const sleep = ms => new Promise(r => setTimeout(r, ms))

/** A small, real PNG image (solid colour), built without extra libraries. */
export function pngImage(width = 64, height = 64, rgb = [26, 107, 60]) {
  const crcTable = Array.from({ length: 256 }, (_, n) => {
    let c = n
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    return c >>> 0
  })
  const crc = buf => { let c = 0xffffffff; for (const b of buf) c = crcTable[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0 }
  const chunk = (type, data) => {
    const len = Buffer.alloc(4); len.writeUInt32BE(data.length)
    const td = Buffer.concat([Buffer.from(type), data])
    const c = Buffer.alloc(4); c.writeUInt32BE(crc(td))
    return Buffer.concat([len, td, c])
  }
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(width, 0); ihdr.writeUInt32BE(height, 4)
  ihdr[8] = 8; ihdr[9] = 2 // 8-bit RGB
  const row = Buffer.concat([Buffer.from([0]), Buffer.from(Array(width).fill(rgb).flat())])
  const pixels = Buffer.concat(Array(height).fill(row))
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr), chunk('IDAT', deflateSync(pixels)), chunk('IEND', Buffer.alloc(0)),
  ])
}
