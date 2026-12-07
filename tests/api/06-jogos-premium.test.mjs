// CT-61 a CT-76: jogos Premium Ache o Pirata e Pegue a Borboleta.
// Os casos de acerto leem as respostas guardadas no banco (docker compose exec db),
// porque a API nunca manda as respostas para o app.
import { execSync } from 'node:child_process'
import { call, register, suite, sleep, REPO } from './helpers.mjs'

const t = suite('Jogos Premium: Ache o Pirata e Pegue a Borboleta')

/** O que o servidor guardou (as respostas) para uma sessão. */
function secretOf(sessionId) {
  const out = execSync(
    `docker compose exec -T db psql -U postgres -d cognimente -tA -c "select game_metadata from game_sessions where id = ${Number(sessionId)}"`,
    { cwd: REPO, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] },
  )
  return JSON.parse(out.trim())
}

const start = (game, token, difficulty = 'easy') =>
  call(`/games/${game}/start`, { method: 'POST', token, json: { game_type: game, difficulty } })
const finish = (game, id, token, metadata, correct = 0) =>
  call(`/games/${game}/finish/${id}`, {
    method: 'POST', token,
    json: { score: 999999, correct_answers: correct, total_questions: 1, duration_seconds: 1, metadata },
  })

const a = await register('premium-a')
const b = await register('premium-b')

// ---------- acesso ----------
const lockedP = await start('pirate', a.token)
const lockedB = await start('butterfly', a.token)
t.check('CT-61', 'Plano Grátis não abre os jogos novos', lockedP.status === 403 && lockedB.status === 403, `pirata ${lockedP.status}, borboleta ${lockedB.status}`)

const plans = await call('/plans', { token: a.token })
const listed = plans.data?.premium_games ?? []
t.check('CT-62', 'Os jogos novos aparecem como Premium', listed.includes('pirate') && listed.includes('butterfly'), listed.join(', '))

await call('/plans/test/activate', { method: 'POST', token: a.token })
await call('/plans/test/activate', { method: 'POST', token: b.token })

// ---------- Ache o Pirata ----------
const p = await start('pirate', a.token)
const scenes = p.data?.scenes ?? []
const okShape = p.status === 200 && scenes.length === 3 && scenes.every(s => s.figures.length === 8)
t.check('CT-63', 'Premium abre o Ache o Pirata com 3 cenas de 8 pessoas', okShape, `-> ${p.status}, ${scenes.length} cenas`)

const piratesPerScene = scenes.map(s => s.figures.filter(f => f.hat === 'pirata' && f.patch).length)
t.check('CT-64', 'Cada cena tem exatamente um pirata', piratesPerScene.every(n => n === 1), piratesPerScene.join(','))

const leaked = JSON.stringify(p.data).includes('pirates')
t.check('CT-65', 'A resposta não vai junto para o app', !leaked, leaked ? 'vazou' : 'só as figuras')

// Respostas certas, mas rápido demais para uma pessoa: não vale.
const answersFast = secretOf(p.data.session_id).pirates
const fast = await finish('pirate', p.data.session_id, a.token, { picks: answersFast, wrong_taps: 0 }, 3)
t.check('CT-66', 'Achar todos em menos de 1s não vale', fast.data?.correct_answers === 0 && fast.data?.score === 0, `acertos ${fast.data?.correct_answers}, pontos ${fast.data?.score}`)

const again = await finish('pirate', p.data.session_id, a.token, { picks: answersFast }, 3)
t.check('CT-67', 'O mesmo jogo não termina duas vezes', again.status === 409, `-> ${again.status}`)

const p2 = await start('pirate', a.token)
const answers = secretOf(p2.data.session_id).pirates
const wrongPicks = answers.map(x => (x + 1) % 8)
const other = await finish('pirate', p2.data.session_id, b.token, { picks: answers })
t.check('CT-68', 'Outra pessoa não termina o meu jogo', other.status === 404, `-> ${other.status}`)

await sleep(3500)
const mixed = await finish('pirate', p2.data.session_id, a.token, { picks: [answers[0], wrongPicks[1], null], wrong_taps: 2 }, 3)
t.check('CT-69', 'O servidor confere as figuras: 1 certa de 3', mixed.data?.correct_answers === 1 && mixed.data?.total_questions === 3, `acertos ${mixed.data?.correct_answers}/${mixed.data?.total_questions}, pontos ${mixed.data?.score}`)

const p3 = await start('pirate', a.token)
const answers3 = secretOf(p3.data.session_id).pirates
await sleep(3500)
const all = await finish('pirate', p3.data.session_id, a.token, { picks: answers3, wrong_taps: 0 })
t.check('CT-70', 'Achar os 3 piratas conta 3 acertos e pontos', all.data?.correct_answers === 3 && all.data?.score >= 300, `acertos ${all.data?.correct_answers}, pontos ${all.data?.score}`)

const junk = await start('pirate', a.token)
await sleep(1200)
const junkFin = await finish('pirate', junk.data.session_id, a.token, { picks: 'tudo', wrong_taps: 'muitos' })
t.check('CT-71', 'Dados estranhos do app não quebram a API', junkFin.status === 200 && junkFin.data?.correct_answers === 0, `-> ${junkFin.status}`)

// ---------- Pegue a Borboleta ----------
const bf = await start('butterfly', a.token)
const events = bf.data?.events ?? []
const bees = events.filter(e => e.kind === 'abelha').length
t.check('CT-72', 'Premium abre o Pegue a Borboleta (16 bichos, 4 abelhas)', bf.status === 200 && events.length === 16 && bees === 4, `-> ${bf.status}, ${events.length} bichos, ${bees} abelhas`)

const perfect = events.map(e => (e.kind === 'borboleta' ? 420 : null))
const tooFast = await finish('butterfly', bf.data.session_id, a.token, { taps: perfect })
t.check('CT-73', 'Terminar antes dos bichos aparecerem não vale', tooFast.data?.correct_answers === 0 && tooFast.data?.score === 0, `acertos ${tooFast.data?.correct_answers}`)

const bf2 = await start('butterfly', a.token)
const ev2 = bf2.data.events
// Um jogo de verdade dura pelo menos a soma das esperas entre os bichos.
await sleep(ev2.reduce((s, e) => s + e.delay_ms, 0) + 500)
const good = await finish('butterfly', bf2.data.session_id, a.token, { taps: ev2.map(e => (e.kind === 'borboleta' ? 420 : null)) })
t.check('CT-74', 'Pegar todas as borboletas e deixar as abelhas: 16/16', good.data?.correct_answers === 16 && good.data?.score > 0, `acertos ${good.data?.correct_answers}, pontos ${good.data?.score}`)

const bf3 = await start('butterfly', a.token)
const ev3 = bf3.data.events
await sleep(ev3.reduce((s, e) => s + e.delay_ms, 0) + 500)
// Robô: toca em tudo em 20ms. Abelhas contam como erro e toques "rápidos demais" não valem.
const bot = await finish('butterfly', bf3.data.session_id, a.token, { taps: ev3.map(() => 20) }, 16)
t.check('CT-75', 'Tocar em tudo rápido demais não pontua', bot.data?.correct_answers === 0 && bot.data?.score === 0, `acertos ${bot.data?.correct_answers}, pontos ${bot.data?.score}`)

const hist = await call('/scores/history', { token: a.token })
const histLeak = JSON.stringify(hist.data).includes('game_metadata') || JSON.stringify(hist.data).includes('pirates')
t.check('CT-76', 'O histórico não mostra as respostas guardadas', hist.status === 200 && !histLeak, histLeak ? 'vazou' : `${hist.data?.length} jogos`)

t.done()
