import json
from pathlib import Path
import numpy as np
import pytest
from checkpoints import CheckpointStore, run_lock
from config import load_config
from evaluation import rank


class FakeAgent:
    def save(self, path):
        (Path(path)/'model').write_text('complete')


def test_retention_and_best(tmp_path):
    store=CheckpointStore(tmp_path,keep_last=2,keep_best=1)
    names=[]
    for i,score in enumerate([[0,1,1],[-1,0,9],[-1,0,10],[-1,0,11]],1):
        names.append(store.commit(FakeAgent(),{'generation':i,'steps':i*10},score))
    assert store.resolve('best').name==names[0]
    assert store.resolve('latest').name==names[-1]
    assert len(store.catalog()['entries'])==3
    assert not (store.generations/names[1]).exists()


def test_failed_save_preserves_catalog(tmp_path):
    store=CheckpointStore(tmp_path)
    name=store.commit(FakeAgent(),{'generation':1,'steps':10},[0,0,0])
    class Broken:
        def save(self,path):
            (Path(path)/'partial').write_text('bad')
            raise OSError('simulated disk failure')
    with pytest.raises(OSError):
        store.commit(Broken(),{'generation':2,'steps':20},[0,1,1])
    assert store.resolve().name==name
    assert not list(store.generations.glob('.staging-*'))


def test_integrity_and_single_writer(tmp_path):
    store=CheckpointStore(tmp_path)
    store.commit(FakeAgent(),{'generation':1,'steps':10})
    path=store.resolve()
    (path/'model').write_text('corrupt')
    with pytest.raises(ValueError,match='integrity'):
        store.resolve()
    with run_lock(tmp_path):
        with pytest.raises(RuntimeError):
            with run_lock(tmp_path): pass


def test_selection_and_seed_split(tmp_path):
    assert rank(dict(crash_rate=0,success_rate=.1,mean_return=0)) > rank(dict(crash_rate=.1,success_rate=1,mean_return=99))
    path=Path(__file__).parents[1]/'config/pi5.json'
    c=load_config(path)
    c['test_seeds']=c['validation_seeds']
    p=tmp_path/'bad.json';p.write_text(json.dumps(c))
    with pytest.raises(ValueError,match='overlap'):
        load_config(p)


def test_agent_restore_optimizer_rng_and_next_update(tmp_path):
    from ppo_tf import PPOAgent
    agent=PPOAgent(24,4,hidden=[8,8],epochs=1,batch_size=4,seed=13)
    rng=np.random.default_rng(42)
    o=rng.normal(size=(8,24)).astype('float32')
    a=rng.normal(size=(8,4)).astype('float32')
    lp=agent._logp(agent.actor(o),a).numpy()
    adv=rng.normal(size=8).astype('float32');ret=adv.copy()
    agent.obs_rms.update(o)
    agent.update(o,a,lp,adv,ret)
    agent.save(tmp_path)
    restored=PPOAgent.load(tmp_path)
    assert int(agent.opt.iterations)==int(restored.opt.iterations)
    for x,y in zip(agent.opt.variables,restored.opt.variables):
        np.testing.assert_allclose(x.numpy(),y.numpy())
    np.testing.assert_allclose(agent.act(o[0])[0],restored.act(o[0])[0])
    np.testing.assert_allclose(agent.obs_rms(o),restored.obs_rms(o))
    agent.update(o,a,lp,adv,ret);restored.update(o,a,lp,adv,ret)
    for x,y in zip(agent.variables,restored.variables):
        np.testing.assert_allclose(x.numpy(),y.numpy(),atol=1e-7)


def test_gae_terminal_and_timeout_bootstrap():
    from ppo_tf import PPOAgent
    a=PPOAgent(2,1,hidden=[4],gamma=.9,lam=1)
    adv,ret=a.compute_gae(np.array([1.]),np.array([2.]),np.array([1.]),100)
    np.testing.assert_allclose(ret,[1])
    # The trainer adds gamma*terminal_observation_value at a time-limit boundary.
    adv,ret=a.compute_gae(np.array([1.+.9*3]),np.array([2.]),np.array([1.]),100)
    np.testing.assert_allclose(ret,[3.7],atol=1e-6)


def test_environment_reset_determinism_and_finite_actions():
    from drone_env import GoToTargetAviary
    env=GoToTargetAviary(n_obstacles=2,episode_len_sec=.2)
    try:
        first,_=env.reset(seed=10)
        trajectory=[]
        for _ in range(3): trajectory.append(env.step(np.array([1,0,0,.2],np.float32))[0])
        again,_=env.reset(seed=10)
        np.testing.assert_allclose(first,again,atol=1e-6)
        for expected in trajectory:
            np.testing.assert_allclose(env.step(np.array([1,0,0,.2],np.float32))[0],expected,atol=1e-6)
        assert first.shape==(24,)
        assert np.all((first[16:]>=0)&(first[16:]<=1))
        with pytest.raises(ValueError): env.step(np.array([np.nan,0,0,0]))
    finally: env.close()


def test_crash_cannot_be_success():
    from drone_env import GoToTargetAviary
    env=GoToTargetAviary()
    try:
        env.reset(seed=1)
        env.target=env.pos[0].copy()
        env._collided=True
        _,term,info=env._reward_and_done(False,{})
        assert term and info['crashed'] and not info['success']
    finally: env.close()


def test_catalog_publication_failure_preserves_previous(tmp_path,monkeypatch):
    import checkpoints
    store=CheckpointStore(tmp_path,keep_last=1,keep_best=1)
    old=store.commit(FakeAgent(),{'generation':1,'steps':10},[0,0,0])
    real=checkpoints.atomic_json
    def fail_catalog(path,value):
        if Path(path).name=='catalog.json':
            raise OSError('simulated failure before catalog publication')
        return real(path,value)
    monkeypatch.setattr(checkpoints,'atomic_json',fail_catalog)
    with pytest.raises(OSError):
        store.commit(FakeAgent(),{'generation':2,'steps':20},[0,1,1])
    assert store.resolve().name==old
    assert store.resolve('best').name==old


def test_validation_does_not_change_normalizer():
    from ppo_tf import PPOAgent
    from drone_env import GoToTargetAviary
    from evaluation import evaluate
    agent=PPOAgent(24,4,hidden=[8,8])
    before=agent.obs_rms.count
    result=evaluate(agent,lambda:GoToTargetAviary(episode_len_sec=.1),[100002])
    assert result['n']==1 and agent.obs_rms.count==before
