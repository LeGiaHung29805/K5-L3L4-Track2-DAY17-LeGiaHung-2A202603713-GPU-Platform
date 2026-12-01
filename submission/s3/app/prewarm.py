"""In-cluster scheduled HPA floor adjustment; never executed by the local benchmark."""
import argparse
import json
from pathlib import Path
import ssl
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--minimum", type=int, required=True)
    args = parser.parse_args()
    if args.minimum < 1:
        parser.error("minimum must be positive")
    account = Path("/var/run/secrets/kubernetes.io/serviceaccount")
    token = (account / "token").read_text().strip()
    namespace = (account / "namespace").read_text().strip()
    context = ssl.create_default_context(cafile=str(account / "ca.crt"))
    body = json.dumps({"spec": {"minReplicas": args.minimum}}).encode()
    for name in ("visionlab-api", "visionlab-gpu"):
        url = f"https://kubernetes.default.svc/apis/autoscaling/v2/namespaces/{namespace}/horizontalpodautoscalers/{name}"
        request = urllib.request.Request(url, method="PATCH", data=body,
                                         headers={"Authorization": "Bearer " + token,
                                                  "Content-Type": "application/merge-patch+json"})
        with urllib.request.urlopen(request, context=context, timeout=10) as response:
            if response.status != 200:
                raise RuntimeError("HPA floor update failed")
        print(f"{name} minReplicas={args.minimum}")


if __name__ == "__main__":
    main()
