// CT-31 a CT-45: esqueci a senha (código por e-mail) e plano Premium.
// Em desenvolvimento sem RESEND_API_KEY, o código é lido do log da API.
// Com a chave configurada o e-mail é enviado de verdade e estes casos ficam de fora.
import { call, register, suite, resetCodeFromLogs, sleep } from './helpers.mjs'

const t = suite('Esqueci a senha e planos')
const a = await register('senha', { password: 'senhaantiga' })

const f1 = await call('/auth/forgot-password', { method: 'POST', json: { email: a.email } })
const f2 = await call('/auth/forgot-password', { method: 'POST', json: { email: `nao-existe-${Date.now()}@exemplo.com` } })
t.check('CT-31', 'Pedir código não revela se o e-mail tem conta', f1.status === f2.status && f1.data?.detail === f2.data?.detail, `${f1.status} / ${f2.status}`)

await sleep(800)
const code = resetCodeFromLogs(a.email)
if (!code) {
  console.log('(pulando CT-32 a CT-41: código não está no log; provavelmente o e-mail foi enviado pelo Resend)')
} else {
  t.check('CT-32', 'Código de 5 dígitos gerado', /^\d{5}$/.test(code), 'lido do log')

  const wrong = await call('/auth/verify-reset-code', { method: 'POST', json: { email: a.email, code: code === '00000' ? '11111' : '00000' } })
  t.check('CT-33', 'Código errado é recusado', wrong.status === 400, `-> ${wrong.status}`)

  const ok = await call('/auth/verify-reset-code', { method: 'POST', json: { email: a.email, code } })
  t.check('CT-34', 'Código certo libera a troca', ok.status === 200 && !!ok.data?.reset_token, `-> ${ok.status}`)

  const reuse = await call('/auth/verify-reset-code', { method: 'POST', json: { email: a.email, code } })
  t.check('CT-35', 'O código não serve duas vezes', reuse.status === 400, `-> ${reuse.status}`)

  const asLogin = await call('/profiles/me', { token: ok.data.reset_token })
  t.check('CT-36', 'O token de troca não serve para entrar', asLogin.status === 401, `-> ${asLogin.status}`)

  const reset = await call('/auth/reset-password', { method: 'POST', json: { reset_token: ok.data.reset_token, new_password: 'senhanova123' } })
  t.check('CT-37', 'Senha nova é salva', reset.status === 200, reset.data?.detail)

  const again = await call('/auth/reset-password', { method: 'POST', json: { reset_token: ok.data.reset_token, new_password: 'outra123' } })
  t.check('CT-38', 'O token de troca vale uma vez só', again.status === 400, `-> ${again.status}`)

  const oldSession = await call('/profiles/me', { token: a.token })
  t.check('CT-39', 'Os logins com a senha antiga param de valer', oldSession.status === 401, `-> ${oldSession.status}`)

  const oldPass = await call('/auth/login', { method: 'POST', json: { email: a.email, password: 'senhaantiga' } })
  const newPass = await call('/auth/login', { method: 'POST', json: { email: a.email, password: 'senhanova123' } })
  t.check('CT-40', 'Entra com a senha nova e não com a antiga', oldPass.status === 401 && newPass.status === 200, `${oldPass.status} / ${newPass.status}`)
  a.token = newPass.data?.access_token

  // Five wrong codes cancel the code (waits the 60s between sends).
  console.log('(esperando 61s para poder pedir outro código...)')
  await sleep(61000)
  await call('/auth/forgot-password', { method: 'POST', json: { email: a.email } })
  await sleep(800)
  const code2 = resetCodeFromLogs(a.email)
  let last
  for (let i = 0; i < 5; i++) last = await call('/auth/verify-reset-code', { method: 'POST', json: { email: a.email, code: String((Number(code2) + 1 + i) % 100000).padStart(5, '0') } })
  const after = await call('/auth/verify-reset-code', { method: 'POST', json: { email: a.email, code: code2 } })
  t.check('CT-41', '5 códigos errados anulam o código', last.status === 429 && after.status === 400, `${last.status}, depois o certo -> ${after.status}`)
}

const locked = await call('/games/race/start', { method: 'POST', token: a.token, json: { game_type: 'race', difficulty: 'easy' } })
t.check('CT-42', 'Plano Grátis não abre a Corrida', locked.status === 403, `-> ${locked.status}`)

const plans = await call('/plans', { token: a.token })
t.check('CT-43', 'Plano atual aparece como Grátis', plans.data?.current === 'free', `plano ${plans.data?.current}`)

const act = await call('/plans/test/activate', { method: 'POST', token: a.token })
t.check('CT-44', 'Ativar o Premium de teste', act.data?.plan === 'premium', `plano ${act.data?.plan}`)

const open = await call('/games/tug/start', { method: 'POST', token: a.token, json: { game_type: 'tug', difficulty: 'easy' } })
t.check('CT-45', 'Premium abre o Cabo de Guerra', open.status === 200 && open.data?.target_clicks === 30, `-> ${open.status}`)

t.done()
