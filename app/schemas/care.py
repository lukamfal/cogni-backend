from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

from app.models.care_link import CareLinkStatus
from app.schemas.game import GameSessionOut
from app.schemas.health import HealthLogOut, HealthSummary


class CareRequestCreate(BaseModel):
    elder_email: EmailStr


class FollowingOut(BaseModel):
    """Para quem acompanha: um pedido ou uma pessoa acompanhada."""
    id: int
    status: CareLinkStatus
    elder_email: str
    elder_id: Optional[int]     # só depois de permitido
    elder_name: Optional[str]   # só depois de permitido
    created_at: Optional[datetime]
    accepted_at: Optional[datetime]


class IncomingRequestOut(BaseModel):
    """Para quem joga: alguém pedindo para acompanhar."""
    id: int
    caregiver_name: str
    caregiver_email: str
    created_at: Optional[datetime]


class FollowerOut(BaseModel):
    """Para quem joga: quem já acompanha."""
    id: int
    caregiver_name: str
    caregiver_email: str
    accepted_at: Optional[datetime]


class ScoreSummary(BaseModel):
    total_sessions: int
    total_points: int
    streak_days: int


class ElderFamilyMember(BaseModel):
    """Familiar cadastrado por quem joga (sem a foto)."""
    name: str
    relation: str


class ElderOverview(BaseModel):
    """O que quem acompanha consegue ver de quem joga.

    Pensado também para um médico ou cuidador profissional: traz o perfil, todos os
    jogos recentes e o registro de saúde dos últimos 30 dias, com remédios e observações.
    """
    elder_id: int
    elder_name: str
    elder_email: str
    plan: str
    member_since: Optional[datetime]
    following_since: Optional[datetime]
    summary: ScoreSummary
    recent_sessions: list[GameSessionOut]
    health_summary: HealthSummary
    health_week: list[HealthLogOut]
    health_history: list[HealthLogOut]
    family: list[ElderFamilyMember]
