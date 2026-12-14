import hashlib, json, os, sqlite3, sys
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

def deny_sqlite(event, args):
    if event == 'sqlite3.connect':
        raise RuntimeError('No SQLite connection permitted in metadata preflight')
sys.addaudithook(deny_sqlite)
from backend.core.config import settings
from backend.application.services.local_ledger_scope import read_certificate, HEALTH_GOAL_BUDGET_READ
assert sqlite3.sqlite_version == '3.54.1'
assert not settings.PLANNING_HEALTH_READ_ONLY_ENABLED
assert not settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED
assert settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE is None
selected = Path(os.environ['LOCALAPPDATA']) / 'FinAnalytics/security/personal-ledger/health-issuance-20261112T144941Z-03694f47/health-certificate-v1.json'
settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE = str(selected)
health = read_certificate(HEALTH_GOAL_BUDGET_READ)
pierre = read_certificate('read')
paths = { 'health': selected, 'pierre': Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE), 'installation': Path(settings.LOCAL_LEDGER_INSTALLATION_FILE), 'configuration': Path('.env') }
proof = { name: {'path': str(path.resolve()), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()} for name,path in paths.items() }
Path('.pytest_tmp/health-observer-real-20261113T1532Z-baseline.json').write_text(json.dumps(proof), encoding='utf8')
print(json.dumps({'preflight':'passed','utc_now':datetime.now(timezone.utc).isoformat(), 'python':sys.version.split()[0], 'sqlite':sqlite3.sqlite_version, 'health_certificate_valid':True, 'exclusive_health_capability':health.capabilities == {HEALTH_GOAL_BUDGET_READ}, 'expires_bahia':health.expires_at.astimezone(ZoneInfo('America/Bahia')).isoformat(), 'pierre_valid':True, 'health_enabled_persistent':False, 'issuance_enabled_persistent':False, 'health_selection_persistent':False, 'sqlite_connections':0}))

