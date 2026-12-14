import bcrypt

from backend.application.ports.i_password_hasher import IPasswordHasher


class PasswordHasher(IPasswordHasher):
    """
    Serviço de infraestrutura para criptografia de senhas usando bcrypt.
    Totalmente independente de Frameworks, Domain e Banco de dados.
    """

    def hash_password(self, password: str) -> str:
        """
        Gera o hash de uma senha em texto plano.
        """
        encoded = password.encode("utf-8")
        if len(encoded) > 72:
            raise ValueError("Password exceeds bcrypt's UTF-8 byte limit")
        return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Verifica se a senha plana corresponde ao hash armazenado.
        """
        encoded = plain_password.encode("utf-8")
        if len(encoded) > 72:
            return False
        return bcrypt.checkpw(
            encoded,
            hashed_password.encode("utf-8")
        )
