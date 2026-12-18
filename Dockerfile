FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# O .dockerignore deixa de fora o .env (senhas), uploads e testes.
COPY . .

# Não roda como administrador (root): se alguém achar uma falha, mexe em menos coisa.
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/uploads && chown -R app:app /app/uploads
USER app

# Publicado (Render, Railway, Fly...): aplica as migrações no banco (Supabase) e sobe a API.
# PORT vem do serviço de hospedagem. --proxy-headers pega o IP real de quem acessa,
# que o limite de tentativas de login usa (sem isso, todos parecem vir do mesmo IP).
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips=${FORWARDED_ALLOW_IPS:-*}"]
