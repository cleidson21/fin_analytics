import time
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.database import get_db_session
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.security.password_hasher import PasswordHasher

from backend.application.commands.authenticate_user_command import AuthenticateUserCommand
from backend.application.use_cases.authenticate_user import AuthenticateUserUseCase
from backend.api.dependencies.auth import resolve_authenticate_user
from backend.application.exceptions.invalid_credentials_error import InvalidCredentialsError
from backend.application.exceptions.user_not_found_error import UserNotFoundError
from backend.application.exceptions.unauthorized_error import UnauthorizedError

router = APIRouter(prefix="/auth", tags=["Authentication"])

class LoginRequest(BaseModel):
    email: str
    password: str

@router.post("/login")
async def login(
    request: LoginRequest,
    use_case: AuthenticateUserUseCase = Depends(resolve_authenticate_user)
):
    command = AuthenticateUserCommand(email=request.email, password=request.password)
    try:
        result = await use_case.execute(command)
        return result
    except (InvalidCredentialsError, UserNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas"
        )
    except UnauthorizedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro interno do servidor"
        )


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str
    new_password: str
    confirmation: str


@router.get("/password-change/availability")
async def password_change_availability(
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, bool]:
    available = await session.scalar(text(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='security_session_versions'"
    ))
    return {"available": available is not None}


@router.post("/password-change", status_code=204)
async def change_password(
    body: PasswordChangeRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    available = await session.scalar(text(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='security_session_versions'"
    ))
    if available is None:
        raise HTTPException(503, detail="Alteração de senha indisponível")
    if body.new_password != body.confirmation:
        raise HTTPException(422, detail="Confirmação divergente")
    if not (12 <= len(body.new_password.encode("utf-8")) <= 72) or not body.new_password.strip():
        raise HTTPException(422, detail="Nova senha inválida")

    now = int(time.time())
    attempts = await session.scalar(text(
        "INSERT INTO security_password_attempts(user_id,attempts,window_started_at) "
        "VALUES (:user_id,1,:now) ON CONFLICT(user_id) DO UPDATE SET "
        "attempts=CASE WHEN :now-window_started_at>=900 THEN 1 ELSE attempts+1 END, "
        "window_started_at=CASE WHEN :now-window_started_at>=900 THEN :now ELSE window_started_at END "
        "RETURNING attempts"
    ), {"user_id": current_user.id.hex, "now": now})
    await session.commit()
    if attempts > 5:
        raise HTTPException(429, detail="Tente novamente mais tarde")

    user = await session.get(UserModel, current_user.id)
    if user is None or not PasswordHasher().verify_password(body.current_password, user.hashed_password):
        raise HTTPException(400, detail="Senha atual incorreta")
    if body.current_password == body.new_password:
        raise HTTPException(422, detail="Escolha uma nova senha")

    new_hash = PasswordHasher().hash_password(body.new_password)
    try:
        result = await session.execute(text(
            "UPDATE users SET hashed_password=:new_hash WHERE id=:user_id AND hashed_password=:old_hash"
        ), {"new_hash": new_hash, "user_id": current_user.id.hex, "old_hash": user.hashed_password})
        if result.rowcount != 1:
            await session.rollback()
            raise HTTPException(409, detail="Credenciais alteradas em outra sessão")
        await session.execute(text(
            "INSERT INTO security_session_versions(user_id, version) VALUES (:user_id, 1) "
            "ON CONFLICT(user_id) DO UPDATE SET version=version+1"
        ), {"user_id": current_user.id.hex})
        await session.execute(text(
            "INSERT INTO security_events(user_id, event, occurred_at) "
            "VALUES (:user_id, 'PASSWORD_CHANGED', :occurred_at)"
        ), {"user_id": current_user.id.hex, "occurred_at": datetime.now(timezone.utc).isoformat(timespec="microseconds")})
        await session.execute(text("DELETE FROM security_password_attempts WHERE user_id=:user_id"),
                              {"user_id": current_user.id.hex})
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        raise HTTPException(503, detail="Alteração de senha indisponível") from None
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
