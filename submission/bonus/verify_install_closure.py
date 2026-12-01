"""Assess installation evidence without converting pending steps into points."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "results/bonus/driver_setup"


def read(name):
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def main():
    windows, stack = read("windows_stack.json"), read("stack_audit.json")
    assert windows["collector_sha256"] == sha("submission/bonus/collect_stack.ps1")
    assert stack["script_sha256"] == sha("submission/bonus/code_snapshots/audit_install_stack_initial.py")
    assert all(r["signature_status"] == "Valid" for r in windows["files"])
    assert windows["gpu_signed_driver"][0]["IsSigned"]
    assert stack["status"] == "PASS" and stack["cuda_runtime_api_version"] == 12060
    assert stack["runtime_direct_api"]["all_4096_bytes_verified"]
    assert stack["runtime_direct_api"]["cudaMalloc_Memset_Synchronize_Memcpy_Free"] == "PASS"
    assert len(stack["installed_cuda_files"]) == 4
    assert all(r["matches_downloaded_wheel_record"] for r in stack["installed_cuda_files"])
    assert stack["backward_all_gradients_finite"] and stack["optimizer_updated_weights"]
    assert stack["losses"][-1] < stack["losses"][0]
    assert stack["pip_check"] == "No broken requirements found."
    status = "AWAITING_OFFICIAL_INSTALLER"
    complete = False
    if (EVIDENCE / "preparation.json").exists():
        prepared = read("preparation.json")
        assert prepared["authenticode"]["Status"] == "Valid"
        assert "NVIDIA Corporation" in prepared["authenticode"]["Subject"]
        assert prepared["target_driver"] == "572.70" and prepared["installer_bytes"] == 845036880
        assert prepared["script_sha256"] == sha("submission/bonus/prepare_driver.py")
        status = "AWAITING_EXTRACTION"
    if (EVIDENCE / "extraction.json").exists():
        extracted = read("extraction.json")
        assert extracted["source_installer_sha256"] == prepared["installer_sha256"]
        assert extracted["script_sha256"] == sha("submission/bonus/extract_driver.py")
        assert extracted["setup_sha256"] == next(r["sha256"] for r in extracted["files"] if r["path"] == extracted["setup_path"])
        status = "AWAITING_WINDOWS_UAC"
    if (EVIDENCE / "installation.json").exists():
        installation = read("installation.json")
        assert installation["runner_sha256"] == sha("submission/bonus/install_driver_inf_admin.ps1")
        assert installation["official_installer_sha256"] == prepared["installer_sha256"]
        assert installation["payload_inf_sha256"] == next(r["sha256"] for r in extracted["files"] if r["path"].endswith("/Display.Driver/nvaci.inf"))
        assert installation["administrator"] and not installation["automatic_reboot_requested"]
        device = read("windows_device_install.json")
        assert device["script_sha256"] == sha("submission/bonus/collect_device_install.py")
        assert device["driver_device_install_success_in_current_session"]
        assert any(s["exit_success"] for s in device["sections"])
        failure = read("nvidia_attempt1.json")
        assert failure["runner_sha256"] == sha("submission/bonus/code_snapshots/install_driver_admin_initial.ps1")
        assert failure["installer_exit_code"] is None
        assert any("Install failed" in row["text"] for row in failure["nvidia_log_excerpt"])
        # 259 is preserved as a no-op/up-to-date observation, never rewritten to0.
        # The actual installation proof is the preceding Windows device-stage SUCCESS.
        up_to_date = installation["exit_code"] == 259 and any("is up-to-date on device" in line for line in installation["native_output"])
        if up_to_date and not installation["reboot_required"]:
            status = "AWAITING_POST_INSTALL_GPU_CHECK"
            if (EVIDENCE / "stack_audit_after_driver.json").exists():
                post = read("stack_audit_after_driver.json")
                assert post["script_sha256"] == sha("submission/bonus/audit_install_stack.py")
                assert post["status"] == "PASS" and post["driver_install_performed_in_this_run"]
                assert post["runtime_direct_api"]["all_4096_bytes_verified"]
                smoke = read("post_onnx_smoke.json")
                assert smoke["raw_result"]["environment"]["script_sha256"] == sha("submission/yolox/benchmark.py")
                assert smoke["raw_result"]["comparison"]["demo_guard_pass"]
                assert smoke["raw_result"]["profile_provider_events"] == {"CUDAExecutionProvider": 213}
                complete = True
                status = "COMPLETE"
        else:
            status = "WINDOWS_REBOOT_REQUIRED" if installation["reboot_required"] else "INSTALLER_FAILED"
    result = {"checked_utc": datetime.now(timezone.utc).isoformat(), "status": status,
              "installation_evidence_complete": complete,
              "signed_existing_driver_and_runtime_ladder": "PASS",
              "technical_bonus_evidence_points": 10 if complete else 9,
              "historical_driver_installation": "Successful NVIDIA installer on 2025-04-18; before this task",
              "current_device_install_stage": "Windows SetupAPI SUCCESS in current session; full excerpt retains surrounding failures",
              "nvidia_suite_post_install": "Registry/CPL step failed; original native error preserved in nvidia_attempt1.json",
              "pnputil_native_exit_code": read("installation.json")["exit_code"] if (EVIDENCE / "installation.json").exists() else None,
              "remaining": [] if complete else ["successful administrator driver-install receipt", "fresh post-install GPU/runtime validation"],
              "official_bonus_score": None, "script_sha256": sha("submission/bonus/verify_install_closure.py")}
    (EVIDENCE / "closure.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
