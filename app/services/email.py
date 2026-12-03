"""Envio de e-mail pelo Resend (https://resend.com).

Sem RESEND_API_KEY no .env, nada é enviado: em desenvolvimento a mensagem
aparece no log do backend, para dar para testar sem conta no Resend.
"""
import logging

import httpx

from app.core.config import settings

log = logging.getLogger("cognimente.email")


def send_email(to: str, subject: str, html: str, text: str) -> bool:
    if not settings.RESEND_API_KEY:
        if settings.is_development:
            # Só em desenvolvimento: mostra o e-mail no log no lugar de enviar.
            print(f"[email de teste] para {to} | {subject}\n{text}", flush=True)
        else:
            log.error("RESEND_API_KEY não configurada: e-mail para %s não foi enviado", to)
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
            return False
        return True
    except httpx.HTTPError as e:
        log.error("Falha ao falar com o Resend: %s", e)
        return False
