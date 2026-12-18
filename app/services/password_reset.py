"""Esqueci a senha: código de 5 dígitos por e-mail, depois uma senha nova.

- O código vale 15 minutos e aceita no máximo 5 tentativas.
- Só o hash do código fica guardado (no Redis).
- Pedir um código nunca revela se o e-mail tem conta.
- Limites de envio por e-mail e por IP, para ninguém usar o app para mandar e-mails em massa.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Optional

import jwt
from jwt import PyJWTError as JWTError

from app.core import kv
from app.core.config import settings
from app.core.security import ALGORITHM, password_fingerprint
from app.models.user import User
from app.services.email import send_email

CODE_TTL = 15 * 60
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = 60          # segundos entre um envio e outro para o mesmo e-mail
MAX_SENDS_PER_EMAIL = 5       # por hora
MAX_SENDS_PER_IP = 10         # por hora
RESET_TOKEN_MINUTES = 10


class TooManyAttempts(Exception):
    pass


def _hash(email: str, code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def request_code(user: Optional[User], email: str, ip: str) -> None:
    """Gera e envia o código se a conta existir e os limites permitirem. Não diz nada a quem pediu."""
    email = email.lower()
    if kv.incr(f"pwreset:ip:{ip}", 3600) > MAX_SENDS_PER_IP:
        return
    if user is None or not user.is_active:
        return
    if kv.get(f"pwreset:cooldown:{email}"):
        return
    if kv.incr(f"pwreset:sends:{email}", 3600) > MAX_SENDS_PER_EMAIL:
        return

    code = f"{secrets.randbelow(100_000):05d}"
    kv.set(f"pwreset:code:{email}", f"{_hash(email, code)}:0", CODE_TTL)
    kv.set(f"pwreset:cooldown:{email}", "1", RESEND_COOLDOWN)

    first = user.name.split(" ")[0]
    send_email(
        to=email,
        subject=f"Seu código do CogniMente: {code}",
        text=f"Olá, {first}!\n\nSeu código para criar uma senha nova é: {code}\n\n"
             "Ele vale por 15 minutos. Se não foi você que pediu, pode ignorar este e-mail.",
        html=(
            f"<div style=\"font-family:Arial,sans-serif;max-width:460px;margin:auto;color:#1f2a22\">"
            f"<h2 style=\"color:#1a6b3c\">CogniMente</h2>"
            f"<p>Olá, {first}!</p><p>Seu código para criar uma senha nova é:</p>"
            f"<p style=\"font-size:32px;font-weight:bold;letter-spacing:8px;background:#f6efe2;"
            f"padding:16px;text-align:center;border-radius:12px\">{code}</p>"
            f"<p>Ele vale por <b>15 minutos</b>.</p>"
            f"<p style=\"color:#8a8471;font-size:13px\">Se não foi você que pediu, pode ignorar este e-mail. Sua senha continua a mesma.</p></div>"
        ),
    )


def verify_code(user: Optional[User], email: str, code: str) -> Optional[str]:
    """Confere o código. Se estiver certo, devolve um token curto para trocar a senha."""
    email = email.lower()
    key = f"pwreset:code:{email}"
    stored = kv.get(key)
    if not stored or user is None:
        return None
    digest, attempts = stored.rsplit(":", 1)
    attempts = int(attempts) + 1
    if attempts > MAX_ATTEMPTS:
        kv.delete(key)
        raise TooManyAttempts()
    if not hmac.compare_digest(digest, _hash(email, code.strip())):
        kv.set(key, f"{digest}:{attempts}", CODE_TTL)
        if attempts >= MAX_ATTEMPTS:
            kv.delete(key)
            raise TooManyAttempts()
        return None
    kv.delete(key)
    payload = {
        "sub": str(user.id),
        "purpose": "password_reset",
        # Vale para uma troca só: depois que a senha muda, este token deixa de servir.
        "pwh": password_fingerprint(user.hashed_password),
        "exp": datetime.utcnow() + timedelta(minutes=RESET_TOKEN_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def read_reset_token(token: str) -> Optional[tuple[int, str]]:
    """(id do usuário, marca da senha antiga) se o token for válido para trocar senha."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None
    if payload.get("purpose") != "password_reset":
        return None
    try:
        return int(payload["sub"]), str(payload["pwh"])
    except (KeyError, ValueError):
        return None
