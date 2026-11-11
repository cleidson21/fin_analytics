"""Phase-level observation on synthetic WAL; no claim of OS lock tracing.

Reusable without change under a future independently verified SQLite candidate.
"""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import struct

from sqlalchemy import text

from test_goal_budget_certified_scope import certified_context
from test_health_read_only_wal import wal_context
from backend.database import health_read_only


def capture(path):
    output = {}
    for suffix in ('', '-wal', '-shm'):
        p = Path(str(path)+suffix)
        data = p.read_bytes()
        meta = p.stat()
        output[suffix] = {'exists':p.exists(),'size':len(data),'sha256':sha256(data).hexdigest(),
                         'mtime_ns':meta.st_mtime_ns}
        if suffix == '-shm': output[suffix]['bytes'] = data
    return output


def transition(before, after):
    first, second = before['-shm']['bytes'], after['-shm']['bytes']
    offsets = [i for i,(a,b) in enumerate(zip(first,second)) if a != b]
    return {'main_changed':before['']['sha256'] != after['']['sha256'],
            'wal_changed':before['-wal']['sha256'] != after['-wal']['sha256'],
            'shm_changed':first != second,'shm_changed_offsets':offsets,
            'read_marks_before':list(struct.unpack_from('=5I',first,100)),
            'read_marks_after':list(struct.unpack_from('=5I',second,100)),
            'sizes_before':{k:v['size'] for k,v in before.items()},
            'sizes_after':{k:v['size'] for k,v in after.items()},
            'mtime_changed':{k:before[k]['mtime_ns'] != after[k]['mtime_ns'] for k in before}}


def test_idle_writer_reader_phases_and_repeat_sessions(wal_context, monkeypatch, record_property):
    f = wal_context
    phases = [('before_open',capture(f.path))]
    connect = health_read_only.aiosqlite.connect
    async def observe_open(*args,**kwargs):
        connection = await connect(*args,**kwargs)
        phases.append(('driver_open',capture(f.path)))
        return connection
    monkeypatch.setattr(health_read_only.aiosqlite,'connect',observe_open)
    async def read():
        async with health_read_only.health_read_only_session(f.url) as db:
            phases.append(('begin_before_select',capture(f.path)))
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'Committed in WAL'
            phases.append(('after_select',capture(f.path)))
        phases.append(('after_close',capture(f.path)))
        for _ in range(3):
            async with health_read_only.health_read_only_session(f.url) as db:
                assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'Committed in WAL'
        phases.append(('after_repeated_sessions',capture(f.path)))
    asyncio.run(read())
    # The writer remains idle throughout this interval: unlike the separate
    # checkpoint experiment, changes here are bounded to the reader's activity.
    transitions = [{'from':a,'to':b,**transition(x,y)}
                   for (a,x),(b,y) in zip(phases,phases[1:])]
    assert all(not t['main_changed'] and not t['wal_changed'] for t in transitions)
    assert any(t['shm_changed'] for t in transitions)
    assert all(set(t['shm_changed_offsets']) <= set(range(100,120)) for t in transitions)
    record_property('shm_reader_phases',json.dumps(transitions))
    record_property('shm_reader_snapshots',json.dumps([
        {'phase':name,'files':{suffix:{k:v for k,v in info.items() if k != 'bytes'}
                             for suffix,info in snapshot.items()}}
        for name,snapshot in phases]))
    print('SHM_READER_PHASES',json.dumps(transitions))


def test_writer_and_checkpoint_changes_are_separate(wal_context, record_property):
    f = wal_context
    before = capture(f.path)
    f.writer.execute("UPDATE users SET name='Writer only change'")
    f.writer.commit()
    committed = capture(f.path)
    checkpoint = f.writer.execute('PRAGMA wal_checkpoint(PASSIVE)').fetchone()
    after = capture(f.path)
    observations = {'writer_commit':transition(before,committed),
                    'writer_checkpoint':transition(committed,after),
                    'checkpoint_result':checkpoint}
    assert observations['writer_commit']['wal_changed']
    assert observations['writer_checkpoint']['main_changed']
    assert f.writer.execute('PRAGMA integrity_check').fetchone() == ('ok',)
    record_property('shm_writer_phases',json.dumps(observations))
    record_property('shm_writer_snapshots',json.dumps([
        {'phase':name,'files':{suffix:{k:v for k,v in info.items() if k != 'bytes'}
                             for suffix,info in snapshot.items()}}
        for name,snapshot in [('before_writer',before),('after_commit',committed),('after_checkpoint',after)]]))
    print('SHM_WRITER_PHASES',json.dumps(observations))
