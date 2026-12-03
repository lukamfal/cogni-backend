# Testes da API

60 casos de teste (CT-01 a CT-60) que falam com a API rodando, do mesmo jeito que o app.

```bash
docker compose up -d          # a API precisa estar rodando
node tests/api/run-all.mjs    # Node.js 20 ou mais novo, sem instalar nada
```

| Arquivo | Casos | O que testa |
|---|---|---|
| `01-contas-e-jogos.test.mjs` | CT-01 a CT-12 | Cadastro, login, jogos, placar, dificuldade adaptativa |
| `02-familia-e-saude.test.mjs` | CT-13 a CT-20 | Familiares com foto, jogo Reconhecer Família, registro de saúde |
| `03-acompanhamento.test.mjs` | CT-21 a CT-30 | Familiar acompanhando com permissão |
| `04-senha-e-planos.test.mjs` | CT-31 a CT-45 | Esqueci a senha e plano Premium |
| `05-seguranca.test.mjs` | CT-46 a CT-60 | Ataques comuns (ID na URL, placar falso, chutar senha, SQL injection…) |

Cada teste cria contas novas (`teste-...@exemplo.com`), então pode rodar várias vezes.

Observações:
- **Código de senha:** os casos de troca de senha leem o código do log da API (`docker compose logs api`). Isso só funciona em desenvolvimento.
- **Limites de tentativas:** a API limita os pedidos de código a 10 por hora por IP, e o login a 20 erros por IP em 15 minutos. Rodar a suíte muitas vezes seguidas pode esbarrar nesses limites. Nesse caso, espere ou limpe os contadores do Redis local:
  `docker compose exec redis sh -c 'redis-cli --scan --pattern "pwreset:ip:*" | xargs -r redis-cli del; redis-cli --scan --pattern "login_fail:*" | xargs -r redis-cli del'`
