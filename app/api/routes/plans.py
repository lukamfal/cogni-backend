"""Planos: Grátis e Premium.

Ainda não há pagamento. Em desenvolvimento (PREMIUM_TEST_MODE), dá para
ativar e cancelar o Premium sem pagar, para testar. Em produção essas rotas
ficam fechadas até existir um pagamento de verdade.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.game_session import GameType
from app.models.user import User, UserRole
from app.schemas.user import UserOut

router = APIRouter(prefix="/plans", tags=["Planos"])

FREE, PREMIUM = "free", "premium"
# Jogos que só quem tem Premium pode jogar. Os próximos jogos especiais entram aqui.
PREMIUM_GAMES = {GameType.RACE, GameType.TUG, GameType.PIRATE, GameType.BUTTERFLY}


def is_premium(user: User) -> bool:
    return user.plan == PREMIUM


def require_game_access(user: User, game: GameType) -> None:
    if game in PREMIUM_GAMES and not is_premium(user):
        raise HTTPException(403, "Este jogo faz parte do plano Premium.")


@router.get("")
def list_plans(current_user: User = Depends(get_current_user)):
    return {
        "current": current_user.plan,
        "premium_games": sorted(g.value for g in PREMIUM_GAMES),
        "test_mode": settings.premium_test_enabled,
    }


def _require_test_mode(user: User) -> None:
    if not settings.premium_test_enabled:
        raise HTTPException(404, "Não encontrado")
    if user.role != UserRole.ELDER:
        raise HTTPException(400, "O plano é para quem joga.")


@router.post("/test/activate", response_model=UserOut)
def activate_test(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_test_mode(current_user)
    current_user.plan = PREMIUM
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/test/cancel", response_model=UserOut)
def cancel_test(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_test_mode(current_user)
    current_user.plan = FREE
    db.commit()
    db.refresh(current_user)
    return current_user
