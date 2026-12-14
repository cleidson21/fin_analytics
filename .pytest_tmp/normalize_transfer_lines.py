from pathlib import Path
for name in ['frontend/src/app/wealth-intelligence/fire/page.tsx','frontend/src/app/wealth-intelligence/planning/components/ProjectionCapability.tsx','frontend/src/app/wealth-intelligence/TransientAnalysisContext.tsx']:
 p=Path(name); b=p.read_bytes()
 while b'\r\r\n' in b: b=b.replace(b'\r\r\n',b'\r\n')
 p.write_bytes(b)
