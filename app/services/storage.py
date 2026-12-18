"""Fotos dos familiares.

- Desenvolvimento: ficam na pasta uploads/ e são servidas pela própria API.
- Site publicado (SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY): vão para o Storage do
  Supabase, num bucket PRIVADO. Ninguém abre a foto pelo endereço direto; a API entrega
  um link assinado que vale por pouco tempo (SIGNED_URL_SECONDS), só para o dono.
"""
import io
import logging
import os
import uuid
from urllib.parse import quote

import httpx
from PIL import Image, UnidentifiedImageError

from app.core.config import settings

log = logging.getLogger(__name__)

UPLOAD_DIR = "/app/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAX_BYTES = 5 * 1024 * 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
# Evita "bombas" de imagem: arquivos pequenos que viram imagens gigantes na memória.
Image.MAX_IMAGE_PIXELS = 40_000_000

# Marca guardada no banco no lugar do link, quando a foto está no Supabase.
SUPABASE_PREFIX = "supabase://"


class InvalidImage(ValueError):
    """O arquivo enviado não é uma foto aceita. A mensagem pode ser mostrada ao usuário."""


class StorageError(RuntimeError):
    """Não foi possível guardar ou apagar a foto no Supabase."""


def _open_image(file_bytes: bytes) -> Image.Image:
    if len(file_bytes) > MAX_BYTES:
        raise InvalidImage("Foto muito grande. Máximo 5MB.")
    # O tipo informado pelo navegador pode ser falso, então o conteúdo é conferido aqui.
    try:
        probe = Image.open(io.BytesIO(file_bytes))
        probe.verify()
        img = Image.open(io.BytesIO(file_bytes))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError, ValueError):
        raise InvalidImage("O arquivo não é uma foto válida. Use JPG, PNG ou WebP.")
    if img.format not in ALLOWED_FORMATS:
        raise InvalidImage("Formato de imagem inválido. Use JPG, PNG ou WebP.")
    return img


# ---------- Supabase Storage ----------
def _sb_headers(content_type: str | None = None) -> dict:
    key = settings.SUPABASE_SERVICE_ROLE_KEY
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def _sb_url(path: str) -> str:
    return f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/{path}"


_bucket_ready = False


def _ensure_bucket() -> None:
    """Cria o bucket privado na primeira foto, se ainda não existir."""
    global _bucket_ready
    if _bucket_ready:
        return
    bucket = settings.SUPABASE_BUCKET
    r = httpx.get(_sb_url(f"bucket/{quote(bucket)}"), headers=_sb_headers(), timeout=10)
    if r.status_code == 200:
        if r.json().get("public"):
            # Um bucket público deixaria qualquer um abrir as fotos pelo endereço.
            raise StorageError(f"O bucket '{bucket}' do Supabase está público. Deixe-o privado.")
        _bucket_ready = True
        return
    r = httpx.post(
        _sb_url("bucket"),
        headers=_sb_headers("application/json"),
        json={
            "id": bucket, "name": bucket, "public": False,
            "file_size_limit": MAX_BYTES,
            "allowed_mime_types": ["image/jpeg", "image/png"],
        },
        timeout=10,
    )
    if r.status_code not in (200, 201) and "already exists" not in r.text.lower():
        log.error("Supabase: não criou o bucket (%s): %s", r.status_code, r.text[:200])
        raise StorageError("Não foi possível preparar o armazenamento de fotos.")
    _bucket_ready = True


def _sb_upload(key: str, data: bytes, content_type: str) -> None:
    _ensure_bucket()
    r = httpx.post(
        _sb_url(f"object/{quote(settings.SUPABASE_BUCKET)}/{quote(key)}"),
        headers={**_sb_headers(content_type), "x-upsert": "false", "cache-control": "3600"},
        content=data,
        timeout=20,
    )
    if r.status_code not in (200, 201):
        log.error("Supabase: falha ao enviar foto (%s): %s", r.status_code, r.text[:200])
        raise StorageError("Não foi possível guardar a foto. Tente de novo.")


def _sb_delete(key: str) -> None:
    r = httpx.request(
        "DELETE",
        _sb_url(f"object/{quote(settings.SUPABASE_BUCKET)}"),
        headers=_sb_headers("application/json"),
        json={"prefixes": [key]},
        timeout=10,
    )
    if r.status_code not in (200, 204):
        log.warning("Supabase: foto %s não foi apagada (%s)", key, r.status_code)


def _sb_signed_url(key: str) -> str | None:
    try:
        r = httpx.post(
            _sb_url(f"object/sign/{quote(settings.SUPABASE_BUCKET)}/{quote(key)}"),
            headers=_sb_headers("application/json"),
            json={"expiresIn": settings.SIGNED_URL_SECONDS},
            timeout=10,
        )
    except httpx.HTTPError:
        log.warning("Supabase: sem conexão para assinar a foto %s", key)
        return None
    if r.status_code != 200:
        log.warning("Supabase: não assinou a foto %s (%s)", key, r.status_code)
        return None
    signed = r.json().get("signedURL") or r.json().get("signedUrl")
    return _sb_url(signed.lstrip("/")) if signed else None


# ---------- uso pela API ----------
def upload_photo(file_bytes: bytes, folder: str = "family") -> tuple[str, str]:
    """Guarda a foto e devolve (referência para o banco, chave do arquivo)."""
    img = _open_image(file_bytes)
    img.thumbnail((800, 800), Image.LANCZOS)

    # A foto é sempre regravada: isso também apaga dados escondidos, como a localização (EXIF).
    if img.format == "PNG" or img.mode in ("RGBA", "LA", "P"):
        fmt, ext, mime = "PNG", "png", "image/png"
    else:
        fmt, ext, mime = "JPEG", "jpg", "image/jpeg"
        img = img.convert("RGB")
    key = f"{folder}/{uuid.uuid4()}.{ext}"

    buffer = io.BytesIO()
    img.save(buffer, format=fmt, quality=85)
    data = buffer.getvalue()

    if settings.uses_supabase_storage:
        _sb_upload(key, data, mime)
        return f"{SUPABASE_PREFIX}{settings.SUPABASE_BUCKET}/{key}", key

    path = os.path.join(UPLOAD_DIR, key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    url = f"{settings.PUBLIC_BASE_URL.rstrip('/')}/uploads/{key}"
    return url, key


def photo_link(stored: str | None, key: str | None) -> str | None:
    """Link que o app usa para mostrar a foto. Fotos do Supabase ganham um link temporário."""
    if not stored:
        return None
    if stored.startswith(SUPABASE_PREFIX):
        if not key or not settings.uses_supabase_storage:
            return None
        return _sb_signed_url(key)
    return stored


def delete_photo(key: str, stored: str | None = None) -> None:
    if (stored or "").startswith(SUPABASE_PREFIX):
        if settings.uses_supabase_storage:
            try:
                _sb_delete(key)
            except httpx.HTTPError:
                log.warning("Supabase: sem conexão para apagar a foto %s", key)
        return
    # Fotos locais: a chave nunca sai da pasta de uploads.
    path = os.path.realpath(os.path.join(UPLOAD_DIR, key))
    if path.startswith(os.path.realpath(UPLOAD_DIR) + os.sep) and os.path.exists(path):
        os.remove(path)
