"""CPU pilot for RLlib issue #62173; not an implementation of the upstream fix.

Each process trains a donor, restores its checkpoint into an algorithm configured
with different hyperparameters, and continues training. The intervention arm
restores only the three static settings under investigation after checkpoint
load. It deliberately does not claim to implement PBT or the upstream PR.
"""

import argparse
import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("RAY_DEDUP_LOGS", "0")

import ray
import torch
import gymnasium as gym
from ray.rllib.algorithms.ppo import PPOConfig


def snapshot(algo):
    policy = algo.get_policy()
    return {
        "algorithm_lr": algo.config.lr,
        "policy_lr": policy.config["lr"],
        "optimizer_lr": policy._optimizers[0].param_groups[0]["lr"],
        "algorithm_clip": algo.config.clip_param,
        "policy_clip": policy.config["clip_param"],
        "algorithm_lambda": algo.config.lambda_,
        "policy_lambda": policy.config["lambda"],
    }


def make_config(seed, *, lr, clip, gae_lambda):
    if tuple(int(part) for part in ray.__version__.split(".")[:2]) >= (2, 40):
        return (
            PPOConfig()
            .api_stack(enable_rl_module_and_learner=False,
                       enable_env_runner_and_connector_v2=False)
            .environment("CartPole-v1")
            .framework("torch")
            .env_runners(num_env_runners=0, rollout_fragment_length=100)
            .resources(num_gpus=0, num_cpus_for_main_process=1)
            .training(lr=lr, clip_param=clip, lambda_=gae_lambda,
                      train_batch_size=1000, minibatch_size=100, num_epochs=4)
            .debugging(seed=seed, log_level="ERROR")
        )
    return (
        PPOConfig()
        .environment("CartPole-v1")
        .framework("torch")
        .rollouts(num_rollout_workers=0, rollout_fragment_length=100)
        .resources(num_gpus=0, num_cpus_for_local_worker=1)
        .training(
            lr=lr,
            clip_param=clip,
            lambda_=gae_lambda,
            train_batch_size=1000,
            sgd_minibatch_size=100,
            num_sgd_iter=4,
        )
        .debugging(seed=seed, log_level="ERROR")
    )


def evaluate(algo, seeds):
    """Evaluate the frozen policy on seeds disjoint from training."""
    env = gym.make("CartPole-v1")
    returns = []
    try:
        for seed in seeds:
            observation, _ = env.reset(seed=seed)
            total = 0.0
            done = False
            while not done:
                action = algo.compute_single_action(observation, explore=False)
                observation, reward, terminated, truncated, _ = env.step(action)
                total += reward
                done = terminated or truncated
            returns.append(total)
    finally:
        env.close()
    return returns


def training_return(result):
    return result.get("episode_reward_mean", result.get("env_runners", {}).get("episode_return_mean"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=("buggy", "intervention", "upstream-patch"), required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--donor-iterations", type=int, default=4)
    parser.add_argument("--continuation-iterations", type=int, default=12)
    parser.add_argument("--eval-count", type=int, default=20)
    parser.add_argument("--object-store-mib", type=int)
    parser.add_argument("--ray-temp-dir")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    ray_args = {"num_cpus": 2, "include_dashboard": False, "log_to_driver": False}
    if args.object_store_mib is not None:
        ray_args["object_store_memory"] = args.object_store_mib * 1024 * 1024
    if args.ray_temp_dir:
        ray_args["_temp_dir"] = args.ray_temp_dir
    ray.init(**ray_args)
    donor = target = None
    try:
        donor = make_config(args.seed, lr=0.0001, clip=0.1, gae_lambda=0.8).build()
        donor_returns = [training_return(donor.train()) for _ in range(args.donor_iterations)]
        with tempfile.TemporaryDirectory(prefix="pbt-donor-") as checkpoint_dir:
            checkpoint = donor.save(checkpoint_dir)
            target = make_config(args.seed, lr=0.001, clip=0.3, gae_lambda=0.95).build()
            before = snapshot(target)
            target.restore(checkpoint.checkpoint.path)
            after_restore = snapshot(target)
            if args.arm == "intervention":
                # Limited, explicit experimental intervention for these static settings.
                policy = target.get_policy()
                policy.config["lr"] = before["policy_lr"]
                policy.config["clip_param"] = before["policy_clip"]
                policy.config["lambda"] = before["policy_lambda"]
                for optimizer in policy._optimizers:
                    for group in optimizer.param_groups:
                        group["lr"] = before["optimizer_lr"]
            after_intervention = snapshot(target)
            eval_seeds = list(range(10000, 10000 + args.eval_count))
            initial_evaluation = evaluate(target, eval_seeds)
            continuation = []
            for _ in range(args.continuation_iterations):
                result = target.train()
                continuation.append({
                    "iteration": result["training_iteration"],
                    "timesteps_total": result.get("timesteps_total"),
                    "episode_reward_mean": training_return(result),
                    "settings": snapshot(target),
                })
            final_evaluation = evaluate(target, eval_seeds)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({
            "ray_version": ray.__version__,
            "torch_version": torch.__version__,
            "seed": args.seed,
            "arm": args.arm,
            "donor_returns": donor_returns,
            "target_before_restore": before,
            "target_after_restore": after_restore,
            "target_after_intervention": after_intervention,
            "evaluation_seeds": eval_seeds,
            "initial_evaluation_returns": initial_evaluation,
            "final_evaluation_returns": final_evaluation,
            "continuation": continuation,
        }, indent=2, allow_nan=False) + "\n")
    finally:
        if target is not None:
            target.stop()
        if donor is not None:
            donor.stop()
        ray.shutdown()


if __name__ == "__main__":
    main()
