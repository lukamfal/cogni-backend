from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, password_fingerprint
from app.core import kv, rate_limit
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserLogin, UserOut, TokenOut
from app.services import password_reset

router = APIRouter(prefix="/auth", tags=["Autenticação"])


def _ip(request: Request) -> str:
    return request.client.host if request.client else "desconhecido"


def _token_for(user: User) -> str:
    return create_access_token(str(user.id), pwh=password_fingerprint(user.hashed_password))


# Cadastros por IP por hora: impede alguém de criar milhares de contas falsas.
# Em desenvolvimento o limite é alto, porque os testes automáticos criam muitas contas.
MAX_REGISTERS_PER_HOUR = 1000 if settings.is_development else 10


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: UserCreate, request: Request, db: Session = Depends(get_db)):
    if kv.incr(f"register:ip:{_ip(request)}", 3600) > MAX_REGISTERS_PER_HOUR:
        raise HTTPException(status_code=429, detail="Muitos cadastros feitos daqui. Tente de novo mais tarde.")
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="E-mail já cadastrado")

    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=UserRole(payload.role),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=_token_for(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    ip = _ip(request)
    if rate_limit.is_blocked(payload.email, ip):
        raise HTTPException(
            status_code=429,
            detail="Muitas tentativas de entrar. Espere 15 minutos e tente de novo.",
        )

    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        rate_limit.register_failure(payload.email, ip)
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos")

    rate_limit.clear(payload.email)
    return TokenOut(access_token=_token_for(user), user=UserOut.model_validate(user))


# ---------- Esqueci a senha ----------
class ForgotIn(BaseModel):
    email: EmailStr


class VerifyIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=5, max_length=5, pattern=r"^\d{5}$")


class ResetIn(BaseModel):
    reset_token: str = Field(max_length=2000)
    new_password: str = Field(min_length=6, max_length=128)


@router.post("/forgot-password", status_code=202)
def forgot_password(payload: ForgotIn, request: Request, db: Session = Depends(get_db)):
    """Manda um código de 5 dígitos. A resposta é sempre a mesma, exista a conta ou não."""
    user = db.query(User).filter(User.email == payload.email).first()
    password_reset.request_code(user, payload.email, _ip(request))
    return {"detail": "Se esse e-mail tiver uma conta, enviamos um código de 5 números para ele."}


@router.post("/verify-reset-code")
def verify_reset_code(payload: VerifyIn, request: Request, db: Session = Depends(get_db)):
    # Limite por IP, além das 5 tentativas por código.
    if kv.incr(f"pwreset:verify:{_ip(request)}", 3600) > 30:
        raise HTTPException(429, "Muitas tentativas. Espere um pouco e tente de novo.")
    user = db.query(User).filter(User.email == payload.email).first()
    try:
        token = password_reset.verify_code(user, payload.email, payload.code)
    except password_reset.TooManyAttempts:
        raise HTTPException(429, "Muitas tentativas erradas. Peça um código novo.")
    if not token:
        raise HTTPException(400, "Código errado ou vencido. Confira o e-mail e tente de novo.")
    return {"reset_token": token}


@router.post("/reset-password")
def reset_password(payload: ResetIn, db: Session = Depends(get_db)):
    data = password_reset.read_reset_token(payload.reset_token)
    if not data:
        raise HTTPException(400, "O prazo para trocar a senha acabou. Peça um código novo.")
    user_id, old_pwh = data
    user = db.query(User).filter(User.id == user_id).first()
    # O token vale uma vez só: se a senha já mudou, ele não serve mais.
    if not user or password_fingerprint(user.hashed_password) != old_pwh:
        raise HTTPException(400, "O prazo para trocar a senha acabou. Peça um código novo.")
    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    rate_limit.clear(user.email)
    return {"detail": "Senha nova criada com sucesso."}
