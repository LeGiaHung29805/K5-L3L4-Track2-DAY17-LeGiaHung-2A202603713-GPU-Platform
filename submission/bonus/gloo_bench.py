"""Real spawned Gloo CPU collectives and an independent ping-pong bandwidth."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import socket
import statistics
import subprocess
import sys
import time

from submission.bonus.paths import result_path

ROOT = Path(__file__).resolve().parents[2]
SIZES = [64 * 1024, 1024**2, 4 * 1024**2, 16 * 1024**2]


def worker(args):
    import torch
    import torch.distributed as dist

    torch.set_num_threads(1)
    store = dist.TCPStore("127.0.0.1", args.port, args.world, args.rank == 0,
                          timeout=timedelta(seconds=120), use_libuv=False)
    dist.init_process_group("gloo", store=store, rank=args.rank, world_size=args.world,
                            timeout=timedelta(seconds=120))
    records = []
    try:
        for size in SIZES:
            tensor = torch.ones(size // 4, dtype=torch.float32)
            rtts = []
            # Independently measure bidirectional rank0 <-> rank1 traffic.
            for i in range(args.warmup + args.repeats):
                dist.barrier()
                start = time.perf_counter()
                if args.rank == 0:
                    dist.send(tensor, 1)
                    dist.recv(tensor, 1)
                elif args.rank == 1:
                    dist.recv(tensor, 0)
                    dist.send(tensor, 0)
                elapsed = time.perf_counter() - start
                if i >= args.warmup and args.rank == 0:
                    rtts.append(elapsed)
            assert bool(torch.eq(tensor, 1).all())
            samples = []
            expected = args.world * (args.world + 1) / 2
            for i in range(args.warmup + args.repeats):
                tensor.fill_(args.rank + 1)
                dist.barrier()
                start = time.perf_counter()
                dist.all_reduce(tensor, op=dist.ReduceOp.SUM)
                elapsed = time.perf_counter() - start
                assert bool(torch.eq(tensor, expected).all()), "Incorrect collective sum"
                if i >= args.warmup:
                    samples.append(elapsed)
            records.append({"payload_bytes": size, "ping_pong_rtt_s": rtts,
                            "all_reduce_s": samples, "expected_value": expected,
                            "all_elements_verified": True})
            print("rank", args.rank, "bytes", size, "allreduce median ms", statistics.median(samples) * 1000, flush=True)
        result = {"rank": args.rank, "world": args.world, "torch": torch.__version__,
                  "cpu_threads": torch.get_num_threads(), "backend": dist.get_backend(), "records": records}
        path = result_path(f"bonus/gloo_rank{args.rank}.json")
        assert not path.exists()
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    finally:
        dist.destroy_process_group()


def main(args):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    processes, handles = [], []
    started = time.perf_counter()
    try:
        for rank in range(args.world):
            path = result_path(f"bonus/gloo_rank{rank}.log")
            handle = path.open("w", encoding="utf-8")
            handles.append(handle)
            command = [sys.executable, "-X", "utf8", "-m", "submission.bonus.gloo_bench",
                       "--rank", str(rank), "--world", str(args.world), "--port", str(port),
                       "--warmup", str(args.warmup), "--repeats", str(args.repeats)]
            env = os.environ | {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "USE_LIBUV": "0"}
            processes.append(subprocess.Popen(command, cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT,
                                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
        for proc in processes:
            code = proc.wait(timeout=180)
            assert code == 0, f"Gloo rank failed ({code}); inspect rank logs"
    finally:
        for proc in processes:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)
        for handle in handles:
            handle.close()
    ranks = [json.loads((result_path(f"bonus/gloo_rank{rank}.json")).read_text()) for rank in range(args.world)]
    comparisons = []
    for index, size in enumerate(SIZES):
        rtts = ranks[0]["records"][index]["ping_pong_rtt_s"]
        bandwidth = 2 * size / statistics.median(rtts)
        # Time each iteration by the slowest rank, rather than optimistic rank0.
        slowest = [max(rank["records"][index]["all_reduce_s"][i] for rank in ranks) for i in range(args.repeats)]
        median = statistics.median(slowest)
        predicted = 2 * (args.world - 1) / args.world * size / bandwidth
        comparisons.append({"payload_bytes": size, "ping_pong_B_bytes_s": bandwidth,
                            "all_reduce_slowest_rank_samples_s": slowest, "all_reduce_median_s": median,
                            "ring_formula_s": predicted, "measured_over_formula": median / predicted,
                            "all_elements_verified": all(rank["records"][index]["all_elements_verified"] for rank in ranks)})
    result = {"created_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "world_size": args.world, "warmup": args.warmup, "repeats": args.repeats,
              "transport": "Gloo CPU over local TCP loopback; independent spawned interpreters",
              "B_definition": "2 * payload_bytes / median independently measured rank0->rank1->rank0 RTT",
              "formula": "2*(N-1)/N*S/B; bandwidth-only ring model, no latency/reduction/startup term",
              "wall_including_spawn_s": time.perf_counter() - started, "comparisons": comparisons}
    path = result_path("bonus/gloo.json")
    assert not path.exists()
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rank", type=int)
    parser.add_argument("--world", type=int, default=2)
    parser.add_argument("--port", type=int)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=21)
    options = parser.parse_args()
    assert options.world in (2, 3, 4)
    (main if options.rank is None else worker)(options)
