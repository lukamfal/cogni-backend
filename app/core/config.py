from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    APP_NAME: str = "CogniMente"
    APP_ENV: str = "development"
    SECRET_KEY: str = "change-me-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 dias

    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/cognimente"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Supabase (site publicado). O banco do Supabase entra pelo DATABASE_URL acima.
    # Com SUPABASE_URL e a chave service_role, as fotos dos familiares vão para o Storage
    # do Supabase, num bucket PRIVADO; sem elas, ficam na pasta uploads/ (desenvolvimento).
    SUPABASE_URL: str = ""
    # Chave secreta: fica só no servidor. Nunca coloque no app (frontend) nem no GitHub.
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_BUCKET: str = "family-photos"
    # Quanto tempo vale o link de uma foto privada.
    SIGNED_URL_SECONDS: int = 3600

    # Não usados (fotos agora vão para o Supabase). Ficam para .env antigos continuarem valendo.
    S3_BUCKET_NAME: str = "cognimente-media"
    S3_REGION: str = "us-east-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    S3_ENDPOINT_URL: str = ""

    ALLOWED_ORIGINS: str = "http://localhost:3000"
    # Endereço público da API, usado nos links das fotos enviadas.
    PUBLIC_BASE_URL: str = "http://localhost:8000"

    # E-mail pelo Resend. Sem chave, em desenvolvimento os e-mails aparecem no log.
    RESEND_API_KEY: str = ""
    # O remetente de teste do Resend só entrega para o e-mail dono da conta no Resend.
    # Para mandar para qualquer pessoa, verifique um domínio no Resend e troque aqui.
    EMAIL_FROM: str = "CogniMente <onboarding@resend.dev>"

    # Plano Premium sem pagamento, para testar. Fica ligado só em desenvolvimento.
    PREMIUM_TEST_MODE: bool = True

    @property
    def origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    @property
    def database_url(self) -> str:
        """DATABASE_URL pronto para o SQLAlchemy.

        Aceita o formato que o Supabase mostra (postgres://...) e liga o SSL quando o
        banco é do Supabase, para a senha e os dados não passarem abertos pela internet.
        """
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if "supabase.co" in url or "supabase.com" in url:
            if "sslmode=" not in url:
                url += ("&" if "?" in url else "?") + "sslmode=require"
        return url

    @property
    def uses_supabase_storage(self) -> bool:
        return bool(self.SUPABASE_URL and self.SUPABASE_SERVICE_ROLE_KEY)

    @property
    def is_development(self) -> bool:
        return self.APP_ENV.lower() in ("development", "dev", "local")

    @property
    def premium_test_enabled(self) -> bool:
        return self.PREMIUM_TEST_MODE and self.is_development

    class Config:
        env_file = ".env"


# Chaves de exemplo que nunca podem ir para produção: com elas, qualquer um cria logins falsos.
_PLACEHOLDER_KEYS = {"change-me-in-production", "your-super-secret-key-change-in-production", ""}

settings = Settings()

_weak_key = (
    settings.SECRET_KEY in _PLACEHOLDER_KEYS
    or settings.SECRET_KEY.startswith("gere-com")  # texto de exemplo do .env.example
    or len(settings.SECRET_KEY) < 32
)
if not settings.is_development and _weak_key:
    raise RuntimeError(
        "SECRET_KEY inseguro. Defina no .env uma chave aleatória com 32+ caracteres "
        "(por exemplo: python -c \"import secrets; print(secrets.token_hex(32))\")."
    )
