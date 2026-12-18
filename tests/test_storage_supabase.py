"""Confere o envio de fotos para o Supabase Storage sem precisar de uma conta de verdade.

Roda dentro do container:  docker compose exec api python tests/test_storage_supabase.py
As chamadas ao Supabase são trocadas por respostas falsas e o teste confere o que foi pedido.
"""
import io
import sys

import httpx
from PIL import Image

from app.core.config import settings
from app.services import storage

settings.SUPABASE_URL = "https://exemplo.supabase.co"
settings.SUPABASE_SERVICE_ROLE_KEY = "chave-secreta-de-teste"
calls = []
bucket_state = {"exists": False, "public": False}


def fake(method):
    def handler(*args, **kwargs):
        url = args[1] if method == "REQUEST" else args[0]
        verb = args[0] if method == "REQUEST" else method
        calls.append((verb, url, kwargs))
        headers = kwargs.get("headers", {})
        assert headers.get("apikey") == "chave-secreta-de-teste", "faltou a chave"
        if url.endswith("/storage/v1/bucket/family-photos"):
            if not bucket_state["exists"]:
                return httpx.Response(400, json={"error": "Bucket not found"})
            return httpx.Response(200, json={"id": "family-photos", "public": bucket_state["public"]})
        if url.endswith("/storage/v1/bucket"):
            bucket_state["exists"] = True
            assert kwargs["json"]["public"] is False, "o bucket tem que ser privado"
            return httpx.Response(200, json={"name": "family-photos"})
        if "/object/sign/" in url:
            return httpx.Response(200, json={"signedURL": "/object/sign/family-photos/family/x.jpg?token=abc"})
        if "/object/family-photos/" in url:
            return httpx.Response(200, json={"Key": "family-photos/x"})
        if verb == "DELETE":
            return httpx.Response(200, json=[])
        return httpx.Response(404)
    return handler


storage.httpx.get = fake("GET")
storage.httpx.post = fake("POST")
storage.httpx.request = fake("REQUEST")

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASSOU' if ok else 'FALHOU'}  {name} {detail}")


buf = io.BytesIO()
Image.new("RGB", (64, 64), (200, 50, 50)).save(buf, format="JPEG")

ref, key = storage.upload_photo(buf.getvalue())
check("Foto vai para o Supabase e o banco guarda só a marca", ref.startswith("supabase://family-photos/family/") and key.startswith("family/"), ref)
created = [c for c in calls if c[1].endswith("/storage/v1/bucket")]
check("O bucket é criado privado na primeira foto", len(created) == 1)
uploaded = [c for c in calls if "/object/family-photos/" in c[1]]
check("A foto é enviada como JPEG", uploaded and uploaded[0][2]["headers"]["Content-Type"] == "image/jpeg")

link = storage.photo_link(ref, key)
check("O app recebe um link assinado e temporário", link == "https://exemplo.supabase.co/storage/v1/object/sign/family-photos/family/x.jpg?token=abc", link)

check("Fotos antigas (pasta uploads) continuam com o link de sempre", storage.photo_link("http://localhost:8000/uploads/a.jpg", "a.jpg") == "http://localhost:8000/uploads/a.jpg")

storage.delete_photo(key, ref)
deleted = [c for c in calls if c[0] == "DELETE"]
check("Apagar o familiar apaga a foto no Supabase", deleted and deleted[0][2]["json"] == {"prefixes": [key]})

# Um bucket que alguém deixou público é recusado.
storage._bucket_ready = False
bucket_state["public"] = True
try:
    storage.upload_photo(buf.getvalue())
    check("Bucket público é recusado", False)
except storage.StorageError as e:
    check("Bucket público é recusado", "público" in str(e), str(e))

# Chave de arquivo tentando sair da pasta de uploads não apaga nada.
check("delete_photo local não sai da pasta uploads", storage.delete_photo("../../etc/passwd") is None)

failed = results.count(False)
print(f"-- {len(results) - failed}/{len(results)} passaram")
sys.exit(1 if failed else 0)
