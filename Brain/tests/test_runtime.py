import copy
import json
from pathlib import Path
import numpy as np
import pytest
from config import ENV_SCHEMA
from safety import observation, SafetyGate, action_to_velocity, enu_to_ned


def snapshot():
    return dict(schema=ENV_SCHEMA,frame="ENU_WORLD",position_enu=[0,0,1],goal_enu=[1,0,1],
                velocity_enu=[0,0,0],rpy_enu=[0,0,0],angular_velocity_world_enu=[0,0,0],
                last_action=[0,0,0,0],ranges_m=[3]*8,ranges_valid=[True]*8,
                estimator_valid=True,manual_override=False,battery_fraction=.8,
                timestamps_s=[10]*4,now_s=10.05)


def test_contract_and_coordinate_signs():
    s=snapshot()
    obs=observation(s)
    np.testing.assert_allclose(obs[:3],[1,0,0])
    np.testing.assert_allclose(obs[16:],1)
    np.testing.assert_allclose(enu_to_ned([1,2,3]),[2,1,-3])
    np.testing.assert_allclose(action_to_velocity([0,0,0,1],1),[0,0,0])
    np.testing.assert_allclose(action_to_velocity([1,0,0,-.5],1),[.5,0,0])


@pytest.mark.parametrize("field,value,reason",[
    ("manual_override",True,"manual_override"),
    ("estimator_valid",False,"invalid_estimator"),
    ("timestamps_s",[9]*4,"stale_or_future_telemetry"),
    ("timestamps_s",[11]*4,"stale_or_future_telemetry"),
    ("battery_fraction",.1,"battery"),
    ("battery_fraction",float('nan'),"battery"),
    ("ranges_m",[.1]*8,"clearance"),
    ("ranges_valid",[False]*8,"invalid_contract"),
    ("position_enu",[2.49,0,1],"geofence"),
    ("frame","NED","invalid_contract"),
    ("rpy_enu",[.7,0,0],"tilt"),
    ("velocity_enu",[float('nan'),0,0],"invalid_contract")])
def test_faults_block(field,value,reason):
    s=snapshot();s[field]=value
    d=SafetyGate().check([1,0,0,1],s,10.05)
    assert not d.allowed and d.reason==reason and d.velocity_enu is None


def test_speed_cap_and_invalid_action():
    gate=SafetyGate()
    d=gate.check([1,1,1,1],snapshot(),10.05)
    assert d.allowed
    assert np.linalg.norm(d.velocity_enu)<=.3000001
    assert not gate.check([float('inf'),0,0,0],snapshot(),10.05).allowed


def test_export_numpy_and_onnx_parity(tmp_path):
    from ppo_tf import PPOAgent
    from checkpoints import CheckpointStore
    from export import export_bundle
    from policy import Policy
    agent=PPOAgent(24,4,hidden=[8,8])
    agent.obs_rms.update(np.random.default_rng(12).normal(size=(20,24)))
    store=CheckpointStore(tmp_path/'run')
    store.commit(agent,dict(generation=1,steps=1,env_schema=ENV_SCHEMA,validation=None,
                            provenance={'config':{'environment':{'speed_limit':1.}}}),[0,0,0])
    result=export_bundle(tmp_path/'run','best',tmp_path/'bundle',True)
    assert result['numpy_max_abs_error']<2e-5
    assert result['onnx_max_abs_error']<2e-5
    with pytest.raises(ValueError): Policy(tmp_path/'bundle').predict(np.zeros(23))
    with pytest.raises(FileExistsError): export_bundle(tmp_path/'run','best',tmp_path/'bundle')
    (tmp_path/'bundle'/'policy.npz').write_bytes(b'broken')
    with pytest.raises(ValueError,match='integrity'): Policy(tmp_path/'bundle')
