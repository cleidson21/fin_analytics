from pathlib import Path
for name in ['frontend/src/app/wealth-intelligence/fire/page.tsx','frontend/src/app/wealth-intelligence/planning/components/ProjectionCapability.tsx','frontend/src/app/wealth-intelligence/TransientAnalysisContext.tsx']:
 p=Path(name)
 s=p.read_bytes().decode('utf8','surrogateescape')
 s=''.join(bytes([ord(c)-0xdc00]).decode('cp1252') if 0xdc80<=ord(c)<=0xdcff else c for c in s)
 p.write_text(s,encoding='utf8')
