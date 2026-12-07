from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.family_member import FamilyMember
from app.schemas.family import FamilyMemberOut
from app.services.storage import upload_photo, delete_photo, photo_link, InvalidImage, StorageError

router = APIRouter(prefix="/family", tags=["Familiares"])


def _out(member: FamilyMember) -> FamilyMemberOut:
    # A foto sai com um link que o app consegue abrir (temporário, se estiver no Supabase).
    return FamilyMemberOut(
        id=member.id,
        name=member.name,
        relation=member.relation,
        photo_url=photo_link(member.photo_url, member.photo_key),
        created_at=member.created_at,
    )


@router.get("/", response_model=list[FamilyMemberOut])
def list_family(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    members = db.query(FamilyMember).filter(FamilyMember.user_id == current_user.id).all()
    return [_out(m) for m in members]


@router.post("/", response_model=FamilyMemberOut, status_code=201)
async def add_family_member(
    name: str = Form(..., min_length=1, max_length=120),
    relation: str = Form(..., min_length=1, max_length=60),
    photo: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not name.strip():
        raise HTTPException(400, "Digite o nome do familiar.")

    # Lê no máximo 5MB + 1 byte: o suficiente para saber se passou do limite.
    file_bytes = await photo.read(5 * 1024 * 1024 + 1)
    try:
        # Fora do laço principal: tratar a foto e enviar ao Supabase leva um tempinho.
        url, key = await run_in_threadpool(upload_photo, file_bytes)
    except InvalidImage as e:
        raise HTTPException(400, str(e))
    except StorageError as e:
        raise HTTPException(503, str(e))

    member = FamilyMember(
        user_id=current_user.id,
        name=name.strip(),
        relation=relation.strip(),
        photo_url=url,
        photo_key=key,
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return await run_in_threadpool(_out, member)


@router.delete("/{member_id}", status_code=204)
def delete_family_member(
    member_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member = db.query(FamilyMember).filter(
        FamilyMember.id == member_id,
        FamilyMember.user_id == current_user.id,
    ).first()
    if not member:
        raise HTTPException(404, "Familiar não encontrado")
    if member.photo_key:
        delete_photo(member.photo_key, member.photo_url)
    db.delete(member)
    db.commit()
