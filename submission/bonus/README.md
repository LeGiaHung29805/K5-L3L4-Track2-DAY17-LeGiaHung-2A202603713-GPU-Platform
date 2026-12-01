# Bonus local — đối chiếu tối đa +10

Nguồn công cụ: [SOURCE_AND_TOOL_STATEMENT](../SOURCE_AND_TOOL_STATEMENT.md).
Các lượt đo chạy trên laptop local của hồ sơ CP1–CP5; không dùng fixture.

| Mục rubric | Điểm đề nghị xem xét | Bằng chứng |
|---|---:|---|
| YOLOX setup tái lập | +2 | [SETUP-yolox](../yolox/SETUP-yolox.md), source/weights/image hash, inference GPU |
| YOLOX tối ưu có số đo | +2 | [RESULTS](../yolox/RESULTS.md), batch/FP16/NHWC, CPU stages, warmup/sync/median |
| ONNX chạy GPU và so output | +2 | [ONNX JSON](../../results/yolox/benchmark_onnx.json), placement profile và allclose |
| Gloo so công thức ring | +2 | [Phân tích](RESULTS.md), ping-pong B độc lập, mọi rank/tensor đúng |
| Python3.14t so sánh | +1 | [Phân tích](RESULTS.md), cùng binary/workload, GIL1/0, threads1/2/4 |
| Driver/CUDA/PyTorch và ladder | +1 đề nghị xét | [INSTALLATION](INSTALLATION.md): Windows device-install SUCCESS lượt mới, ký số/hash, CUDA/PyTorch sau cài đạt; lỗi wrapper được giữ |

Đã hoàn tất **hồ sơ kỹ thuật đề nghị xét +10**: YOLOX6 + Gloo2 +3.14t1 + cài đặt1.
[Closure](../../results/bonus/driver_setup/closure.json) COMPLETE; điểm chính thức và điều kiện tác giả do TA xác nhận.
Phần D chính67/67 ước tính giữ riêng. [PLAN](PLAN.md) được commit trước lượt đo.

## Hồ sơ cài đặt

[INSTALLATION](INSTALLATION.md) ghi từng tầng và lỗi thực tế. Windows device-install
đạt SUCCESS; NVIDIA suite lỗi hậu kỳ registry/CPL. PnPUtil259 là up-to-date, không
được tính thành một lượt cài mới. CUDA/PyTorch sau cài được kiểm độc lập.

## Chạy lại

Tại root với Python3.12/.venv và dependency theo [SETUP-yolox](../yolox/SETUP-yolox.md).
Để giữ raw đã công bố, đặt một thư mục kết quả mới dưới data/:

```powershell
$env:LAB_BONUS_RESULTS = 'data/bonus-rerun-01/results'
.\.venv\Scripts\python.exe -X utf8 -m submission.yolox.download_assets
.\.venv\Scripts\python.exe -X utf8 -m submission.yolox.benchmark pytorch
.\.venv\Scripts\python.exe -X utf8 -m submission.yolox.benchmark onnx
.\.venv\Scripts\python.exe -X utf8 -m submission.bonus.gloo_bench
.\.venv\Scripts\uv.exe python install 3.14.10t --install-dir data/python --cache-dir data/uv-cache --no-bin --no-registry
.\.venv\Scripts\python.exe -X utf8 -m submission.bonus.free_threading
.\.venv\Scripts\python.exe -X utf8 -m submission.bonus.verification_ladder --tag after_install
Remove-Item Env:LAB_BONUS_RESULTS
```

Mỗi lượt dùng thư mục mới; runner từ chối ghi đè raw JSON. Hai benchmark CPU/GPU
chạy tuần tự để giảm tranh chấp. Weights/source/Python/ONNX nằm trong data/,
không commit. Có [smoke test tái lập](../../results/bonus/reproduce_smoke.log)
sau khi cài lại wheel; mẫu smoke2/3 chỉ kiểm hoạt động, không thay số đo10/31 đã công bố.

## Tự kiểm

```text
python -m submission.bonus.verify_bonus
python -m submission.s3.verify_design
```

[Audit bonus](../../results/bonus/verification.json) đối chiếu raw timings, số học,
hash code snapshot, GIL, all-reduce, CUDA placement, ladder và raw core bất biến.
[Rubric toàn bài](../s3/RUBRIC_REVIEW.md), [báo cáo](../../report/individual/2A202603713_LeGiaHung.md).
