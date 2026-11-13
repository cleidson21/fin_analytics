"""Supervise the official Health CLI with a preconfigured child environment.

The certificate path is supplied through LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE.
Receipts contain HTTP metadata only. Request/response bodies are never inspected.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

CONTEXT = '/api/v1/planning/goals/budget-context'


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def save_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value), encoding='utf8')
    temporary.replace(path)


def force_stop_owned_tree(process):
    if process.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        process.kill()
    process.wait(timeout=5)


def child(args):
    # The parent sets these before creating Python, including when an observer
    # dependency imports configuration earlier than the official CLI.
    if (os.environ.get('PLANNING_HEALTH_READ_ONLY_ENABLED') != 'true'
            or os.environ.get('LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED') != 'false'):
        return 1
    descriptor = os.environ.get('FINANALYTICS_DISPOSABLE_ROOT')
    disposable_connections = 0
    if descriptor:
        from backend.database.disposable import adopt_disposable_root, require_disposable_sqlite_path
        adopt_disposable_root(descriptor)
        def protect_database(event, values):
            nonlocal disposable_connections
            if event == 'sqlite3.connect':
                require_disposable_sqlite_path(values[0])
                disposable_connections += 1
        sys.addaudithook(protect_database)

    import uvicorn
    state = {'phase': 'bootstrap', 'methods': {}, 'statuses': [], 'head_statuses': {},
             'environment_health_enabled': True, 'environment_issuance_enabled': False}
    lock = threading.RLock()
    receipt = args.receipt_dir / 'session.json'
    def publish(**changes):
        with lock:
            state.update(changes)
            if descriptor:
                state['sqlite_connections'] = disposable_connections
            save_json(receipt, state)
    publish()

    def run_observed(app, **options):
        from backend.core.config import settings
        permit = app.state.health_operational_session
        server = None
        finished = threading.Event()
        def stop():
            permit.close()
            if server is not None:
                server.should_exit = True

        async def observed(scope, receive, send):
            if scope['type'] != 'http':
                return await app(scope, receive, send)
            method, path = scope['method'], scope['path']
            financial = method == 'GET' and path == CONTEXT
            authentication = method == 'POST' and path == CONTEXT + '/session'
            if path == CONTEXT or authentication:
                with lock:
                    state['methods'][method] = state['methods'].get(method, 0) + 1
                    publish()
            if financial and (state['methods']['GET'] > 1
                    or scope.get('query_string') != b'as_of_date=2026-11-12'):
                publish(violation='duplicate_or_unapproved_GET')
                with lock:
                    state['statuses'].append({'method': 'GET', 'status': 503})
                    publish()
                stop()
                await send({'type': 'http.response.start', 'status': 503, 'headers': []})
                return await send({'type': 'http.response.body', 'body': b''})

            async def observe_send(message):
                if message['type'] == 'http.response.start':
                    status = message['status']
                    with lock:
                        if financial or authentication:
                            state['statuses'].append({'method': method, 'status': status})
                        elif method == 'HEAD' and path == CONTEXT:
                            key = str(status)
                            state['head_statuses'][key] = state['head_statuses'].get(key, 0) + 1
                        publish()
                    if (financial or authentication) and status != 200:
                        publish(stop_reason='http_error')
                        stop()
                await send(message)
            await app(scope, receive, observe_send)

        def supervise_child():
            while not finished.wait(0.2):
                if (args.receipt_dir / 'stop').exists():
                    publish(stop_reason='stop_request')
                    stop()
                    return
                if time.monotonic() >= permit.monotonic_deadline - 3:
                    publish(stop_reason='window_deadline')
                    stop()
                    return
                if server.started and not state.get('socket_ready'):
                    publish(phase='active', socket_ready=True, socket_ready_at=utc_now())

        publish(phase='starting', started_at=utc_now(),
                effective_health_enabled=settings.PLANNING_HEALTH_READ_ONLY_ENABLED,
                effective_issuance_enabled=settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED)
        server = uvicorn.Server(uvicorn.Config(observed, **options, timeout_graceful_shutdown=1))
        watcher = threading.Thread(target=supervise_child, daemon=True)
        watcher.start()
        try:
            server.run()
        finally:
            stop()
            finished.set()
            watcher.join(timeout=1)
            publish(phase='closed', ended_at=utc_now(), authorization_closed=permit.closed)

    uvicorn.run = run_observed
    from scripts.start_health_read_only import main as official_main
    result = official_main(['--authorize-operational-health-session', '--certificate-file',
        os.environ['LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE'], '--minutes', str(args.minutes), '--port', str(args.port)])
    if state['phase'] == 'bootstrap':
        publish(phase='startup_refused', ended_at=utc_now())
    return result or (1 if state.get('violation') or state.get('stop_reason') == 'http_error' else 0)


def supervise(args):
    if not args.authorize_operational_health_session:
        raise ValueError('Explicit session authorization required')
    certificate = Path(os.environ.get('LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE', ''))
    if not certificate.is_absolute():
        raise ValueError('An absolute certificate selection is required in the process environment')
    with socket.socket() as available:
        available.bind(('127.0.0.1', args.port))
    args.receipt_dir.mkdir(parents=True, exist_ok=False)
    environment = os.environ.copy()
    environment.update(PLANNING_HEALTH_READ_ONLY_ENABLED='true',
        LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED='false', PYTHONUNBUFFERED='1')
    repository = Path(__file__).resolve().parents[1]
    environment['PYTHONPATH'] = str(repository) + os.pathsep + environment.get('PYTHONPATH', '')
    command = [sys.executable, str(Path(__file__).resolve()), '--child', '--authorize-operational-health-session',
               '--minutes', str(args.minutes),
               '--port', str(args.port), '--receipt-dir', str(args.receipt_dir)]
    deadline = time.monotonic() + args.minutes * 60
    started = utc_now()
    process = subprocess.Popen(command, cwd=repository, env=environment,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    forced = False
    try:
        while process.poll() is None:
            if time.monotonic() >= deadline - 5:
                (args.receipt_dir / 'stop').touch(exist_ok=True)
            if time.monotonic() >= deadline:
                forced = True
                # Emergency only, scoped to the still-running owned process tree.
                force_stop_owned_tree(process)
                break
            time.sleep(0.1)
    finally:
        if process.poll() is None:
            (args.receipt_dir / 'stop').touch(exist_ok=True)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                forced = True
                force_stop_owned_tree(process)
        connected = False
        try:
            with socket.create_connection(('127.0.0.1', args.port), timeout=0.5):
                connected = True
        except OSError:
            pass
        result = {'supervisor_started_at': started, 'supervisor_ended_at': utc_now(),
                  'returncode': process.returncode, 'forced_shutdown': forced,
                  'process_ended': process.poll() is not None, 'socket_connected_after_exit': connected}
        save_json(args.receipt_dir / 'process.json', result)
        print(json.dumps(result), flush=True)
    return process.returncode or (1 if connected or forced else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorize-operational-health-session', action='store_true')
    parser.add_argument('--minutes', type=int, choices=range(1, 16), default=5)
    parser.add_argument('--port', type=int, default=8084)
    parser.add_argument('--receipt-dir', type=Path, required=True)
    parser.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (not args.authorize_operational_health_session or not args.receipt_dir.is_absolute()
            or not 1024 <= args.port <= 65535):
        parser.error('Explicit authorization, absolute receipt directory and valid local port required')
    return child(args) if args.child else supervise(args)


if __name__ == '__main__':
    raise SystemExit(main())
