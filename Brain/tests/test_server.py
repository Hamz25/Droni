"""Exercise device selection in fresh processes before TensorFlow initialization."""
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]


def command(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True,
                          env=dict(os.environ, CUDA_VISIBLE_DEVICES='-1', TF_CPP_MIN_LOG_LEVEL='3'))


def test_cpu_probe_executes_on_cpu():
    result = command('Brain/src/compute.py', '--device', 'cpu', '--threads', '2')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['selected'] == 'cpu' and 'CPU:0' in report['probe_device']


def test_gpu_required_failure_does_not_create_run(tmp_path):
    out = tmp_path / 'gpu-run'
    result = command('Brain/src/train.py', '--config', 'Brain/config/smoke.json',
                     '--device', 'gpu', '--steps', '32', '--out', str(out))
    assert result.returncode != 0
    assert 'No CPU fallback was used' in result.stderr
    assert not out.exists()


def test_companion_package_is_numpy_only(tmp_path):
    from ppo_tf import PPOAgent
    from checkpoints import CheckpointStore
    from config import ENV_SCHEMA
    from export import export_bundle
    agent = PPOAgent(24, 4, hidden=[8, 8])
    store = CheckpointStore(tmp_path / 'run')
    store.commit(agent, dict(generation=1, steps=1, env_schema=ENV_SCHEMA, validation=None,
                            provenance={'config': {'environment': {'speed_limit': 1.}}}), [0, 0, 0])
    bundle = tmp_path / 'model'
    export_bundle(tmp_path / 'run', 'best', bundle)
    output = tmp_path / 'companion.zip'
    result = command('scripts/package_companion.py', '--bundle', str(bundle), '--out', str(output))
    assert result.returncode == 0, result.stderr
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        assert not any(name.endswith(('train.py', 'ppo_tf.py', 'drone_env.py')) for name in z.namelist())
        z.extractall(tmp_path / 'unpacked')
    extracted = tmp_path / 'unpacked/DroniCompanion'
    code = "import sys; sys.path.insert(0, 'src'); import numpy as np; from policy import Policy; assert Policy('model').predict(np.zeros(24)).shape == (4,); assert 'tensorflow' not in sys.modules; assert 'pybullet' not in sys.modules; print('numpy-only inference passed')"
    result = subprocess.run([sys.executable, '-c', code], cwd=extracted, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    again = command('scripts/package_companion.py', '--bundle', str(bundle), '--out', str(output))
    assert again.returncode != 0 and 'FileExistsError' in again.stderr
