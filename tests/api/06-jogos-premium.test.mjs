// CT-61 a CT-67: jogo Premium Pegue a Borboleta.
import { call, register, suite, sleep } from './helpers.mjs'

const t = suite('Jogo Premium: Pegue a Borboleta')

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
const lockedB = await start('butterfly', a.token)
t.check('CT-61', 'Plano Grátis não abre o jogo novo', lockedB.status === 403, `borboleta ${lockedB.status}`)

const plans = await call('/plans', { token: a.token })
const listed = plans.data?.premium_games ?? []
t.check('CT-62', 'O Pegue a Borboleta aparece como Premium', listed.includes('butterfly') && !listed.includes('pirate'), listed.join(', '))

await call('/plans/test/activate', { method: 'POST', token: a.token })
await call('/plans/test/activate', { method: 'POST', token: b.token })

// ---------- Pegue a Borboleta ----------
const bf = await start('butterfly', a.token)
const events = bf.data?.events ?? []
const bees = events.filter(e => e.kind === 'abelha').length
t.check('CT-63', 'Premium abre o Pegue a Borboleta (16 bichos, 4 abelhas)', bf.status === 200 && events.length === 16 && bees === 4, `-> ${bf.status}, ${events.length} bichos, ${bees} abelhas`)

const perfect = events.map(e => (e.kind === 'borboleta' ? 420 : null))
const tooFast = await finish('butterfly', bf.data.session_id, a.token, { taps: perfect })
t.check('CT-64', 'Terminar antes dos bichos aparecerem não vale', tooFast.data?.correct_answers === 0 && tooFast.data?.score === 0, `acertos ${tooFast.data?.correct_answers}`)

const bf2 = await start('butterfly', a.token)
const ev2 = bf2.data.events
// Um jogo de verdade dura pelo menos a soma das esperas entre os bichos.
await sleep(ev2.reduce((s, e) => s + e.delay_ms, 0) + 500)
const good = await finish('butterfly', bf2.data.session_id, a.token, { taps: ev2.map(e => (e.kind === 'borboleta' ? 420 : null)) })
t.check('CT-65', 'Pegar todas as borboletas e deixar as abelhas: 16/16', good.data?.correct_answers === 16 && good.data?.score > 0, `acertos ${good.data?.correct_answers}, pontos ${good.data?.score}`)

const bf3 = await start('butterfly', a.token)
const ev3 = bf3.data.events
await sleep(ev3.reduce((s, e) => s + e.delay_ms, 0) + 500)
// Robô: toca em tudo em 20ms. Abelhas contam como erro e toques "rápidos demais" não valem.
const bot = await finish('butterfly', bf3.data.session_id, a.token, { taps: ev3.map(() => 20) }, 16)
t.check('CT-66', 'Tocar em tudo rápido demais não pontua', bot.data?.correct_answers === 0 && bot.data?.score === 0, `acertos ${bot.data?.correct_answers}, pontos ${bot.data?.score}`)

const hist = await call('/scores/history', { token: a.token })
const histLeak = JSON.stringify(hist.data).includes('game_metadata')
t.check('CT-67', 'O histórico não mostra as respostas guardadas', hist.status === 200 && !histLeak, histLeak ? 'vazou' : `${hist.data?.length} jogos`)

t.done()
