"""Bounded process memory only. No provider, audit sink or financial reader."""
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets
from threading import RLock


class RetrievalError(Exception):
    def __init__(self, code, status):
        self.code, self.status = code, status


class ApprovedLabResponses:
    def __init__(self, *, capacity=128, ttl=timedelta(minutes=10), clock=None):
        if capacity < 1 or not timedelta(0) < ttl <= timedelta(minutes=10):
            raise ValueError("Invalid ephemeral limits")
        self.capacity, self.ttl = capacity, ttl
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self._entries = OrderedDict()
        self._key = secrets.token_bytes(32)
        self._lock = RLock()

    def _mac(self, owner, payload):
        return hmac.new(self._key, owner.encode() + b'\0' + payload, hashlib.sha256).digest()

    def put(self, owner, response, *, operation_id, audit_reference):
        if (response.get('status') != 'APPROVED' or response.get('validation') != 'VALIDATED'
                or response.get('model_id') != 'models/gemini-3.5-flash-lite'
                or response.get('fixture_version') != 'synthetic.planning.fixture-v1'
                or response.get('sources') != ['synthetic.planning.fixture-v1']
                or not operation_id or not audit_reference):
            raise ValueError('Only backend-approved laboratory results')
        now = self.clock()
        data = {**response, 'operation_id': operation_id, 'audit_reference': audit_reference,
                'approved_at': now.isoformat(), 'expires_at': (now+self.ttl).isoformat()}
        payload = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        with self._lock:
            for user, entry in list(self._entries.items()):
                if entry[0] <= now: del self._entries[user]
            self._entries.pop(owner, None)
            while len(self._entries) >= self.capacity: self._entries.popitem(last=False)
            self._entries[owner] = (now+self.ttl, payload, self._mac(owner, payload))
        return json.loads(payload)

    def latest(self, owner):
        with self._lock:
            entry = self._entries.get(owner)
            if entry is None: raise RetrievalError('LAB_RESPONSE_NOT_FOUND', 404)
            expires, payload, mac = entry
            if not hmac.compare_digest(mac, self._mac(owner, payload)):
                self._entries.pop(owner)
                raise RetrievalError('LAB_RESPONSE_INVALID', 503)
            if self.clock() >= expires:
                self._entries.pop(owner)
                raise RetrievalError('LAB_RESPONSE_EXPIRED', 410)
            for user, other in list(self._entries.items()):
                if other[0] <= self.clock(): del self._entries[user]
            result = json.loads(payload)
            if datetime.fromisoformat(result['expires_at']) != expires:
                raise RetrievalError('LAB_RESPONSE_INVALID', 503)
            return result


approved_lab_responses = ApprovedLabResponses()
