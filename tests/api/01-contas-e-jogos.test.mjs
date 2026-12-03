// CT-01 a CT-12: cadastro, login, jogos, placar e dificuldade adaptativa.
import { call, register, suite } from './helpers.mjs'

const t = suite('Contas e jogos')

const a = await register('jogador')
t.check('CT-01', 'Cadastro de quem joga', a.status === 201 && a.user?.role === 'elder', `${a.status}, papel ${a.user?.role}`)

const login = await call('/auth/login', { method: 'POST', json: { email: a.email, password: 'senha123' } })
t.check('CT-02', 'Login com e-mail e senha certos', login.status === 200 && !!login.data?.access_token, `-> ${login.status}`)

const wrong = await call('/auth/login', { method: 'POST', json: { email: a.email, password: 'errada' } })
t.check('CT-03', 'Login com senha errada é recusado', wrong.status === 401, `-> ${wrong.status}`)

const me = await call('/profiles/me', { token: a.token })
t.check('CT-04', 'Perfil de quem está logado', me.status === 200 && me.data?.email === a.email, `-> ${me.status}`)

// Memory: start, finish honestly, check score and history.
const mem = await call('/games/memory/start', { method: 'POST', token: a.token, json: { game_type: 'memory', difficulty: 'easy' } })
t.check('CT-05', 'Jogo da Memória começa com 4 pares no fácil', mem.status === 200 && mem.data?.pairs === 4 && mem.data?.items?.length === 8, `pares ${mem.data?.pairs}, cartas ${mem.data?.items?.length}`)
const memEnd = await call(`/games/memory/finish/${mem.data.session_id}`, { method: 'POST', token: a.token, json: { score: 0, correct_answers: 4, total_questions: 4, duration_seconds: 30 } })
t.check('CT-06', 'Terminar a memória salva acertos e pontos', memEnd.status === 200 && memEnd.data?.correct_answers === 4 && memEnd.data?.score > 0, `${memEnd.data?.correct_answers}/4, ${memEnd.data?.score} pts`)

const math = await call('/games/math/start', { method: 'POST', token: a.token, json: { game_type: 'math', difficulty: 'easy' } })
t.check('CT-07', 'Matemática começa com uma conta e 4 opções', math.status === 200 && math.data?.options?.length === 4 && !('answer' in (math.data ?? {})), `"${math.data?.expression}"`)

const word = await call('/games/word/start', { method: 'POST', token: a.token, json: { game_type: 'word', difficulty: 'medium' } })
const q = word.data?.questions?.[0]
const blanks = q?.masked_word.split('').filter(c => c === '_').length
t.check('CT-08', 'Palavras traz a resposta com as letras na ordem', word.status === 200 && q?.correct_letters?.length === blanks && !!q?.full_word, `${q?.masked_word} → ${q?.full_word}`)

const summary = await call('/scores/summary', { token: a.token })
t.check('CT-09', 'Resumo soma sessões e pontos', summary.status === 200 && summary.data?.total_sessions >= 1, `${summary.data?.total_sessions} sessão(ões), ${summary.data?.total_points} pts`)

const hist = await call('/scores/history', { token: a.token })
t.check('CT-10', 'Histórico lista só jogos terminados', hist.status === 200 && hist.data.every(s => s.finished_at), `${hist.data?.length} jogo(s)`)

// Adaptive difficulty: after a perfect game the suggestion goes up.
const sug = await call('/games/suggest-difficulty/memory', { token: a.token })
t.check('CT-11', 'Dificuldade sobe depois de acertar tudo', sug.data?.suggested_difficulty === 'medium', `sugestão: ${sug.data?.suggested_difficulty}`)

const noToken = await call('/scores/summary')
t.check('CT-12', 'Sem login, a API não mostra dados', noToken.status === 401, `-> ${noToken.status}`)

t.done()
