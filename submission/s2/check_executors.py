"""Functional CP3 checks, authored with Codex; no benchmark timings are changed.

Run from the repository root:
    python -m submission.s2.check_executors
"""
from __future__ import annotations

import asyncio
import contextlib
import io
import multiprocessing as mp
import os
import unittest

from lab.s2.executors import run_async, run_processes, run_sequential, run_threads
from lab.s2.measure import IOServer
from lab.s2.workloads import w1_route_cost, w2_checksum, w3_remote_call, w3_remote_call_async


def process_probe(index):
    return index, os.getpid(), mp.get_start_method()


class ProcessChecks(unittest.TestCase):
    def test_spawn_workers_return_results_in_task_order(self):
        rows = run_processes(process_probe, [(i,) for i in range(7)], 2)
        self.assertEqual([r[0] for r in rows], list(range(7)))
        self.assertTrue(all(r[1] != os.getpid() and r[2] == "spawn" for r in rows))

    def test_multiargument_cpu_work_matches_sequential(self):
        for fn, tasks in (
            (w1_route_cost, [(7, 2000), (2, 3000), (19, 1000)]),
            (w2_checksum, [(7, 2), (2, 3), (19, 1)]),
        ):
            with self.subTest(workload=fn.__name__):
                expected = run_sequential(fn, tasks)
                self.assertEqual(run_threads(fn, tasks, 2), expected)
                self.assertEqual(run_processes(fn, tasks, 2), expected)

    def test_empty_process_input(self):
        self.assertEqual(run_processes(pow, [], 2), [])

    def test_importing_demo_does_not_start_a_pool(self):
        import importlib
        import lab.s2.demo_spawn as demo

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            importlib.reload(demo)
        self.assertEqual(output.getvalue(), "")


class AsyncChecks(unittest.IsolatedAsyncioTestCase):
    async def test_bounded_overlap_and_input_order(self):
        active = peak = 0

        async def work(index, offset):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep(0.001 * (10 - index))
                return index + offset
            finally:
                active -= 1

        self.assertEqual(await run_async(work, [(i, 17) for i in range(9)], 3),
                         [i + 17 for i in range(9)])
        self.assertEqual(peak, 3)
        self.assertEqual(active, 0)

    async def test_error_cancels_and_awaits_other_tasks(self):
        active = 0

        async def work(index):
            nonlocal active
            active += 1
            try:
                await asyncio.sleep(0)
                if index == 0:
                    raise RuntimeError("intentional functional check")
                await asyncio.sleep(10)
            finally:
                active -= 1

        with self.assertRaisesRegex(RuntimeError, "intentional functional check"):
            await asyncio.wait_for(run_async(work, [(i,) for i in range(5)], 2), timeout=2)
        self.assertEqual(active, 0)

    async def test_external_cancellation_cleans_up_tasks(self):
        active = 0
        started = asyncio.Event()

        async def work():
            nonlocal active
            active += 1
            started.set()
            try:
                await asyncio.sleep(10)
            finally:
                active -= 1

        runner = asyncio.create_task(run_async(work, [(), (), ()], 2))
        await asyncio.wait_for(started.wait(), timeout=2)
        runner.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await runner
        self.assertEqual(active, 0)

    async def test_empty_async_input(self):
        self.assertEqual(await run_async(asyncio.sleep, [], 2), [])

    async def test_invalid_worker_count_is_rejected(self):
        for n in (0, -1, True, 2.5):
            with self.subTest(n=n), self.assertRaises(ValueError):
                await run_async(asyncio.sleep, [], n)


class IOChecks(unittest.TestCase):
    def test_real_io_results_match_across_all_runners(self):
        tasks = [(7, 2), (2, 3), (19, 1), (5, 2), (11, 1)]
        with IOServer():
            expected = run_sequential(w3_remote_call, tasks)
            self.assertEqual(run_threads(w3_remote_call, tasks, 2), expected)
            self.assertEqual(run_processes(w3_remote_call, tasks, 2), expected)
            self.assertEqual(asyncio.run(run_async(w3_remote_call_async, tasks, 2)), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
