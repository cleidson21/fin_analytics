import uuid
from datetime import datetime

from sqlalchemy import select, update, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.application.ports.i_user_repository import IUserRepository
from backend.domain.entities.user import User
from backend.infrastructure.persistence.mappers.user_mapper import UserMapper
from backend.infrastructure.persistence.models.user import UserModel


class SQLAlchemyUserRepository(IUserRepository):
    """
    Implementação concreta do IUserRepository usando SQLAlchemy 2.x e AsyncSession.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, user: User) -> User:
        user_model = UserMapper.to_orm(user)
        self._session.add(user_model)
        return user

    async def get_by_id(self, id: uuid.UUID) -> User | None:
        stmt = select(UserModel).where(UserModel.id == id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return UserMapper.to_domain(model) if model else None

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(UserModel).where(UserModel.email == email)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return UserMapper.to_domain(model) if model else None

    async def update(self, user: User) -> User:
        user_model = UserMapper.to_orm(user)
        await self._session.merge(user_model)
        return user

    async def update_last_login(self, id: uuid.UUID, at: datetime) -> None:
        stmt = update(UserModel).where(UserModel.id == id).values(last_login_at=at)
        await self._session.execute(stmt)

    async def security_version(self, id: uuid.UUID) -> int | None:
        available = await self._session.scalar(text(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='security_session_versions'"
        ))
        if available is None:
            return None
        value = await self._session.scalar(text(
            "SELECT version FROM security_session_versions WHERE user_id=:user_id"
        ), {"user_id": id.hex})
        return 0 if value is None else int(value)
