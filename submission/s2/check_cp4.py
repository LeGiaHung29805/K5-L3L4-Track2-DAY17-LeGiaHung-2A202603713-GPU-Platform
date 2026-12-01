"""Codex-assisted CP4 correctness checks; raw lab measurements stay unchanged.

Run at the repository root: python -m submission.s2.check_cp4
"""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import unittest

from lab.s2.distdata import parcels
from lab.s2.policy import MAX_WORKERS, MIN_WORKERS, Obs, policy_queue
from lab.s2.shard import shard_key, shard_of
from lab.s2.sim import replay
from lab.s2.trace import trace


ROOT = Path(__file__).resolve().parents[2]


class ShardChecks(unittest.TestCase):
    def test_digest_definition_and_worker_range(self):
        for key in ("HCM-0001-0000001", "HN-0010-0000002", "Đà Nẵng-03-7", ""):
            self.assertEqual(shard_key(key), key)
            for n in (1, 2, 3, 4, 8, 16):
                expected = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest(), "big") % n
                self.assertEqual(shard_of(key, n), expected)
                self.assertTrue(0 <= shard_of(key, n) < n)

    def test_independent_interpreters_ignore_python_hash_seed(self):
        command = ("import json; from lab.s2.shard import shard_of; "
                   "print(json.dumps([shard_of('HCM-0001-'+str(i),4) for i in range(60)]))")
        outputs = []
        for seed in ("3", "197", "random"):
            env = os.environ.copy()
            env["PYTHONHASHSEED"] = seed
            output = subprocess.run([sys.executable, "-X", "utf8", "-c", command],
                                    cwd=ROOT, env=env, check=True, capture_output=True, text=True)
            outputs.append(json.loads(output.stdout))
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[0], outputs[2])

    def test_balance_on_other_data_seeds_and_shard_counts(self):
        for seed in (23, 47, 83, 101, 211):
            ids = parcels(seed=seed)
            for n in (2, 4, 8, 16):
                with self.subTest(seed=seed, n=n):
                    counts = Counter(shard_of(shard_key(p), n) for p in ids)
                    self.assertEqual(sum(counts.values()), len(ids))
                    self.assertEqual(len(counts), n)
                    self.assertLessEqual(max(counts.values()) / (len(ids) / n), 1.25)

    def test_invalid_shard_counts(self):
        for n in (0, -1, True, 2.5):
            with self.subTest(n=n), self.assertRaises(ValueError):
                shard_of("HCM-1-1", n)


class PolicyChecks(unittest.TestCase):
    def obs(self, **overrides):
        base = Obs(t=0, waiting=80, running=8, ready=1, starting=0,
                   cpu=0.15, cold_s=10, capacity=8)
        return replace(base, **overrides)

    def test_queue_pressure_scales_even_with_low_cpu(self):
        self.assertGreater(policy_queue(self.obs(cpu=0.0), {}), 1)
        self.assertEqual(policy_queue(self.obs(cpu=0.0), {}),
                         policy_queue(self.obs(cpu=1.0), {}))

    def test_starting_workers_count_once_in_total_target(self):
        need_without_pending = policy_queue(self.obs(), {})
        target = policy_queue(self.obs(starting=9), {})
        self.assertEqual(target, max(10, need_without_pending))

    def test_scale_down_waits_and_then_removes_one(self):
        mem = {}
        self.assertEqual(policy_queue(self.obs(waiting=0, ready=4, running=0), mem), 4)
        self.assertEqual(policy_queue(self.obs(t=10, waiting=0, ready=4, running=0), mem), 4)
        self.assertEqual(policy_queue(self.obs(t=15, waiting=0, ready=4, running=0), mem), 3)
        self.assertEqual(policy_queue(self.obs(t=20, waiting=0, ready=3, running=0), mem), 2)
        self.assertEqual(policy_queue(self.obs(t=25, waiting=0, ready=2, running=0), mem), 1)
        self.assertEqual(policy_queue(self.obs(t=30, waiting=0, ready=1, running=0), mem), 1)

    def test_long_cold_start_and_pending_workers_are_protected(self):
        mem = {}
        self.assertEqual(policy_queue(self.obs(waiting=0, ready=4, cold_s=40), mem), 4)
        self.assertEqual(policy_queue(self.obs(t=35, waiting=0, ready=4, cold_s=40), mem), 4)
        self.assertEqual(policy_queue(self.obs(t=40, waiting=0, ready=4, cold_s=40), mem), 3)
        self.assertEqual(policy_queue(self.obs(t=60, waiting=0, ready=1, starting=3, cold_s=40), mem), 4)

    def test_bounds_and_input_observation_not_mutated(self):
        rng = random.Random(20261201)
        for index in range(100):
            ready = rng.randint(0, MAX_WORKERS)
            starting = rng.randint(0, MAX_WORKERS - ready)
            obs = self.obs(t=index * 5, waiting=rng.randint(0, 100000), ready=ready,
                           starting=starting, cold_s=rng.choice((0, 0.2, 10, 40)),
                           capacity=rng.choice((0.5, 4, 8, 16)))
            before = vars(obs).copy()
            target = policy_queue(obs, {})
            self.assertIs(type(target), int)
            self.assertTrue(MIN_WORKERS <= target <= MAX_WORKERS)
            self.assertEqual(vars(obs), before)

    def test_replay_serves_every_arrival_on_non_grading_seeds(self):
        for seed in (23, 47, 83):
            for cold in (0.2, 10, 40):
                with self.subTest(seed=seed, cold=cold):
                    result = replay(policy_queue, seed, cold)
                    self.assertEqual(result["served"], sum(trace(seed)))
                    self.assertEqual(result["timeline"][-1]["waiting"], 0)
                    self.assertTrue(all(1 <= row["ready"] + row["starting"] <= 16
                                        for row in result["timeline"]))
                    self.assertAlmostEqual(result["cost"], result["worker_seconds"] +
                                           0.2 * result["late_task_seconds"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
