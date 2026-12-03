"""Envio de e-mail pelo Resend (https://resend.com).

Sem RESEND_API_KEY no .env, nada é enviado. Em desenvolvimento, a mensagem
aparece no log do backend quando não há chave ou quando o Resend não aceita
o envio (por exemplo, o remetente de teste só entrega para o dono da conta),
para dar para testar localmente.
"""
import logging

import httpx

from app.core.config import settings

log = logging.getLogger("cognimente.email")


def _print_in_dev(to: str, subject: str, text: str) -> None:
    if settings.is_development:
        print(f"[email de teste] para {to} | {subject}\n{text}", flush=True)


def send_email(to: str, subject: str, html: str, text: str) -> bool:
    if not settings.RESEND_API_KEY:
        if not settings.is_development:
            log.error("RESEND_API_KEY não configurada: e-mail para %s não foi enviado", to)
        _print_in_dev(to, subject, text)
        return False
    try:
        r = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
            json={"from": settings.EMAIL_FROM, "to": [to], "subject": subject, "html": html, "text": text},
            timeout=10,
        )
        if r.status_code >= 400:
            log.error("Resend recusou o e-mail (%s): %s", r.status_code, r.text[:300])
            _print_in_dev(to, subject, text)
            return False
        return True
    except httpx.HTTPError as e:
        log.error("Falha ao falar com o Resend: %s", e)
        _print_in_dev(to, subject, text)
        return False
