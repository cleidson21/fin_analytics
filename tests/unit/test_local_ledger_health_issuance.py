"""V1 review/provenance and explicit Health issuance, using disposable data only."""
import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from test_goal_budget_certified_scope import certified_context, OWNER, PATH
from backend.application.services import local_ledger_scope as scope
from backend.core.config import settings
from backend.database.ledger_review_read_only import ledger_review_session
from scripts.certify_local_ledger import (
    envelope, issue_certificate, main, prepare_review, reviewed_facts,
    verify_prepared_review, write_new,
)


PIERRE_CAPABILITIES = {'read', 'import', 'governance.write', 'history'}


def pierre_anchor(fixture):
    with fixture.sessions() as db:
        cert = issue_certificate(db, fixture.review, days=1, capabilities=PIERRE_CAPABILITIES)
    Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).write_text(json.dumps(envelope(cert)))
    return cert


def approved_draft(fixture):
    with ledger_review_session(f'sqlite:///{fixture.path.as_posix()}') as db:
        review = prepare_review(db)
    review['connection_evidence'] = 'Synthetic owner explicitly confirmed connection'
    review['account_confirmations'] = [{**a, 'evidence':'Synthetic owner explicitly confirmed account'}
                                       for a in review['inventory']['accounts']]
    return review


def reseal(review):
    facts = reviewed_facts(review)
    metadata = review['preparation']
    metadata['inventory_digest'] = scope.fingerprint('local-ledger-review-v1', facts)
    metadata['proof'] = scope.fingerprint('local-ledger-review-preparation-v1',
        {'inventory':facts, 'prepared_at':metadata['prepared_at']})


def test_draft_is_verified_pending_and_existing_artifact_is_preserved(certified_context,tmp_path):
    fixture=certified_context
    target=tmp_path/'new-review.json'
    old=fixture.certificate.read_bytes()
    before=fixture.snapshot()
    with ledger_review_session(f'sqlite:///{fixture.path.as_posix()}') as db:
        review=prepare_review(db)
        assert db.connection().connection.driver_connection.in_transaction
        assert db.execute(text('PRAGMA query_only')).scalar_one()==1
    write_new(target,review)
    assert verify_prepared_review(json.loads(target.read_text())).version==1
    assert review['connection_evidence']=='PENDING OWNER REVIEW'
    assert all(a['evidence']=='PENDING OWNER REVIEW' for a in review['account_confirmations'])
    assert 'approved' not in review and 'approved' not in review['preparation']
    assert main(['verify-review','--review',str(target)])==0
    with pytest.raises(FileExistsError):
        write_new(target,review)
    assert fixture.snapshot()==before and fixture.certificate.read_bytes()==old


@pytest.mark.parametrize('field',['prepared_at','inventory_digest','proof'])
def test_provenance_tampering_is_refused(certified_context,field):
    review=approved_draft(certified_context)
    review['preparation'][field]='invalid-synthetic-proof'
    with pytest.raises(ValueError):
        verify_prepared_review(review)


def test_explicit_operational_controls_issue_only_a_synthetic_exclusive_health_certificate(certified_context,monkeypatch,tmp_path):
    fixture=certified_context
    anchor=pierre_anchor(fixture)
    old=Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).read_bytes()
    generation=fixture.marker.read_bytes()
    target=tmp_path/'future-health.json'
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE',str(target))
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED',True)
    review=approved_draft(fixture)
    before=fixture.snapshot()
    with ledger_review_session(f'sqlite:///{fixture.path.as_posix()}',certificate=anchor) as db:
        cert=issue_certificate(db,review,days=1,capabilities={scope.HEALTH_GOAL_BUDGET_READ},
                               authorize_operational_health=True)
    write_new(target,envelope(cert))
    assert scope.read_certificate(scope.HEALTH_GOAL_BUDGET_READ)==cert
    assert scope.read_certificate().capabilities==PIERRE_CAPABILITIES
    assert cert.capabilities=={scope.HEALTH_GOAL_BUDGET_READ}
    assert Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).read_bytes()==old
    assert fixture.marker.read_bytes()==generation and fixture.snapshot()==before


@pytest.mark.parametrize('case',['disabled','ledger-disabled','pending-connection','pending-account','no-provenance',
    'wrong-bank','wrong-installation','wrong-generation','wrong-user','wrong-digest',
    'wrong-universe','bad-lifetime','mixed-capability','unknown-capability','existing-target'])
def test_operational_issuance_denies_inconsistent_or_unapproved_reviews(certified_context,monkeypatch,tmp_path,case):
    fixture=certified_context
    anchor=pierre_anchor(fixture)
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE',str(tmp_path/'future-health.json'))
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED',case!='disabled')
    review=approved_draft(fixture)
    capabilities={scope.HEALTH_GOAL_BUDGET_READ}
    days=1
    fields={'wrong-bank':'database_identity','wrong-installation':'installation_id',
            'wrong-generation':'generation','wrong-user':'user_id'}
    if case in fields:
        review[fields[case]]=str(uuid4())
        reseal(review)
    elif case=='ledger-disabled': monkeypatch.setattr(settings,'LOCAL_LEDGER_ENABLED',False)
    elif case=='pending-connection': review['connection_evidence']='PENDING OWNER REVIEW'
    elif case=='pending-account': review['account_confirmations'][0]['evidence']='PENDING OWNER REVIEW'
    elif case=='no-provenance': review.pop('preparation')
    elif case=='wrong-digest':
        review['inventory']['legacy_identity_digest']='0'*64
        reseal(review)
    elif case=='wrong-universe':
        review['inventory']['accounts'][0]['external_id']='other-synthetic-account'
        reseal(review)
    elif case=='bad-lifetime': days=31
    elif case=='mixed-capability': capabilities.add('read')
    elif case=='unknown-capability': capabilities.add('health.unknown')
    elif case=='existing-target': Path(settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE).write_text('preserve')
    before=fixture.snapshot()
    old=Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).read_bytes()
    with ledger_review_session(f'sqlite:///{fixture.path.as_posix()}',certificate=anchor) as db:
        with pytest.raises((ValueError,KeyError,scope.LedgerScopeDenied)):
            issue_certificate(db,review,days=days,capabilities=capabilities,
                              authorize_operational_health=True)
    assert fixture.snapshot()==before and Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).read_bytes()==old


def test_configuration_flag_alone_cannot_authorize_operational_issuance(certified_context,monkeypatch):
    from backend.database import disposable
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED',True)
    def refuse_unregistered_destination(*args,**kwargs):
        raise RuntimeError('Synthetic operational policy boundary')
    monkeypatch.setattr(disposable,'require_disposable_sqlite_url',refuse_unregistered_destination)
    with certified_context.sessions() as db:
        with pytest.raises(RuntimeError):
            issue_certificate(db,certified_context.review,days=1,capabilities={scope.HEALTH_GOAL_BUDGET_READ})


@pytest.mark.parametrize('case',['missing-health','bad-health','health-points-to-pierre','pierre-points-to-health'])
def test_consumer_selection_has_no_fallback_or_cross_purpose_authority(certified_context,monkeypatch,case):
    fixture=certified_context
    anchor=pierre_anchor(fixture)
    if case=='missing-health': monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE',None)
    elif case=='bad-health': fixture.certificate.write_text('{}')
    elif case=='health-points-to-pierre':
        monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE',settings.LOCAL_LEDGER_CERTIFICATE_FILE)
    else: monkeypatch.setattr(settings,'LOCAL_LEDGER_CERTIFICATE_FILE',str(fixture.certificate))
    with fixture.sessions() as db:
        if case=='pierre-points-to-health':
            with pytest.raises(scope.LedgerScopeDenied): scope.resolve_scope(db,OWNER,'read')
            # Shared configuration is now explicitly refused by both consumers.
            with pytest.raises(scope.LedgerScopeDenied):
                scope.resolve_scope(db,OWNER,scope.HEALTH_GOAL_BUDGET_READ)
        else:
            assert scope.resolve_scope(db,OWNER,'read')==anchor
            with pytest.raises(scope.LedgerScopeDenied): scope.resolve_scope(db,OWNER,scope.HEALTH_GOAL_BUDGET_READ)
    assert fixture.client.get(PATH,headers=fixture.headers).status_code==403
    assert fixture.calls==[]


@pytest.mark.parametrize('sql',['SELECT amount FROM transactions','SELECT hashed_password FROM users',
    'SELECT after_json FROM governance_audit_log','UPDATE users SET last_login_at=NULL',
    'CREATE TABLE forbidden(value)',"ATTACH ':memory:' AS forbidden",'PRAGMA query_only=OFF'])
def test_review_reader_rejects_financial_values_and_writes(certified_context,sql):
    before=certified_context.snapshot()
    with ledger_review_session(f'sqlite:///{certified_context.path.as_posix()}') as db:
        with pytest.raises(DatabaseError): db.execute(text(sql))
    assert certified_context.snapshot()==before


def test_synthetic_operational_cli_preserves_pierre_and_requires_both_confirmations(certified_context,monkeypatch,tmp_path):
    fixture = certified_context
    pierre_anchor(fixture)
    old = Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).read_bytes()
    target = tmp_path/'future-health.json'
    monkeypatch.setattr(settings,'DATABASE_URL',f'sqlite:///{fixture.path.as_posix()}')
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE',str(target))
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED',True)
    review = tmp_path/'approved-synthetic-review.json'
    write_new(review,approved_draft(fixture))
    arguments = ['certify','--review',str(review),'--days','1','--capability',scope.HEALTH_GOAL_BUDGET_READ,
                 '--authorize-operational-health-issuance']
    assert main(arguments)==1
    assert not target.exists()
    assert main(arguments+['--confirm-reviewed-accounts','--confirm-reviewed-connection'])==0
    assert scope.read_certificate(scope.HEALTH_GOAL_BUDGET_READ).capabilities=={scope.HEALTH_GOAL_BUDGET_READ}
    assert Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).read_bytes()==old


def test_operational_confirmation_cannot_rotate_generation(certified_context):
    before = certified_context.marker.read_bytes()
    assert main(['revoke','--authorize-operational-health-issuance'])==1
    assert certified_context.marker.read_bytes()==before


def test_review_snapshot_remains_consistent_when_synthetic_writer_commits(certified_context):
    import sqlite3
    fixture = certified_context
    writer = sqlite3.connect(fixture.path)
    writer.execute('PRAGMA journal_mode=WAL')
    writer.execute('PRAGMA wal_autocheckpoint=0')
    writer.execute("UPDATE accounts SET name='Synthetic WAL'")
    writer.commit()
    try:
        with ledger_review_session(f'sqlite:///{fixture.path.as_posix()}') as db:
            assert len(db.execute(text('SELECT provider FROM accounts')).all())==1
            writer.execute("INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','later','Synthetic later','BANK')")
            writer.commit()
            review = prepare_review(db)
            assert len(review['inventory']['accounts'])==1
        with ledger_review_session(f'sqlite:///{fixture.path.as_posix()}') as db:
            assert len(prepare_review(db)['inventory']['accounts'])==2
    finally:
        writer.close()


@pytest.mark.parametrize('action',['prepare','certify'])
def test_final_snapshot_failure_publishes_no_review_or_certificate(certified_context,monkeypatch,tmp_path,action):
    from contextlib import contextmanager
    from scripts import certify_local_ledger as issuer
    fixture = certified_context
    pierre_anchor(fixture)
    review = tmp_path/'review.json'
    target = tmp_path/'future-health.json'
    monkeypatch.setattr(settings,'DATABASE_URL',f'sqlite:///{fixture.path.as_posix()}')
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE',str(target))
    monkeypatch.setattr(settings,'LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED',True)
    if action=='certify':
        write_new(review,approved_draft(fixture))

    @contextmanager
    def reject_final_invariant(*args,**kwargs):
        with ledger_review_session(*args,**kwargs) as db:
            yield db
            raise RuntimeError('Synthetic final snapshot failure')
    monkeypatch.setattr(issuer,'ledger_review_session',reject_final_invariant)
    arguments = [action,'--review',str(review)]
    if action=='certify':
        arguments += ['--capability',scope.HEALTH_GOAL_BUDGET_READ,'--days','1',
                      '--authorize-operational-health-issuance',
                      '--confirm-reviewed-accounts','--confirm-reviewed-connection']
    assert main(arguments)==1
    assert not target.exists()
    if action=='prepare':
        assert not review.exists()


@pytest.mark.parametrize('health_purpose',[False,True])
def test_legacy_first_review_bootstrap_does_not_grant_health_authority(certified_context,monkeypatch,tmp_path,health_purpose):
    from backend.database import disposable
    fixture = certified_context
    target = tmp_path/'initial-review.json'
    missing_certificate = tmp_path/'not-yet-issued.json'
    monkeypatch.setattr(settings,'DATABASE_URL',f'sqlite:///{fixture.path.as_posix()}')
    monkeypatch.setattr(settings,'LOCAL_LEDGER_CERTIFICATE_FILE',str(missing_certificate))
    monkeypatch.setattr(settings,'PLANNING_HEALTH_READ_ONLY_ENABLED',False)

    def simulate_unregistered_operator_database(*args,**kwargs):
        raise RuntimeError('Synthetic non-disposable policy classification')
    monkeypatch.setattr(disposable,'require_disposable_sqlite_url',simulate_unregistered_operator_database)
    arguments = ['prepare','--review',str(target)]
    if health_purpose:
        arguments += ['--capability',scope.HEALTH_GOAL_BUDGET_READ]
    assert main(arguments)==(1 if health_purpose else 0)
    assert target.exists() == (not health_purpose)
    assert not missing_certificate.exists()
    if target.exists():
        assert json.loads(target.read_text())['connection_evidence']=='PENDING OWNER REVIEW'
