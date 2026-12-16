"""Run the reported Ray Tune PBT reproduction on CPU (Ray 2.10.0).

This is a buggy-arm diagnostic, not a corrected PBT study. It records the
algorithm settings alongside the policy/optimizer settings reported by each
trial. An empty set of mismatches is inconclusive unless an exploit occurred.
"""

import argparse
import json
import os
import random
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import ray
import numpy as np
from ray import tune
from ray.rllib.algorithms.callbacks import DefaultCallbacks
from ray.rllib.algorithms.ppo import PPO, PPOConfig
from ray.tune.schedulers import PopulationBasedTraining


class InspectSettings(DefaultCallbacks):
    def on_train_result(self, *, algorithm, result, **kwargs):
        policy = algorithm.get_policy()
        result["pilot_return"] = result.get(
            "episode_reward_mean", result.get("env_runners", {}).get("episode_return_mean")
        )
        result["algo_lr"] = algorithm.config.lr
        result["policy_lr"] = policy._optimizers[0].param_groups[0]["lr"]
        result["algo_clip"] = algorithm.config.clip_param
        result["policy_clip"] = policy.config["clip_param"]
        result["algo_lambda"] = algorithm.config.lambda_
        result["policy_lambda"] = policy.config["lambda"]


class CaptureResults(tune.Callback):
    """Keep every result even when Ray replaces a trial's result file on restore."""

    def __init__(self):
        self.rows = []

    def on_trial_result(self, iteration, trials, trial, result, **info):
        keys = ("training_iteration", "pilot_return", "algo_lr", "policy_lr",
                "algo_clip", "policy_clip", "algo_lambda", "policy_lambda")
        if all(key in result for key in keys):
            self.rows.append({"trial": trial.trial_id,
                              **{key: float(result[key]) for key in keys}})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=6)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    random.seed(args.seed)
    np.random.seed(args.seed)
    ray.init(num_cpus=4, include_dashboard=False, log_to_driver=False)
    try:
        scheduler = PopulationBasedTraining(
            time_attr="training_iteration",
            metric="pilot_return",
            mode="max",
            perturbation_interval=1,
            quantile_fraction=0.5,
            hyperparam_mutations={
                "lr": tune.uniform(1e-5, 1e-2),
                "clip_param": tune.uniform(0.1, 0.5),
                "lambda": tune.uniform(0.5, 1.0),
            },
            synch=True,
        )
        config = PPOConfig().environment("CartPole-v1").framework("torch")
        if tuple(int(part) for part in ray.__version__.split(".")[:2]) >= (2, 40):
            config = (
                config.api_stack(enable_rl_module_and_learner=False,
                                 enable_env_runner_and_connector_v2=False)
                .training(lr=5e-4, clip_param=0.3, lambda_=0.95,
                          train_batch_size=500, minibatch_size=100, num_epochs=4)
                .env_runners(num_env_runners=0)
                .resources(num_gpus=0, num_cpus_for_main_process=1)
            )
        else:
            config = (
                config.training(lr=5e-4, clip_param=0.3, lambda_=0.95,
                                train_batch_size=500, sgd_minibatch_size=100, num_sgd_iter=4)
                .rollouts(num_rollout_workers=0)
                .resources(num_gpus=0, num_cpus_for_local_worker=1)
            )
        config = config.callbacks(InspectSettings).debugging(seed=args.seed)
        config_dict = config.to_dict()
        config_dict["seed"] = tune.grid_search([args.seed, args.seed + 1])
        capture = CaptureResults()
        tune.run(
            PPO,
            config=config_dict,
            scheduler=scheduler,
            num_samples=1,
            stop={"training_iteration": args.iterations},
            storage_path=str(args.output.resolve()),
            name="pbt",
            verbose=0,
            raise_on_failed_trial=True,
            callbacks=[capture],
        )
        (args.output / "observations.json").write_text(
            json.dumps({"ray_version": ray.__version__, "seed": args.seed,
                        "rows": capture.rows}, indent=2) + "\n"
        )
    finally:
        ray.shutdown()


if __name__ == "__main__":
    main()
