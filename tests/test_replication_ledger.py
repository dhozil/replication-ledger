import hashlib
import json

import pytest
from types import SimpleNamespace

OWNER = b'\x33' * 20
URL = 'https://example.org/replication-report.txt'
SOURCE_URL = 'https://example.org/original-study.txt'
CLAIM = 'A short daily walk improves the measured sleep score in adults.'
PROTOCOL = 'Repeat the registered 8-week protocol, measure the same score, and report sample size and effect direction.'
SOURCE = ('Original study: adults assigned to daily walking showed a positive change in the same sleep score.').encode()
EVIDENCE = ('replication: 8 weeks, 120 adult participants, same sleep score; '
            'reported effect direction positive and consistent with the registered claim.').encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def contract(direct_vm, direct_deploy):
    direct_vm.sender = OWNER
    return direct_deploy('contracts/replication_ledger.py')


def setup_review(vm, answer, monkeypatch):
    from genlayer import gl
    vm.clear_mocks()
    docs = {SOURCE_URL: SOURCE, URL: EVIDENCE}
    monkeypatch.setattr(gl.nondet.web, 'get', lambda url: SimpleNamespace(status=200, body=docs[url]))
    vm.mock_llm('Assess whether the submitted replication report', json.dumps(answer))


def register(contract, study_id='sleep-study', url=URL, digest=None, source_url=SOURCE_URL, source_digest=None):
    contract.register_study(study_id, CLAIM, PROTOCOL, source_url, source_digest or sha(SOURCE),
                            url, digest or sha(EVIDENCE))


def test_replicated_assessment_is_recorded(contract, direct_vm, monkeypatch):
    register(contract)
    setup_review(direct_vm, {'status': 'replicated', 'note': 'Same outcome under the protocol.'}, monkeypatch)
    assert contract.review('sleep-study') == 'replicated'
    record = contract.get_study(OWNER, 'sleep-study')
    assert record['reviewed'] is True
    assert record['finding'] == 'Consensus assessment: replicated'
    assert contract.is_replicated(OWNER, 'sleep-study') is True


def test_registration_validation_and_single_review(contract, direct_vm, monkeypatch):
    with direct_vm.expect_revert('public HTTPS'):
        register(contract, url='http://example.org/report')
    with direct_vm.expect_revert('64 hexadecimal'):
        contract.register_study('bad-hash', CLAIM, PROTOCOL, SOURCE_URL, sha(SOURCE), URL, 'bad')
    register(contract)
    with direct_vm.expect_revert('already exists'):
        register(contract)
    setup_review(direct_vm, {'status': 'inconclusive', 'note': 'Insufficient detail.'}, monkeypatch)
    contract.review('sleep-study')
    assert contract.is_replicated(OWNER, 'sleep-study') is False
    with direct_vm.expect_revert('already reviewed'):
        contract.review('sleep-study')


def test_hash_mismatch_preserves_pending_study(contract, direct_vm, monkeypatch):
    register(contract, digest='0' * 64)
    setup_review(direct_vm, {'status': 'replicated', 'note': 'Should not run.'}, monkeypatch)
    with direct_vm.expect_revert('committed SHA-256'):
        contract.review('sleep-study')
    assert contract.get_study(OWNER, 'sleep-study')['reviewed'] is False


def test_original_source_hash_mismatch_preserves_pending_study(contract, direct_vm, monkeypatch):
    register(contract, source_digest='0' * 64)
    setup_review(direct_vm, {'status': 'replicated', 'note': 'Should not run.'}, monkeypatch)
    with direct_vm.expect_revert('committed SHA-256'):
        contract.review('sleep-study')
    assert contract.get_study(OWNER, 'sleep-study')['reviewed'] is False


@pytest.mark.parametrize('answer', [None, [], {'status': 'confirmed', 'note': 'yes'},
                                    {'status': 'replicated'},
                                    {'status': 'partial', 'note': ''}])
def test_malformed_assessment_does_not_settle(contract, direct_vm, answer, monkeypatch):
    register(contract)
    setup_review(direct_vm, answer, monkeypatch)
    with direct_vm.expect_revert('LLM_ERROR'):
        contract.review('sleep-study')
    assert contract.get_study(OWNER, 'sleep-study')['reviewed'] is False


def test_validator_rechecks_evidence_and_compares_status(contract, direct_vm, monkeypatch):
    from genlayer import gl
    register(contract)
    setup_review(direct_vm, {'status': 'replicated', 'note': 'Outcome matches.'}, monkeypatch)
    contract.review('sleep-study')
    _, validator, leader_result = direct_vm._captured_validators[-1]
    assert validator(gl.vm.Return(leader_result))
    changed = dict(leader_result)
    changed['status'] = 'not_reproduced'
    assert not validator(gl.vm.Return(changed))
    assert not validator(None)


def test_submitter_scoped_ids_and_review_authorization(contract, direct_vm, monkeypatch):
    register(contract)
    outsider = b'\x44' * 20
    direct_vm.sender = outsider
    with direct_vm.expect_revert('Unknown study'):
        contract.review('sleep-study')
    with direct_vm.expect_revert('Unknown study'):
        contract.get_study(outsider, 'sleep-study')
    register(contract)
    setup_review(direct_vm, {'status': 'inconclusive', 'note': 'Source support is unclear.'}, monkeypatch)
    assert contract.review('sleep-study') == 'inconclusive'
    assert contract.get_study(OWNER, 'sleep-study')['reviewed'] is False
    assert contract.get_study(outsider, 'sleep-study')['reviewed'] is True

