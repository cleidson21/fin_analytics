"""New admin bootstrapping has no public default credential."""

import pytest

from backend.infrastructure.bootstrap.bootstrap_admin import BootstrapAdmin


class Repository:
    def __init__(self, existing=None):
        self.existing = existing
        self.created = []

    async def get_by_email(self, email):
        assert email == "admin"
        return self.existing

    async def create(self, user):
        self.created.append(user)


@pytest.mark.asyncio
async def test_bootstrap_requires_explicit_secret_for_new_install(monkeypatch):
    monkeypatch.delenv("FINANALYTICS_BOOTSTRAP_PASSWORD", raising=False)
    repository = Repository()
    with pytest.raises(RuntimeError, match="Secure bootstrap password"):
        await BootstrapAdmin(repository).execute()
    assert repository.created == []


@pytest.mark.asyncio
async def test_bootstrap_preserves_existing_owner_without_new_secret(monkeypatch):
    monkeypatch.delenv("FINANALYTICS_BOOTSTRAP_PASSWORD", raising=False)
    repository = Repository(existing=object())
    await BootstrapAdmin(repository).execute()
    assert repository.created == []
