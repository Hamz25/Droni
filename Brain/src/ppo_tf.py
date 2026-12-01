"""PPO (clip) with tanh-bounded executed actions.

Stochastic act() returns the Gaussian LATENT for PPO likelihoods; training
executes tanh(latent). Deterministic act() returns the bounded action. Ratios
use the same latent, so the tanh Jacobian cancels. ent_coef defaults to zero;
nonzero entropy is a latent-Gaussian proxy, not exact bounded entropy.

Minimal PPO (clip) agent written in TensorFlow 2 / Keras.

No RL library is used on purpose: the whole algorithm is ~150 lines so you can read it,
log it, and document it in your ADRs. Works with any Gymnasium env that has a flat
Box observation space and a Box action space in [-1, 1].
"""
import json
from pathlib import Path
import numpy as np
import tensorflow as tf
from tensorflow import keras


class RunningMeanStd:
    """Running mean/std used to normalise observations (essential for RL stability)."""

    def __init__(self, shape):
        self.mean = np.zeros(shape, np.float64)
        self.var = np.ones(shape, np.float64)
        self.count = 1e-4

    def update(self, x):
        x = np.asarray(x, np.float64).reshape(-1, *self.mean.shape)
        b_mean, b_var, b_n = x.mean(0), x.var(0), x.shape[0]
        delta, tot = b_mean - self.mean, self.count + b_n
        self.mean = self.mean + delta * b_n / tot
        m2 = self.var * self.count + b_var * b_n + delta**2 * self.count * b_n / tot
        self.var, self.count = m2 / tot, tot

    def __call__(self, x):
        return np.clip((x - self.mean) / np.sqrt(self.var + 1e-8), -10, 10).astype(np.float32)


def mlp(sizes, out_dim, out_scale=1.0):
    layers = [keras.layers.Dense(h, activation="tanh") for h in sizes]
    layers.append(keras.layers.Dense(
        out_dim, kernel_initializer=keras.initializers.Orthogonal(out_scale)))
    return keras.Sequential(layers)


class PPOAgent:
    def __init__(self, obs_dim, act_dim, hidden=(128, 128), lr=3e-4, gamma=0.99, lam=0.95,
                 clip=0.2, epochs=10, batch_size=128, vf_coef=0.5, ent_coef=0.0,
                 max_grad_norm=0.5, init_log_std=-0.5, seed=0):
        self.config = dict(obs_dim=obs_dim, act_dim=act_dim, hidden=list(hidden), lr=lr,
                           gamma=gamma, lam=lam, clip=clip, epochs=epochs, batch_size=batch_size,
                           vf_coef=vf_coef, ent_coef=ent_coef, max_grad_norm=max_grad_norm,
                           init_log_std=init_log_std, seed=seed)
        self.rng = np.random.default_rng(seed)
        self.tf_rng = tf.random.Generator.from_seed(seed)
        self.obs_dim, self.act_dim, self.hidden = obs_dim, act_dim, hidden
        self.gamma, self.lam, self.clip = gamma, lam, clip
        self.epochs, self.batch_size = epochs, batch_size
        self.vf_coef, self.ent_coef, self.max_grad_norm = vf_coef, ent_coef, max_grad_norm
        self.actor = mlp(hidden, act_dim, out_scale=0.01)
        self.critic = mlp(hidden, 1, out_scale=1.0)
        self.log_std = tf.Variable(np.full(act_dim, init_log_std, np.float32), name="log_std")
        self.actor.build((None, obs_dim))
        self.critic.build((None, obs_dim))
        self.opt = keras.optimizers.Adam(lr, epsilon=1e-5)
        self.obs_rms = RunningMeanStd((obs_dim,))
        self.opt.build(self.variables)

    # ---------- acting ----------
    @property
    def variables(self):
        return self.actor.trainable_variables + self.critic.trainable_variables + [self.log_std]

    def _logp(self, mu, act):
        std = tf.exp(self.log_std)
        return tf.reduce_sum(-0.5 * ((act - mu) / std) ** 2 - self.log_std
                             - 0.5 * np.log(2 * np.pi), axis=-1)

    def act(self, obs_norm, deterministic=False):
        obs_norm = tf.convert_to_tensor(obs_norm[None], tf.float32)
        mu = self.actor(obs_norm)
        if deterministic:
            return np.tanh(mu.numpy()[0]), 0.0, self.critic(obs_norm).numpy()[0, 0]
        a = mu + tf.exp(self.log_std) * self.tf_rng.normal(mu.shape)
        return a.numpy()[0], self._logp(mu, a).numpy()[0], self.critic(obs_norm).numpy()[0, 0]

    def value(self, obs_norm):
        return self.critic(tf.convert_to_tensor(obs_norm[None], tf.float32)).numpy()[0, 0]

    # ---------- learning ----------
    def compute_gae(self, rew, val, done, last_val):
        n = len(rew)
        adv = np.zeros(n, np.float32)
        last = 0.0
        for t in reversed(range(n)):
            next_val = last_val if t == n - 1 else val[t + 1]
            nonterm = 1.0 - done[t]
            delta = rew[t] + self.gamma * next_val * nonterm - val[t]
            last = delta + self.gamma * self.lam * nonterm * last
            adv[t] = last
        return adv, adv + np.asarray(val, np.float32)

    @tf.function
    def _train_step(self, obs, act, old_logp, adv, ret):
        with tf.GradientTape() as tape:
            mu = self.actor(obs)
            logp = self._logp(mu, act)
            ratio = tf.exp(logp - old_logp)
            pg = -tf.reduce_mean(tf.minimum(
                ratio * adv, tf.clip_by_value(ratio, 1 - self.clip, 1 + self.clip) * adv))
            vf = tf.reduce_mean((tf.squeeze(self.critic(obs), -1) - ret) ** 2)
            ent = tf.reduce_sum(self.log_std + 0.5 * np.log(2 * np.pi * np.e))
            loss = pg + self.vf_coef * vf - self.ent_coef * ent
        grads = tape.gradient(loss, self.variables)
        grads, _ = tf.clip_by_global_norm(grads, self.max_grad_norm)
        self.opt.apply_gradients(zip(grads, self.variables))
        approx_kl = tf.reduce_mean(old_logp - logp)
        return pg, vf, approx_kl

    def update(self, obs, act, logp, adv, ret):
        adv = (adv - adv.mean()) / (adv.std() + 1e-8)
        n, stats = len(obs), []
        for _ in range(self.epochs):
            idx = self.rng.permutation(n)
            for s in range(0, n, self.batch_size):
                b = idx[s:s + self.batch_size]
                stats.append([float(x) for x in self._train_step(
                    tf.constant(obs[b]), tf.constant(act[b]), tf.constant(logp[b]),
                    tf.constant(adv[b]), tf.constant(ret[b]))])
        return dict(zip(("policy_loss", "value_loss", "approx_kl"), np.mean(stats, 0)))

    # ---------- saving ----------
    def checkpoint(self):
        return tf.train.Checkpoint(actor=self.actor, critic=self.critic,
                                   log_std=self.log_std, optimizer=self.opt, rng=self.tf_rng)

    def save(self, directory):
        """Store in a fresh staging directory; CheckpointStore publishes it."""
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / "agent.json").write_text(json.dumps(self.config, indent=2))
        ckpt = self.checkpoint()
        _ = ckpt.save_counter
        ckpt.write(str(path / "weights"))
        np.savez(path / "normalization.npz", mean=self.obs_rms.mean,
                 var=self.obs_rms.var, count=self.obs_rms.count)
        (path / "numpy_rng.json").write_text(json.dumps(self.rng.bit_generator.state))

    @classmethod
    def load(cls, directory):
        path = Path(directory)
        agent = cls(**json.loads((path / "agent.json").read_text()))
        ckpt = agent.checkpoint()
        _ = ckpt.save_counter
        ckpt.restore(str(path / "weights")).assert_consumed()
        with np.load(path / "normalization.npz", allow_pickle=False) as data:
            agent.obs_rms.mean = data["mean"]
            agent.obs_rms.var = data["var"]
            agent.obs_rms.count = float(data["count"])
        agent.rng.bit_generator.state = json.loads((path / "numpy_rng.json").read_text())
        return agent
