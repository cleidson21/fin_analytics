"""Explicit pytest plugin for offline Gemini regressions: -p gemini_mock_isolation.

Load before root conftest. Never read the checkout .env or ambient provider keys.
The SDK still runs over the tests' real MockTransport; native networking is denied.
"""
import os
import socket
import sys
import threading

import httpx
import pytest
from pydantic_settings import BaseSettings

_settings_init = BaseSettings.__init__
_blocked = 0
_wakeup = threading.local()


def _isolated_settings(self, *args, **kwargs):
    kwargs['_env_file'] = None
    _settings_init(self, *args, **kwargs)


def pytest_load_initial_conftests(early_config, parser, args):
    BaseSettings.__init__ = _isolated_settings
    for name in tuple(os.environ):
        if name.startswith(('GOOGLE_', 'GEMINI_', 'OPENAI_')):
            os.environ.pop(name)
    os.environ.update(
        JWT_SECRET='synthetic-gemini-regression-jwt-key-not-operational',
        PIERRE_API_KEY='', LOCAL_LEDGER_ENABLED='false',
        LOCAL_LEDGER_CERTIFICATE_FILE='', LOCAL_LEDGER_INSTALLATION_FILE='',
        LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE='', LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED='false',
        PLANNING_HEALTH_READ_ONLY_ENABLED='false', PLANNING_GEMINI_LAB_ENABLED='false')


def _deny(*args, **kwargs):
    global _blocked
    _blocked += 1
    raise AssertionError('Unexpected network in offline Gemini regression')


def _audit(event, arguments):
    if event in {'socket.connect', 'socket.getaddrinfo'}:
        if (event == 'socket.connect' and getattr(_wakeup, 'active', False)
                and isinstance(arguments[1], tuple) and arguments[1][0] == '127.0.0.1'):
            return
        _deny()


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def offline_sdk_transport(monkeypatch):
    original_pair, original_connect = socket.socketpair, socket.socket.connect

    def local_wakeup(*args, **kwargs):
        # Windows asyncio's synchronous wakeup socketpair is the only socket I/O.
        _wakeup.active = True
        try:
            with monkeypatch.context() as internal:
                internal.setattr(socket.socket, 'connect', original_connect)
                return original_pair(*args, **kwargs)
        finally:
            _wakeup.active = False

    monkeypatch.setattr(socket, 'socketpair', local_wakeup)
    monkeypatch.setattr(socket.socket, 'connect', _deny)
    monkeypatch.setattr(socket.socket, 'connect_ex', _deny)
    monkeypatch.setattr(socket, 'create_connection', _deny)
    monkeypatch.setattr(socket, 'getaddrinfo', _deny)
    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', _deny)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, 'handle_async_request', _deny)


def pytest_sessionfinish(session, exitstatus):
    reporter = session.config.pluginmanager.get_plugin('terminalreporter')
    if reporter:
        reporter.write_line(f'Offline Gemini guard: {_blocked} unexpected network attempts')
    if _blocked:
        session.exitstatus = 1


def pytest_unconfigure(config):
    BaseSettings.__init__ = _settings_init
