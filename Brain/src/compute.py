"""Explicit TensorFlow device selection; import before constructing a model."""
import argparse
import json
import os
import platform


def configure(device='cpu', threads=4):
    if device not in ('cpu', 'gpu') or type(threads) is not int or threads < 1:
        raise ValueError('device must be cpu/gpu and threads must be positive')
    if device == 'cpu':
        os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
    os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')
    os.environ['OMP_NUM_THREADS'] = str(threads)
    import tensorflow as tf
    tf.config.threading.set_intra_op_parallelism_threads(threads)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    info = dict(requested=device, selected=device, tensorflow=tf.__version__,
                machine=platform.machine(), threads=threads,
                cuda_visible_devices=os.environ.get('CUDA_VISIBLE_DEVICES'))
    if device == 'gpu':
        gpus = tf.config.list_physical_devices('GPU')
        if not gpus:
            raise RuntimeError('GPU requested but TensorFlow detects no GPU. Check nvidia-smi, '
                               'install Brain/requirements-server-gpu.txt, and remove any '
                               'CUDA_VISIBLE_DEVICES=-1 mask. No CPU fallback was used.')
        tf.config.set_visible_devices(gpus[0], 'GPU')
        tf.config.experimental.set_memory_growth(gpus[0], True)
        details = tf.config.experimental.get_device_details(gpus[0])
        info['gpu_name'] = details.get('device_name', gpus[0].name)
        info['compute_capability'] = list(details.get('compute_capability', ()))
        # Detection alone is insufficient: force and synchronize a real CUDA op.
        with tf.device('/GPU:0'):
            probe = tf.matmul(tf.ones((16, 16)), tf.ones((16, 16)))
        _ = probe.numpy()
        if 'GPU:0' not in probe.device:
            raise RuntimeError('GPU probe was not executed on GPU:0')
        info['probe_device'] = probe.device
        info['memory_growth'] = True
    else:
        tf.config.set_visible_devices([], 'GPU')
        with tf.device('/CPU:0'):
            probe = tf.matmul(tf.ones((2, 2)), tf.ones((2, 2)))
        _ = probe.numpy()
        info['probe_device'] = probe.device
    return tf, info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', choices=['cpu', 'gpu'], default='cpu')
    parser.add_argument('--threads', type=int, default=4)
    args = parser.parse_args()
    _, info = configure(args.device, args.threads)
    print(json.dumps(info, indent=2))


if __name__ == '__main__':
    main()
