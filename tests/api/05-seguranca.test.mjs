// CT-46 a CT-60: os 14 ataques comuns da revisão de segurança.
// Roda por último: ele erra a senha de propósito, e o limite por IP bloqueia
// logins por 15 minutos se a suíte for rodada muitas vezes seguidas.
import { call, register, suite } from './helpers.mjs'
import { createHmac } from 'node:crypto'

const t = suite('Segurança')

for (const p of ['/admin', '/api/admin']) {
  const r = await call(p, { raw: true })
  t.check('CT-46', `Não existe área escondida em ${p}`, r.status === 404, `-> ${r.status}`)
}

const a = await register('seg-a'), b = await register('seg-b')

const sess = await call('/games/memory/start', { method: 'POST', token: a.token, json: { game_type: 'memory', difficulty: 'easy' } })
const sid = sess.data.session_id
const idor = await call(`/games/memory/finish/${sid}`, { method: 'POST', token: b.token, json: { score: 0, correct_answers: 4, total_questions: 4, duration_seconds: 30 } })
t.check('CT-47', 'Trocar o ID na URL não mexe no jogo de outra pessoa', idor.status === 404, `-> ${idor.status}`)

const forged = await call(`/games/memory/finish/${sid}`, { method: 'POST', token: a.token, json: { score: 0, correct_answers: 9999, total_questions: 9999, duration_seconds: 1 } })
t.check('CT-48', 'Placar falso é limitado pelo servidor', forged.status === 200 && forged.data.correct_answers <= 4 && forged.data.score <= 540, `9999 acertos viraram ${forged.data?.correct_answers}, ${forged.data?.score} pts`)

const again = await call(`/games/memory/finish/${sid}`, { method: 'POST', token: a.token, json: { score: 0, correct_answers: 4, total_questions: 4, duration_seconds: 30 } })
t.check('CT-49', 'Não dá para terminar o mesmo jogo duas vezes', again.status === 409, `-> ${again.status}`)

const s2 = await call('/games/memory/start', { method: 'POST', token: a.token, json: { game_type: 'memory', difficulty: 'easy' } })
const cross = await call(`/games/math/finish/${s2.data.session_id}`, { method: 'POST', token: a.token, json: { score: 0, correct_answers: 5, total_questions: 5, duration_seconds: 10, metadata: {} } })
t.check('CT-50', 'Não dá para terminar um jogo pela rota de outro', cross.status === 404, `-> ${cross.status}`)

const adm = await register('seg-adm', { role: 'admin' })
t.check('CT-51', 'Não dá para virar admin no cadastro', adm.status === 422, `-> ${adm.status}`)

let blocked = false
for (let i = 0; i < 8; i++) {
  const r = await call('/auth/login', { method: 'POST', json: { email: a.email, password: 'errada' + i } })
  if (r.status === 429) { blocked = true; break }
}
t.check('CT-52', 'Chutar senha bloqueia depois de 5 erros', blocked, blocked ? 'bloqueado' : 'sem bloqueio')

const weak = await register('seg-fraca', { password: '1' })
t.check('CT-53', 'Senha muito curta é recusada', weak.status === 422, `-> ${weak.status}`)

const x = await register('seg-xss', { name: '<img src=x onerror=alert(1)>' })
t.check('CT-54', 'Código no nome é guardado como texto', x.status === 201 && x.user?.name.includes('<img'), 'o app mostra como texto, não executa')

const fake = new FormData()
fake.append('name', 'Arquivo'); fake.append('relation', 'Outro')
fake.append('photo', new Blob(['#!/bin/sh\necho hacked'], { type: 'image/png' }), 'virus.png')
const up = await call('/family/', { method: 'POST', token: a.token, form: fake })
t.check('CT-55', 'Arquivo que não é foto é recusado (família)', up.status === 400, `texto disfarçado de PNG -> ${up.status}`)

const av = new FormData()
av.append('photo', new Blob(['nao sou imagem'], { type: 'text/plain' }), 'a.txt')
const upa = await call('/profiles/me/avatar', { method: 'POST', token: a.token, form: av })
t.check('CT-56', 'Arquivo que não é foto é recusado (avatar)', upa.status === 400, `-> ${upa.status}`)

const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64url')
const unsigned = b64({ alg: 'HS256', typ: 'JWT' }) + '.' + b64({ sub: '1', exp: Math.floor(Date.now() / 1000) + 3600 })
const forgedJwt = unsigned + '.' + createHmac('sha256', 'change-me-in-production').update(unsigned).digest('base64url')
const fj = await call('/profiles/me', { token: forgedJwt })
t.check('CT-57', 'Login falsificado com a chave de exemplo não entra', fj.status === 401, `-> ${fj.status}`)

const sqli = await call('/auth/login', { method: 'POST', json: { email: "a@a.com' OR '1'='1", password: "x' OR '1'='1" } })
t.check('CT-58', 'Comando de banco no login não funciona', sqli.status !== 200, `-> ${sqli.status}`)

const big = await call('/scores/history?limit=100000000', { token: a.token })
t.check('CT-59', 'Lista gigante é recusada', big.status === 422, `-> ${big.status}`)

const race = await call('/games/race/start', { method: 'POST', token: a.token, json: { game_type: 'race', difficulty: 'easy' } })
t.check('CT-60', 'Jogo Premium fechado para o plano Grátis', race.status === 403, `-> ${race.status}`)

t.done()
