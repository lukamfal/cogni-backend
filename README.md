# CogniMente — Backend

API em FastAPI do CogniMente, app de treinamento cognitivo para idosos.
O app (frontend) fica em [lukamfal/cogni-frontend](https://github.com/lukamfal/cogni-frontend).

## Publicar o site (Supabase)

O passo a passo para colocar o banco no Supabase e a API e o app no ar está em [DEPLOY.md](DEPLOY.md).

## Como rodar (Docker)

Precisa do [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
cp .env.example .env          # depois troque o SECRET_KEY (veja o comentário no arquivo)
docker compose up --build     # sobe API, PostgreSQL e Redis e aplica as migrações
```

- API: http://localhost:8000
- Documentação interativa: http://localhost:8000/docs (só com `APP_ENV=development`)
- Para derrubar: `docker compose down` (ou `make docker-down`)

## Configuração (`.env`)

| Variável | Para que serve |
|---|---|
| `SECRET_KEY` | Assina os logins. Em produção a API não sobe com a chave de exemplo. |
| `APP_ENV` | `development` abre o `/docs` e o Premium de teste; `production` fecha os dois. |
| `ALLOWED_ORIGINS` | Endereço do app (CORS). Padrão: `http://localhost:3000`. |
| `PUBLIC_BASE_URL` | Endereço público da API, usado nos links das fotos. |
| `RESEND_API_KEY` | Chave do [Resend](https://resend.com) para o e-mail de "esqueci a senha". Sem ela, em desenvolvimento o código aparece no log (`docker compose logs api`). |
| `EMAIL_FROM` | Remetente. O de teste do Resend só entrega para o e-mail dono da conta. |
| `PREMIUM_TEST_MODE` | Libera ativar o Premium sem pagar (só em desenvolvimento). |

## O que a API faz

- **Contas:** cadastro como quem joga ou quem acompanha, login com bloqueio depois de 5 senhas erradas, e "esqueci a senha" com código de 5 dígitos por e-mail.
- **Jogos:** Memória, Matemática, Reconhecer Família, Complete a Palavra e, no Premium, Corrida, Cabo de Guerra, Ache o Pirata e Pegue a Borboleta. O placar é calculado e validado no servidor.
- **Dificuldade adaptativa:** `/api/games/suggest-difficulty/{jogo}` olha as últimas 5 partidas. Acima de 85% de acerto sobe o nível, abaixo de 50% desce.
- **Família:** fotos de familiares para o jogo Reconhecer Família. O arquivo é conferido e os dados escondidos da foto são apagados.
- **Saúde:** registro diário de água, sono, humor, movimento e remédios.
- **Acompanhamento:** um familiar pede para acompanhar pelo e-mail e quem joga precisa permitir.
- **Planos:** Grátis e Premium (`/api/plans`).

## Rotas principais

| Método | Rota | O que faz |
|---|---|---|
| POST | `/api/auth/register` · `/api/auth/login` | Cadastro e login (token JWT) |
| POST | `/api/auth/forgot-password` · `/verify-reset-code` · `/reset-password` | Esqueci a senha |
| GET | `/api/profiles/me` | Perfil de quem está logado |
| POST | `/api/games/{memory,math,face,word,race,tug,pirate,butterfly}/start` | Começa um jogo |
| POST | `/api/games/{jogo}/finish/{id}` | Termina e salva o placar |
| GET | `/api/scores/summary` · `/history` · `/best` | Pontos, histórico e recordes |
| GET/POST | `/api/family/` | Familiares com foto |
| GET/POST/PATCH | `/api/health/...` | Registro de saúde |
| `*` | `/api/care/...` | Acompanhamento com permissão |
| GET/POST | `/api/plans` · `/api/plans/test/activate` | Planos |

## Testes

76 casos de teste automáticos da API, com a API rodando:

```bash
node tests/api/run-all.mjs
```

Os detalhes estão em [`tests/README.md`](tests/README.md).

## Segurança

Foram testados 14 ataques comuns (trocar o ID na URL, alterar o placar, repetir jogo, virar admin no cadastro, chutar senha, arquivo que não é foto, SQL injection e outros). Todos viraram casos de teste (CT-46 a CT-60).
