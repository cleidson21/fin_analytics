"""Explicit, temporary loopback Health session. Never changes persistent settings."""
import argparse
import os
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorize-operational-health-session', action='store_true')
    parser.add_argument('--certificate-file', type=Path, required=True)
    parser.add_argument('--minutes', type=int, default=15, choices=range(1, 16))
    parser.add_argument('--port', type=int, default=8084)
    args = parser.parse_args(argv)
    if (not args.authorize_operational_health_session or not args.certificate_file.is_absolute()
            or not 1024 <= args.port <= 65535):
        parser.error('Explicit authorization, absolute private certificate path and local port required')
    # These values belong only to this dedicated process. The normal backend and
    # .env are untouched. A manual CLI opt-in is required on every new invocation.
    os.environ['LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE'] = str(args.certificate_file)
    os.environ['PLANNING_HEALTH_READ_ONLY_ENABLED'] = 'true'
    os.environ['LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED'] = 'false'
    from backend.api.health_read_only import create_health_session_app
    import uvicorn
    try:
        app = create_health_session_app(operator_authorized=True, minutes=args.minutes)
    except Exception:
        print('Health session refused. Verify local prerequisites privately.')
        return 1
    uvicorn.run(app, host='127.0.0.1', port=args.port, workers=1, access_log=False, log_level='warning')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
