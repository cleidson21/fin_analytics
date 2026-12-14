from datetime import datetime

from backend.application.commands.authenticate_user_command import AuthenticateUserCommand
from backend.application.dtos.auth_token_dto import AuthTokenDTO
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.exceptions.invalid_credentials_error import InvalidCredentialsError
from backend.application.exceptions.user_not_found_error import UserNotFoundError
from backend.application.ports.i_jwt_service import IJWTService
from backend.application.ports.i_password_hasher import IPasswordHasher
from backend.application.ports.i_user_repository import IUserRepository

# Equalize the password-verification path for an unknown account.
from backend.infrastructure.security.password_hasher import PasswordHasher
_DUMMY_PASSWORD_HASH = PasswordHasher().hash_password("nonexistent-login-account")


class AuthenticateUserUseCase:
    """
    Caso de Uso: Autenticar Usuário (UC-01).
    Responsável por validar as credenciais e gerar os tokens de acesso.
    """

    def __init__(
        self,
        user_repository: IUserRepository,
        password_hasher: IPasswordHasher,
        jwt_service: IJWTService,
    ) -> None:
        self._user_repository = user_repository
        self._password_hasher = password_hasher
        self._jwt_service = jwt_service

    async def execute(self, command: AuthenticateUserCommand, *, read_only_scope: str | None = None,
                      read_only_session_id: str | None = None,
                      read_only_expires_at: datetime | None = None) -> AuthTokenDTO:
        # Buscar usuário pelo email
        user = await self._user_repository.get_by_email(command.email)
        if not user:
            self._password_hasher.verify_password(command.password, _DUMMY_PASSWORD_HASH)
            raise UserNotFoundError()

        # Verificar se o usuário está ativo
        # Validar senha utilizando IPasswordHasher
        is_password_valid = self._password_hasher.verify_password(
            plain_password=command.password,
            hashed_password=user.hashed_password
        )
        if not is_password_valid:
            raise InvalidCredentialsError()
        if not user.is_active or not user.is_verified:
            raise InvalidCredentialsError()

        # Atualizar last_login através do IUserRepository
        last_login = user.last_login_at
        if read_only_scope is None:
            last_login = datetime.utcnow()
            await self._user_repository.update_last_login(id=user.id, at=last_login)

        # Gerar Access Token utilizando IJWTService
        version_reader = getattr(self._user_repository, "security_version", None)
        security_version = await version_reader(user.id) if version_reader is not None else None
        version_kwargs = {"security_version": security_version} if security_version is not None else {}
        if read_only_scope is None:
            access_token = self._jwt_service.create_access_token(user_id=str(user.id), **version_kwargs)
        elif read_only_session_id is None:
            access_token = self._jwt_service.create_access_token(user_id=str(user.id), scope=read_only_scope, **version_kwargs)
        else:
            access_token = self._jwt_service.create_access_token(user_id=str(user.id), scope=read_only_scope,
                                                               session_id=read_only_session_id,
                                                               expires_at=read_only_expires_at, **version_kwargs)

        # Gerar Refresh Token
        refresh_token = self._jwt_service.create_refresh_token(user_id=str(user.id), **version_kwargs) if read_only_scope is None else ''

        # Decodificar token apenas para extrair a validade exata (exp - iat)
        decoded = self._jwt_service.decode_token(access_token)
        expires_in = int(decoded["exp"]) - int(decoded["iat"])

        # Montar UserResponseDTO
        user_response = UserResponseDTO(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
            last_login_at=last_login
        )

        # Montar AuthTokenDTO
        return AuthTokenDTO(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=expires_in,
            user=user_response
        )
