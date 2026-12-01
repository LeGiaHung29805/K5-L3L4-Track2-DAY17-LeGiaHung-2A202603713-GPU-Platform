# VisionLab HTTP prototype

Run from the repository root with the existing CUDA `.venv`. The model checkpoint
`results/s1/ckpt_train_batch32.pt` and `data/cifar10k.npz` are local artifacts and are
excluded from Git as required by SUBMISSION. The original measured artifact hash
is recorded in the CP5 JSON and model-contract ConfigMap.

```text
.venv/Scripts/python.exe -m submission.s3.app.server --role worker --port 31871
.venv/Scripts/python.exe -m submission.s3.app.server --role gateway --port 31872 --upstream http://127.0.0.1:31871
```

Use separate terminals. Both default to loopback; `/readyz` is successful only
after the worker has loaded and warmed the model. Gateway readiness also checks
the worker. `/stats` returns the model hashes, counts and CUDA allocated peak;
`/metrics` exports the metrics used by the proposed adapter rules.

POST `/classify` with JSON containing a string `request_id` and `image_b64`.
The latter must be base64 of exactly 3,072 raw RGB bytes, shape 32×32×3, **not a
JPEG file**. The maximum request body is 8,192 bytes. A successful response contains
class_id, label, confidence, decision and the actual model SHA. Every output is
advisory; the measured one-epoch model is unsuitable for automatic grading.

```text
.venv/Scripts/python.exe -m submission.s3.app.benchmark
.venv/Scripts/python.exe -m submission.s3.app.benchmark --stream-only
```

These commands start and clean up their own processes. The first measures direct
worker HTTP and gateway→GPU; the second schedules arrivals at 200/350/500 RPS and
includes dispatch delay in latency. Both are single-host tests. Preserve existing
JSON/logs under a new run directory or commit before measuring again: default
filenames are overwritten by a new invocation. Never present a new invocation
as the original measurement.

`Dockerfile` has separate gateway/worker targets; build commands and cluster
prerequisites are in [DESIGN.md](../DESIGN.md). Images have not been built or
published in this task. The Ingress domain is an `.invalid` example; replace it,
provision its TLS Secret and configure the campus IngressClass/device auth before
deployment. No real secret is committed. `prewarm.py` is intended only for the
manifest's restricted service account inside an explicitly deployed cluster.
