# Publicar o CogniMente (Supabase + API + app)

Como fica no ar:

| Parte | Onde | Por quê |
|---|---|---|
| Banco de dados (PostgreSQL) | **Supabase** | Postgres gerenciado, com backup. Sai do Docker. |
| Fotos dos familiares | **Supabase Storage** (bucket privado) | O servidor da API pode ser reiniciado sem perder as fotos. |
| API (este repositório) | Render, Railway ou Fly.io (pelo `Dockerfile`) | A imagem já aplica as migrações e sobe a API. |
| App (frontend Next.js) | Vercel | Feito para Next.js. |

No computador, nada muda: `docker compose up` continua usando o Postgres e o Redis do Docker.

---

## 1. Criar o projeto no Supabase

1. Entre em [supabase.com](https://supabase.com) → **New project**. Região: **South America (São Paulo)**.
2. Anote a **senha do banco** (Database Password). Ela entra no endereço do banco.
3. Pegue três coisas:
   - **Endereço do banco:** botão **Connect** (no topo) → **Session pooler** → copie a URI.
     Fica assim: `postgresql://postgres.SEU_PROJETO:SUA_SENHA@aws-0-sa-east-1.pooler.supabase.com:5432/postgres`
     Use o *Session pooler*: a conexão direta só funciona por IPv6, e Render/Vercel usam IPv4.
     Se a senha tiver `@`, `#` ou `/`, troque por `%40`, `%23` e `%2F`.
   - **Project URL:** Project Settings → API → `https://SEU_PROJETO.supabase.co`
   - **Chave secreta:** Project Settings → API Keys → **secret** (ou `service_role` nas chaves antigas).
     ⚠️ Essa chave passa por cima de todas as proteções. Ela fica **só** nas variáveis da API.
     Nunca no app (frontend), nunca no GitHub, nunca num print.

O SSL é ligado sozinho quando o endereço é do Supabase (`sslmode=require`).

## 2. Criar as tabelas no Supabase

As migrações rodam sozinhas toda vez que a API sobe no servidor. Para criar as tabelas
antes, do seu computador (com o Docker aberto):

```bash
docker compose run --rm --no-deps -e DATABASE_URL="COLE_A_URI_DO_SUPABASE" api alembic upgrade head
```

Uma das migrações (`e5b2c8f1a9d3`) **tranca as tabelas**: liga o RLS em todas e tira as
permissões das chaves públicas do Supabase (`anon` e `authenticated`). Assim, ninguém lê
nem grava os dados pela API automática do Supabase. Só a nossa API mexe no banco.

Para conferir: no painel do Supabase, **Table Editor** mostra as tabelas com "RLS enabled",
e **Advisors → Security Advisor** não deve mostrar o aviso "RLS disabled in public".

## 3. Publicar a API (exemplo no Render)

1. [render.com](https://render.com) → **New → Web Service** → escolha o repositório `cogni-backend`.
2. **Runtime: Docker.** Health Check Path: `/healthcheck`.
3. Em **Environment**, crie as variáveis:

| Variável | Valor |
|---|---|
| `APP_ENV` | `production` |
| `SECRET_KEY` | gere com `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | a URI do Session pooler (passo 1) |
| `SUPABASE_URL` | `https://SEU_PROJETO.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | a chave secreta (passo 1) |
| `ALLOWED_ORIGINS` | o endereço do app, ex.: `https://cognimente.vercel.app` (sem `/` no fim) |
| `PUBLIC_BASE_URL` | o endereço da API, ex.: `https://cognimente-api.onrender.com` |
| `RESEND_API_KEY` | a chave do Resend |
| `EMAIL_FROM` | `CogniMente <onboarding@resend.dev>` (ou o seu domínio, depois de verificar) |
| `REDIS_URL` | deixe **vazio** (sem Redis, os limites ficam na memória da API) |

O bucket `family-photos` é criado sozinho, **privado**, na primeira foto. Se ele existir e
estiver público, a API recusa enviar fotos, para nenhuma foto ficar aberta na internet.

> O plano grátis do Render "dorme" depois de 15 minutos sem uso: a primeira visita depois
> disso demora uns 50 segundos. Para apresentação, abra o site um minuto antes.

## 4. Publicar o app (Vercel)

1. [vercel.com](https://vercel.com) → **Add New → Project** → repositório `cogni-frontend`.
2. Variável de ambiente: `NEXT_PUBLIC_API_URL` = `https://cognimente-api.onrender.com/api`
3. Deploy. Depois, confira se o endereço final da Vercel está igual ao `ALLOWED_ORIGINS` da API.

## 5. Premium no site publicado

Em produção, o botão "Ativar Premium de teste" fica fechado (ainda não há pagamento).
Para liberar o Premium para alguém, no Supabase: **SQL Editor** →

```sql
update users set plan = 'premium' where email = 'email.da.pessoa@exemplo.com';
```

Para tirar: `set plan = 'free'`.

## Checklist de segurança

- [x] Banco com SSL e tabelas trancadas para a API pública do Supabase (RLS + sem permissões para `anon`).
- [x] Fotos num bucket privado; o app recebe links que valem 1 hora (`SIGNED_URL_SECONDS`).
- [x] Chave secreta do Supabase só no servidor; o `.dockerignore` deixa o `.env` fora da imagem.
- [x] A imagem roda sem root.
- [x] `/docs` e Premium de teste fechados com `APP_ENV=production`; a API não sobe com `SECRET_KEY` fraca.
- [x] IP real de quem acessa (`--proxy-headers`), para o limite de tentativas de login funcionar.
- [x] Limites: 5 senhas erradas por conta, 10 cadastros por hora por IP, 300 jogos por hora por pessoa.
- [x] Jogos Premium conferidos no servidor (abrir e pontuar); as respostas ficam só no banco.
- [x] Cabeçalhos de segurança na API e no app (sem abrir dentro de outros sites, sem "adivinhar" tipo de arquivo).
- [ ] Verificar um domínio no Resend para o "esqueci a senha" chegar em qualquer e-mail.
- [ ] Trocar a senha do banco no Supabase se ela algum dia aparecer em algum lugar público.
