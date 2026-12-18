// CT-21 a CT-30: familiar acompanhando quem joga, só com permissão.
import { call, register, suite } from './helpers.mjs'

const t = suite('Acompanhamento')

const elder = await register('vovo'), care = await register('filha', { role: 'caregiver' }), other = await register('outra')
t.check('CT-21', 'Cadastro de quem acompanha', care.user?.role === 'caregiver', `papel ${care.user?.role}`)

const r1 = await call('/care/requests', { method: 'POST', token: care.token, json: { elder_email: elder.email } })
const r2 = await call('/care/requests', { method: 'POST', token: care.token, json: { elder_email: `nao-existe-${Date.now()}@exemplo.com` } })
t.check('CT-22', 'Pedir não revela se o e-mail tem conta', r1.status === r2.status && r1.data?.detail === r2.data?.detail, `${r1.status} / ${r2.status}`)

const notCare = await call('/care/requests', { method: 'POST', token: elder.token, json: { elder_email: other.email } })
t.check('CT-23', 'Quem joga não pode pedir para acompanhar', notCare.status === 403, `-> ${notCare.status}`)

const following = await call('/care/following', { token: care.token })
const link = following.data.find(l => l.elder_email === elder.email)
t.check('CT-24', 'Antes de permitir, o nome não aparece', link?.status === 'pending' && link?.elder_name === null, `status ${link?.status}`)

const inc = await call('/care/requests', { token: elder.token })
t.check('CT-25', 'Quem joga recebe o pedido', inc.data?.length === 1, `${inc.data?.length} pedido(s)`)

const steal = await call(`/care/requests/${inc.data[0].id}/accept`, { method: 'POST', token: other.token })
t.check('CT-26', 'Outra pessoa não aceita no lugar dela', steal.status === 404, `-> ${steal.status}`)

const acc = await call(`/care/requests/${inc.data[0].id}/accept`, { method: 'POST', token: elder.token })
t.check('CT-27', 'Quem joga permite', acc.status === 200, `-> ${acc.status}`)

const ok = (await call('/care/following', { token: care.token })).data.find(l => l.elder_email === elder.email)
const ov = await call(`/care/elders/${ok.elder_id}/overview`, { token: care.token })
const full = ov.data?.elder_email === elder.email && Array.isArray(ov.data?.health_history) && Array.isArray(ov.data?.family) && !!ov.data?.following_since
const noSecrets = !/hashed_password|game_metadata|photo_key/.test(JSON.stringify(ov.data))
t.check('CT-28', 'Depois de permitir, vê o perfil, os jogos e a saúde (sem senha nem respostas)', ov.status === 200 && ov.data?.elder_name === 'Teste vovo' && full && noSecrets, `-> ${ov.status}`)

const intruder = await register('intrusa', { role: 'caregiver' })
const peek = await call(`/care/elders/${ok.elder_id}/overview`, { token: intruder.token })
t.check('CT-29', 'Outro cuidador não vê', peek.status === 404, `-> ${peek.status}`)

const followers = await call('/care/followers', { token: elder.token })
const rm = await call(`/care/links/${followers.data[0].id}`, { method: 'DELETE', token: elder.token })
const after = await call(`/care/elders/${ok.elder_id}/overview`, { token: care.token })
t.check('CT-30', 'Quem joga tira a permissão', rm.status === 204 && after.status === 404, `${rm.status}, depois ${after.status}`)

t.done()
