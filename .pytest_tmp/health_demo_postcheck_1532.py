import hashlib,json,socket,sys
from pathlib import Path
from datetime import datetime
from backend.core.config import settings
from backend.application.services.local_ledger_scope import read_certificate,HEALTH_GOAL_BUDGET_READ
baseline=json.loads(Path('.pytest_tmp/health-observer-real-20261113T1532Z-baseline.json').read_text(encoding='utf8'))
unchanged={name: hashlib.sha256(Path(item['path']).read_bytes()).hexdigest()==item['sha256'] for name,item in baseline.items()}
assert all(unchanged.values())
assert not settings.PLANNING_HEALTH_READ_ONLY_ENABLED
assert not settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED
assert settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE is None
settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE=baseline['health']['path']
read_certificate(HEALTH_GOAL_BUDGET_READ)
read_certificate('read')
r=json.loads(Path('.pytest_tmp/health-observer-real-20261113T1532Z/session.json').read_text())
p=json.loads(Path('.pytest_tmp/health-observer-real-20261113T1532Z/process.json').read_text())
assert r['authorization_closed'] and p['process_ended'] and not p['forced_shutdown'] and not p['socket_connected_after_exit']
with socket.socket() as probe:
    refused=probe.connect_ex(('127.0.0.1',8084))!=0
assert refused
elapsed=(datetime.fromisoformat(r['ended_at'])-datetime.fromisoformat(r['started_at'])).total_seconds()
print(json.dumps({'unchanged_files':unchanged,'health_valid':True,'pierre_valid':True,'persistent_health_enabled':False,'persistent_issuance_enabled':False,'persistent_health_selection':False,'tcp_8084_refused':refused,'http_counts':r['methods'],'authorization_closed':True,'window_seconds':elapsed,'supervisor_seconds':(datetime.fromisoformat(p['supervisor_ended_at'])-datetime.fromisoformat(p['supervisor_started_at'])).total_seconds()}))

