"""Repository-dotenv-only credentials for the explicit Gemini laboratory."""
from dataclasses import dataclass, field
import hmac
from io import StringIO
import os
from pathlib import Path
import stat

from dotenv import dotenv_values
from dotenv.parser import parse_stream

from backend.application.ai_runtime.errors import AIContractError, AIErrorCode

_ROOT_DOTENV = Path(__file__).resolve().parents[3] / '.env'


def gemini_lab_child_environment():
    """Return a child-only environment. Parent and Windows registry stay intact."""
    return {name: value for name, value in os.environ.items()
            if not name.upper().startswith(('GOOGLE_', 'GEMINI_'))}


def _identity(info):
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size


def _read_root_key():
    try:
        before = _ROOT_DOTENV.lstat()
        if (not stat.S_ISREG(before.st_mode) or _ROOT_DOTENV.is_symlink()
                or getattr(before, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024)):
            raise ValueError
        with _ROOT_DOTENV.open('r', encoding='utf-8-sig') as stream:
            opened = os.fstat(stream.fileno())
            text = stream.read()
            after = os.fstat(stream.fileno())
        if not _identity(before) == _identity(opened) == _identity(after) == _identity(_ROOT_DOTENV.lstat()):
            raise ValueError
        bindings = tuple(parse_stream(StringIO(text)))
        names = [binding.key for binding in bindings if binding.key and binding.key.upper() == 'GEMINI_API_KEY']
        if any(binding.error for binding in bindings) or names != ['GEMINI_API_KEY']:
            raise ValueError
        key = dotenv_values(stream=StringIO(text), interpolate=False).get('GEMINI_API_KEY')
        if type(key) is not str or not key.strip() or key != key.strip() or '${' in key:
            raise ValueError
        return key, _identity(after)
    except (OSError, UnicodeError, ValueError):
        raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED) from None


@dataclass(frozen=True)
class GeminiLabCredential:
    api_key: str = field(repr=False)
    _file_identity: tuple = field(repr=False)
    source: str = field(default='ROOT_DOTENV_GEMINI_API_KEY', init=False)

    def require_current_source(self):
        current, identity = _read_root_key()
        if identity != self._file_identity or not hmac.compare_digest(current, self.api_key):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)


def load_root_gemini_lab_credential():
    key, identity = _read_root_key()
    return GeminiLabCredential(key, identity)
