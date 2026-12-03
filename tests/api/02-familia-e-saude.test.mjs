// CT-13 a CT-20: familiares com foto e registro de saúde.
import { call, register, suite, pngImage } from './helpers.mjs'

const t = suite('Família e saúde')
const a = await register('familia')

const photo = (name, buf, type) => {
  const fd = new FormData()
  fd.append('name', name)
  fd.append('relation', 'Filho(a)')
  fd.append('photo', new Blob([buf], { type }), 'foto')
  return fd
}

const add = await call('/family/', { method: 'POST', token: a.token, form: photo('Ana Teste', pngImage(), 'image/png') })
t.check('CT-13', 'Cadastrar familiar com foto', add.status === 201 && add.data?.relation === 'Filho(a)', `-> ${add.status}`)

const img = add.data?.photo_url ? await fetch(add.data.photo_url) : null
t.check('CT-14', 'A foto do familiar abre pelo link', img?.status === 200, `-> ${img?.status}`)

const add2 = await call('/family/', { method: 'POST', token: a.token, form: photo('Pedro Teste', pngImage(64, 64, [58, 111, 192]), 'image/png') })
const face = await call('/games/face/start', { method: 'POST', token: a.token, json: { game_type: 'face', difficulty: 'easy' } })
t.check('CT-15', 'Reconhecer Família usa as fotos cadastradas', face.status === 200 && face.data?.questions?.length === 2, `${face.data?.questions?.length} rodadas`)

const list = await call('/family/', { token: a.token })
const del = await call(`/family/${add2.data.id}`, { method: 'DELETE', token: a.token })
const after = await call('/family/', { token: a.token })
t.check('CT-16', 'Remover familiar', del.status === 204 && after.data.length === list.data.length - 1, `${list.data.length} → ${after.data.length}`)

const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
const save = await call('/health/log', { method: 'POST', token: a.token, json: { log_date: today, water_cups: 5, sleep_hours: 7, mood: 'good', notes: 'Movimento: Caminhada' } })
t.check('CT-17', 'Salvar o registro de saúde do dia', save.status === 200 && save.data?.water_cups === 5, `-> ${save.status}`)

const patch = await call(`/health/log/${today}`, { method: 'PATCH', token: a.token, json: { medication_taken: true, medication_notes: 'Tomou Vitamina D (08:00)' } })
t.check('CT-18', 'Marcar remédio sem apagar o resto do dia', patch.status === 200 && patch.data?.medication_taken && patch.data?.water_cups === 5, `água ${patch.data?.water_cups}, remédio ${patch.data?.medication_taken}`)

const week = await call('/health/history?days=7', { token: a.token })
t.check('CT-19', 'Histórico da semana traz o dia salvo', week.status === 200 && week.data.some(l => l.log_date === today), `${week.data?.length} dia(s)`)

const bad = await call('/health/log', { method: 'POST', token: a.token, json: { log_date: today, water_cups: 999, sleep_hours: 7 } })
t.check('CT-20', 'Valores impossíveis são recusados', bad.status === 422, `999 copos -> ${bad.status}`)

t.done()
