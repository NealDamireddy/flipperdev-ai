"""Contract and verdict checks without a device or model."""
from copy import deepcopy
import hashlib
from pathlib import Path
import struct

import pytest

from flipper_hardware.device import FIRMWARE_COMMIT, _fap_name, fap_metadata
from flipper_hardware.errors import HarnessError
from flipper_hardware.policy import (
    CHECK_IDS, artifact_compatibility, evaluate_acceptance, pending_acceptance, validate_acceptance,
)

FAP = Path(__file__).parent / "fixtures/hw_verify_counter.fap"
REMOTE = "/ext/apps/Tools/hw_verify_required.fap"


def specification():
    return {"version": 2, "name": "Required contract", "fixture_roots": [],
            "app": {"artifact": "fixture.fap", "sha256": hashlib.sha256(FAP.read_bytes()).hexdigest(), "remote": REMOTE},
            "cleanup": {"files": [], "directories": [], "back_presses": 1},
            "case": {"version": 2, "name": "Counter", "steps": [
                {"id": "launch", "action": "launch", "args": {"remote": REMOTE}},
                {"id": "zero", "action": "screenshot", "args": {}},
                {"id": "increment", "action": "press", "args": {"key": "ok", "kind": "short"}},
                {"id": "one", "action": "screenshot", "args": {}},
                {"id": "exit", "action": "press", "args": {"key": "back", "kind": "short"}},
                {"id": "idle", "action": "command", "args": {"name": "loader_info"}},
            ], "assertions": [
                {"step": "zero", "check": "pixels", "expected": [{"x": 9, "y": 40, "value": 255}]},
                {"step": "one", "check": "pixels", "expected": [{"x": 9, "y": 40, "value": 0}]},
                {"step": "idle", "check": "output_equals", "expected": "No application is running"},
            ]}, "acceptance": {"policy": "interactive_app_v1", "contract": {
                "readiness": {"launch": "launch", "observation": "zero", "assertions": [0], "deadline_ms": 5000},
                "responsiveness": {"before": "zero", "action": "increment", "after": "one", "assertions": [1], "deadline_ms": 5000},
                "exit": {"action": "exit", "observation": "idle", "assertions": [2], "deadline_ms": 5000},
            }}}


def report(spec):
    artifact = artifact_compatibility(FAP.read_bytes())
    identity = {"hardware.uid": "fixture", "hardware.target": "7", "firmware.origin.fork": "Official",
                "firmware.version": "1.5.1", "firmware.commit.dirty": "false", "firmware.commit.hash": FIRMWARE_COMMIT,
                "firmware.api.major": "88", "firmware.api.minor": "2", "protobuf.version.major": "0", "protobuf.version.minor": "25"}
    idle = {"status": "ok", "parsed": {"application": None}}
    steps = [{**step, "status": "OK", "started": {"monotonic_ns": i * 1_000_000},
              "finished": {"monotonic_ns": i * 1_000_000 + 500_000}}
             for i, step in enumerate(spec["case"]["steps"])]
    assertions = [{**check, "status": "PASS", "observed": (
        [{"x": p["x"], "y": p["y"], "rgb": [p["value"]] * 3} for p in check["expected"]]
        if check["check"] == "pixels" else check["expected"])} for check in spec["case"]["assertions"]]
    return {"status": "PASS", "test_verdict": "PASS", "device": identity,
            "probe": {"status": "ok", "identity": identity}, "connection": {"after": "released"},
            "install_input": {"sha256": artifact["sha256"], "application": artifact["metadata"]["application"]},
            "setup": {"loader": idle, "remote": {"path": REMOTE, "absent": True}, "fixture_roots": [],
                      "install": {"status": "ok", "verified": True, "remote_path": REMOTE,
                                  "sha256": artifact["sha256"], "application": artifact["metadata"]["application"],
                                  "remote_md5": artifact["md5"]}},
            "steps": steps, "assertions": assertions, "cleanup_errors": [],
            "cleanup": {"actions": [{"action": "uninstall", "path": REMOTE, "status": "OK", "result": {"verified_absent": True}}]},
            "acceptance_evidence": {"artifact": artifact,
                "app_liveness": {key: {"status": "OK", "application": artifact["metadata"]["application"], "sha256": artifact["sha256"]}
                                 for key in ("zero", "one", "exit")},
                "final_health": {"status": "OK", "identity": identity, "loader": idle}}}


def verdict_check(spec, receipt, key):
    result = evaluate_acceptance(spec, receipt)
    return result, next(item for item in result["checks"] if item["id"] == key)


def test_complete_policy_and_legacy_are_distinct():
    spec = specification()
    validate_acceptance(spec)
    result = evaluate_acceptance(spec, report(spec))
    assert result['verdict'] == 'PASS'
    assert tuple(item['id'] for item in result['checks']) == CHECK_IDS
    assert all(item['evidence'] for item in result['checks'])
    legacy = {**spec, 'version': 1};legacy.pop('acceptance')
    assert evaluate_acceptance(legacy, report(spec))['verdict'] == 'NOT_REQUESTED'
    assert pending_acceptance(legacy)['verdict'] == 'NOT_REQUESTED'


@pytest.mark.parametrize('mutation', ['missing', 'unknown_policy', 'ack_only', 'same_state', 'exit_idle_missing', 'boolean_index', 'bad_order'])
def test_invalid_contracts_are_rejected_before_execution(mutation):
    spec = specification();contract = spec['acceptance']['contract']
    if mutation == 'missing':del contract['exit']
    elif mutation == 'unknown_policy':spec['acceptance']['policy']='agent_chosen_policy'
    elif mutation == 'ack_only':contract['responsiveness']['after']='increment'
    elif mutation == 'same_state':spec['case']['assertions'][1]['expected'][0]['value']=255
    elif mutation == 'exit_idle_missing':spec['case']['assertions'][2]['expected']=''
    elif mutation == 'boolean_index':contract['readiness']['assertions']=[False]
    elif mutation == 'bad_order':contract['responsiveness']['before']='one'
    with pytest.raises(ValueError):validate_acceptance(spec)
    assert evaluate_acceptance(spec,{})['verdict']=='ERROR'


def test_all_missing_required_evidence_is_incomplete():
    result=evaluate_acceptance(specification(),{})
    assert result['verdict']=='INCOMPLETE'
    assert all(item['status']=='NOT_RUN' for item in result['checks'])


@pytest.mark.parametrize('mutation,check_id', [
    ('unchanged','responsiveness'), ('deadline','responsiveness'),
    ('spontaneous_exit','controlled_exit'), ('missing_assertion','launch_readiness'),
    ('wrong_final_device','final_device_health'), ('lease_live','final_device_health'),
    ('cleanup_failure','cleanup'), ('bad_install_hash','installation_integrity'),
])
def test_missing_or_contradictory_evidence_cannot_accept(mutation,check_id):
    spec=specification();receipt=report(spec)
    if mutation=='unchanged':receipt['assertions'][1]['observed'][0]['rgb']=[255]*3
    elif mutation=='deadline':receipt['steps'][3]['finished']['monotonic_ns']=6_000_000_000
    elif mutation=='spontaneous_exit':del receipt['acceptance_evidence']['app_liveness']['exit']
    elif mutation=='missing_assertion':receipt['assertions'].pop(0)
    elif mutation=='wrong_final_device':receipt['acceptance_evidence']['final_health']['identity']={**receipt['device'],'hardware.uid':'other'}
    elif mutation=='lease_live':receipt['connection']['after']='claimed'
    elif mutation=='cleanup_failure':receipt['cleanup_errors']=[{'code':'cleanup_failed'}]
    elif mutation=='bad_install_hash':receipt['setup']['install']['remote_md5']='0'*32
    result,check=verdict_check(spec,receipt,check_id)
    assert result['verdict']!='PASS'
    assert check['status']!='PASS'


def test_actual_bytes_metadata_and_legacy_name():
    data=FAP.read_bytes();metadata=fap_metadata(data)
    assert _fap_name(data)==metadata['application']=='HW Verify Counter'
    assert (metadata['api_major'],metadata['api_minor'],metadata['hardware_target'])==(88,2,7)
    assert artifact_compatibility(data)['sha256']==hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize('offset,value',[(8,3),(10,87),(12,8)])
def test_incompatible_fap_metadata_is_rejected(offset,value):
    data=bytearray(FAP.read_bytes());position=data.index(struct.pack('<II',0x52474448,1))
    struct.pack_into('<H',data,position+offset,value)
    with pytest.raises(HarnessError,match='Acceptance requires'):artifact_compatibility(bytes(data))
    assert _fap_name(bytes(data))=='HW Verify Counter' # legacy structural behavior is unchanged


def test_catalog_has_fixed_checks():
    from flipper_hardware.policy import policy_catalog, CHECK_IDS
    item = policy_catalog()["policies"][0]
    assert item["required_checks"] == list(CHECK_IDS)
    assert item["contract_roles"] == ["readiness", "responsiveness", "exit"]


@pytest.mark.parametrize("action,args", [
    ("launch", {}), ("close_app", {}), ("press", {"key": "back"}),
    ("write_new_fixture", {}), ("remove_fixture_file", {}),
])
def test_required_roles_bind_one_instance_without_harness_mutation(action, args):
    spec = specification()
    spec["case"]["steps"].insert(4, {"id": "intruder", "action": action, "args": args})
    with pytest.raises(ValueError):
        validate_acceptance(spec)


def test_response_rejects_unbound_input():
    spec = specification()
    spec["case"]["steps"].insert(3, {"id": "second_input", "action": "press", "args": {"key": "ok"}})
    with pytest.raises(ValueError, match="isolate"):
        validate_acceptance(spec)
