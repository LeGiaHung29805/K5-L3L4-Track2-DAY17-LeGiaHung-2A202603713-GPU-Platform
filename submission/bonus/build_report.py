"""Derive bonus tables from immutable raw results, then render the written record."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def write(name, text):
    (ROOT / name).write_text(text.strip() + "\n", encoding="utf-8", newline="\n")


def main():
    pt, ort = read("results/yolox/benchmark_pytorch.json"), read("results/yolox/benchmark_onnx.json")
    gloo = read("results/bonus/gloo.json")
    gil_on, gil_off = [read(f"results/bonus/python314t_gil{g}.json") for g in (1, 0)]
    comparison = read("results/bonus/python314t_comparison.json")
    baseline = pt["runs"][0]
    best = max(pt["runs"], key=lambda row: row["images_per_s"])
    table = "\n".join(f"| {r['tag']} | {r['batch']} | {r['median_ms']['forward_ms']:.3f} | {r['median_ms']['total_ms']:.3f} | {r['images_per_s']:.2f} | {r['images_per_s']/baseline['images_per_s']:.3f}× | {r['end_to_end_p95_ms']:.3f} |" for r in pt["runs"])
    stages = "\n".join(f"| {r['tag']} | " + " | ".join(f"{r['median_ms'][k]:.3f}" for k in ["preprocess_ms", "h2d_ms", "forward_ms", "d2h_ms", "nms_cpu_ms"]) + " |" for r in pt["runs"])
    write("submission/yolox/RESULTS.md", f"""
# YOLOX-tiny: baseline, tối ưu và ONNX CUDA

Nguồn công cụ: [SOURCE_AND_TOOL_STATEMENT](../SOURCE_AND_TOOL_STATEMENT.md).
Kế hoạch và guard có trước phép đo: [PLAN](../bonus/PLAN.md), commit3a5569b.
Môi trường và lệnh tái lập: [SETUP-yolox](SETUP-yolox.md).

## Phương pháp

RTX3050Ti Laptop4GiB; cùng weights, cùng ảnh dog.jpg, inputBGR416×416,
letterbox114, confidence.25/NMS.45. Mỗi batch lặp cùng ảnh mẫu; không đọc đĩa
trong timing. Warmup10,31 mẫu; synchronize CUDA trước clock, median wall-clock
và p95. Tiền xử lý, NMS và chuyển output FP32 chạy trên CPU; forward trên GPU.
Hai CPU thread PyTorch và một thread OpenCV được cố định. Raw cold riêng gồm
chạy đầu tiên sau chuyển model; không gộp với hot median hoặc thời gian import.

Guard đặt trước: output hữu hạn; số detection/lớp giữ nguyên; ghép cùng lớp
IoU≥.95 và sai lệch score≤.02. Cả sáu cấu hình giữ5detection và đạt guard.
Đây là kiểm ảnh mẫu; chưa đo COCO mAP hoặc tập ảnh đa dạng. FP16 không bit-exact:
raw box có thể lệch tới7.471px ở anchor nền dù box sau NMS khớp tốt.

## Baseline và các thay đổi

Raw: [benchmark_pytorch.json](../../results/yolox/benchmark_pytorch.json),
[log](../../results/yolox/run_pytorch.log). Snapshot đúng hash:
[benchmark_initial.py](code_snapshots/benchmark_initial.py).

| Cấu hình | Batch | Forward ms/batch | Tổng ms/batch | Ảnh/s tổng | Speed-up | p95 ms/batch |
|---|---:|---:|---:|---:|---:|---:|
{table}

Batch4 FP32 tăng throughput≈{pt['runs'][1]['images_per_s']/baseline['images_per_s']:.2f}×;
batch8 tăng≈{best['images_per_s']/baseline['images_per_s']:.2f}× nhưng latency/batch tăng.
FP16 riêng giảm throughput còn≈{pt['runs'][3]['images_per_s']/baseline['images_per_s']:.2f}×;
channels_last riêng gần như không thay đổi. Tổ hợp FP16/NHWC/batch4 không thắng
batch4FP32. Không chọn cấu hình chỉ vì precision thấp hơn.

## Nút thắt và thay đổi không giúp ích

Giả thuyết trước đo là forward GPU và overhead theo batch; sau đo, forward
baseline chiếm phần lớn thời gian. Khi batch tăng, chi phí CPU theo số ảnh trở
thành đáng kể. Các số dưới là median từng stage độc lập, nên tổng các median
không nhất thiết bằng median tổng.

| Cấu hình | Preprocess CPU ms | H2D ms | Forward GPU ms | D2H ms | NMS CPU ms |
|---|---:|---:|---:|---:|---:|
{stages}

Ở batch8, preprocess+NMS có median riêng cộng≈
{pt['runs'][2]['median_ms']['preprocess_ms']+pt['runs'][2]['median_ms']['nms_cpu_ms']:.2f}ms/batch,
cùng bậc với forward {pt['runs'][2]['median_ms']['forward_ms']:.2f}ms. Trong lượt tổ hợp,
preprocess còn tăng dù thuật toán tiền xử lý giữ nguyên: đây là biến thiên tải/
cấp phát/scheduling của một máy đang dùng, không phải bằng chứng FP16 làm CPU
resize chậm. Chưa đo nhiệt độ, occupancy hoặc CUDA kernel trace để kết luận nguyên
nhân FP16 chậm. Kết quả hỗ trợ chọn batch FP32 trên máy này, không kết luận FP16
luôn chậm. Mỗi cấu hình chỉ có một cửa sổ đo31mẫu; cần nhiều vòng xen kẽ để suy rộng.

## ONNX trên GPU thật

Export opset17, input cố định1×3×416×416, output1×3549×85; checkpoint/source không đổi.
Raw: [benchmark_onnx.json](../../results/yolox/benchmark_onnx.json),
[log thành công](../../results/yolox/run_onnx.log),
[snapshot đúng hash](code_snapshots/benchmark_onnx_measured.py).

ONNX Runtime1.22.0 CUDAExecutionProvider có **{ort['profile_provider_events']['CUDAExecutionProvider']} sự kiện node CUDA**
trong profiler; không có sự kiện compute của CPUExecutionProvider ở lần kiểm.
CPU provider có đăng ký để hỗ trợ runtime; không suy ra chạy GPU chỉ từ tên provider.
Profiler kết thúc trước warmup/timing. Các node và file profile đầy đủ nằm trong JSON.

- Raw allclose rtol/atol1e-3 đạt; box abs max{ort['comparison']['raw_box_abs_max']:.6f}px,
  score abs max{ort['comparison']['raw_score_abs_max']:.8f}; mean abs{ort['comparison']['raw_mean_abs']:.9f}.
- Cùng5detection; min matched IoU{ort['comparison']['matched_min_iou']:.9f},
  max score abs{ort['comparison']['matched_max_score_abs']:.8f}.
- Median session.run H2D+graph+D2H **{ort['median_ms']['session_h2d_forward_d2h_ms']:.3f}ms**;
  tổng **{ort['median_ms']['total_ms']:.3f}ms**, **{ort['images_per_s']:.2f}ảnh/s**,
  p95 tổng{ort['end_to_end_p95_ms']:.3f}ms.
- So cùng batch1, throughput tổng≈{ort['images_per_s']/baseline['images_per_s']:.3f}× baseline PyTorch.
  Không so trực tiếp session.run với forward-only; session.run gồm cả copy.

Lượt ONNX đầu lỗi assertion allclose được giữ ở
[run_onnx_attempt1.log](../../results/yolox/run_onnx_attempt1.log). Sau khi tắt TF32
ở cả PyTorch và CUDAExecutionProvider, raw check đạt. Không nới tolerance hoặc
sửa output để che lỗi. Cảnh báo ScatterND và legacy exporter vẫn ở log;
guard chỉ xác nhận shape/input đã kiểm, chưa bảo đảm mọi ảnh.

## Nguồn

- [YOLOX0.3.0](https://github.com/Megvii-BaseDetection/YOLOX/tree/0.3.0), Apache-2.0: model, letterbox contract và CPU postprocess.
- [ORT CUDA compatibility/DLL loading](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html): dùng CUDA/cuDNN cùng major với PyTorch, import torch trước session.
- [Thử thách của đề](../../docs/yolox-challenge.md): ba tiêu chí2+2+2điểm.
""")
    gloo_table = "\n".join(f"| {r['payload_bytes']/1024:.0f}KiB | {r['ping_pong_B_bytes_s']/1e9:.3f} | {r['ring_formula_s']*1000:.3f} | {r['all_reduce_median_s']*1000:.3f} | {r['measured_over_formula']:.3f}× |" for r in gloo["comparisons"])
    thread_table = "\n".join(f"| {'Tuần tự' if n=='0' else n+' threads'} | {gil_on['median_s'][n]:.6f} | {gil_off['median_s'][n]:.6f} | {comparison['free_vs_gil_enabled_speedup_by_threads'][n]:.3f}× | {gil_off['speedup_vs_same_interpreter_sequential'][n]:.3f}× |" for n in ['0','1','2','4'])
    write("submission/bonus/RESULTS.md", f"""
# Gloo, Python3.14t và verification ladder

Nguồn công cụ: [SOURCE_AND_TOOL_STATEMENT](../SOURCE_AND_TOOL_STATEMENT.md).
[Kế hoạch trước đo](PLAN.md); [mục lục bonus và lệnh](README.md).

## Gloo CPU all-reduce — hồ sơ +2

Hai process độc lập, spawn trên cùng laptop; Gloo CPU qua TCP loopback,
torch.set_num_threads(1)/OMP1/MKL1. RAM trống hạn chế nên dùng2process, trong
phạm vi2–4của đề. Warmup5,21 mẫu mỗi kích thước. Barrier trước timer;
fill/kiểm tổng và startup nằm ngoài timer. Mỗi iteration lấy thời gian rank chậm
nhất, sau đó median. Mọi phần tử ở mọi rank đều được kiểm bằng tổngN(N+1)/2=3.

B đo độc lập bằng ping-pong rank0→rank1→rank0:
`B=2S/median(RTT)`, không suy B từ chính all-reduce. Đối chiếu
`T_ring=2(N−1)/N × S/B`; vớiN=2, hệ số=1.

| Payload/rank | B GB/s thập phân | Công thức ring ms | Đo all-reduce ms | Đo / công thức |
|---|---:|---:|---:|---:|
{gloo_table}

Raw: [gloo.json](../../results/bonus/gloo.json),
[rank0](../../results/bonus/gloo_rank0.json), [rank1](../../results/bonus/gloo_rank1.json),
[log](../../results/bonus/run_gloo.log); [snapshot](code_snapshots/gloo_measured.py).

Sai lệch tăng ở payload nhỏ do công thức chỉ có bandwidth; chưa tính latency
các pha, CPU reduction/copy, scheduling và contention RAM. Ping-pong tuần tự
không mô phỏng hoàn toàn truyền hai chiều đồng thời. Với4MiB, tỉ lệ cũng cao:
21mẫu trên laptop chung RAM/CPU không cho phép kết luận chỉ latency gây chênh lệch.
Gloo tự chọn thuật toán; không ép hoặc xác nhận kernel ring. Đây là so với mô hình
ring lý tưởng, không phải phép đo băng thông liên máy hoặc NCCL trên GPU.

[PyTorch distributed2.14](https://docs.pytorch.org/docs/2.14/distributed.html)
mô tả Gloo cho CPU và collective đồng bộ. `TCPStore(use_libuv=False)` dùng đường
Windows tương thích; store và process-group luôn được đóng, process lỗi có timeout.

## Python3.14t — hồ sơ +1

CPython3.14.10 free-threading build do uv0.13.10 tải local, không đổi Python/PATH
hệ thống. Cùng một executable, bật/tắt GIL bằng `-X gil=1/0`; Py_GIL_DISABLED=1
và `sys._is_gil_enabled()` được kiểm sau import và sau benchmark. Cùng W1 frozen,
12task×800.000 vòng/task, không sửa mã workload; ba lượt và xoay thứ tự mode trong
mỗi lượt. Timing gồm tạo/đóng ThreadPoolExecutor; warmup bằng một lần chạy tuần tự.

| Mode | GIL bật s | GIL tắt s | GIL bật / tắt | Tốc độ so tuần tự cùng GIL tắt |
|---|---:|---:|---:|---:|
{thread_table}

Raw [GIL bật](../../results/bonus/python314t_gil1.json),
[GIL tắt](../../results/bonus/python314t_gil0.json),
[đối chiếu](../../results/bonus/python314t_comparison.json),
[log](../../results/bonus/run_python314t.log),
[snapshot](code_snapshots/free_threading_measured.py). Hash executable, workload và
kết quả đều khớp giữa hai chế độ. Không so trực tiếp số tuyệt đối với matrixPython3.12
vì số task và runtime khác; dự đoán S2 ban đầu giữ nguyên.

GIL bật: threads không cải thiện W1 Python arithmetic. GIL tắt:4threads đạt
{gil_off['speedup_vs_same_interpreter_sequential']['4']:.3f}× tuần tự, còn giới hạn bởi
overhead/thread scheduling và phần không song song. Tỉ số{comparison['free_vs_gil_enabled_speedup_by_threads']['4']:.3f}×
là giữa cùng4threads ở hai mode, khác mẫu số với2.948×. Các lượt GIL bật rồi tắt
chưa xen kẽ hai interpreter, không có affinity hoặc nhiệt độ CPU, nên kết quả là
quan sát local với ba mẫu/mode, không phải bảo đảm scaling trên mọi máy.

Theo [tài liệu Python3.14](https://docs.python.org/3.14/howto/free-threading-python.html),
extension không hỗ trợ có thể bật lại GIL; vì vậy phải kiểm trạng thái sau import.
[uv Python variants](https://docs.astral.sh/uv/concepts/python-versions/#free-threaded-python)
hướng dẫn cài bản free-threaded. Lỗi alias junction khi dò executable lần đầu
được lưu [log](../../results/bonus/run_python314t_attempt1.log); sửa bằng resolve/deduplicate.

## Driver → CUDA runtime → PyTorch — hồ sơ +1 cần đối chiếu lịch sử

[driver_install_evidence.json](../../results/bonus/driver_install_evidence.json)
trích log Windows `setupapi.dev.20250418_202233.log`, dòng40159–40984:
NVIDIA Installer nhập nvaci.inf cho RTX3050Ti, phiên bản32.0.15.7270=572.70,
Section start18/04/2025 20:21:50.418, end20:22:33.697, **Exit statusSUCCESS**.
Đối chiếu thêm cachedINF DriverVer03/03/2025 và driver hiện tại từ nvidia-smi.
Hash log nguồn, hash block, số dòng và quy tắc che device-instance được lưu;
không công bố toàn bộ log Windows.

Ngày01/12/2026, wheel PyTorch2.14.1+cu126 được cài lại trong .venv bằng pip
`--force-reinstall --no-deps --no-index`; không thay phiên bản dependency.
[Log pip](../../results/bonus/install_pytorch_cuda.log) và
[biên nhận wheel/hash](../../results/bonus/local_install_receipt.json) xác nhận
CUDA12.6 runtime/cuDNN9 đi cùng wheel. Đây là runtime, không phải bộ toolkit/nvcc.
[Hướng dẫn của đề](../../guide/index.html) cũng phân biệt runtime đi kèm wheel với toolkit.

Ladder sau cài: [JSON](../../results/bonus/verification_ladder_after_install.json),
[log](../../results/bonus/run_verification_ladder_after_install.log): nvidia-smi,
cuInit/cuDriverGetVersion, torch.cuda, matmul/conv CPU↔GPU đúng tolerance,
backward hữu hạn, optimizer cập nhật weights và loss0.38139→0.31877.
YOLOX và ONNX CUDA cũng được smoke-test lại sau cài.

Log lịch sử chứng minh driver được cài trên máy, **không xác minh ai bấm cài**.
Không ghi đã cài driver mới hôm nay. Hồ sơ đủ9điểm ở ba nhóm trên; +1tự cài
được trình riêng để TA đối chiếu lịch sử/điều kiện, chưa tự nhận chắc chắn.
Không cần cài lại driver hệ thống chỉ để tạo ảnh chụp mới.
""")
    write("submission/bonus/README.md", """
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
| Driver/CUDA/PyTorch và ladder | +1 cần TA đối chiếu | Log cài driver18/04/2025, cài wheel local hôm nay, [ladder](../../results/bonus/verification_ladder_after_install.json); log không chứng minh danh tính người cài |

Có bằng chứng đo cho **9điểm**, và hồ sơ kỹ thuật để xét thêm1điểm cài đặt.
Không cộng tự động thành10; điểm bonus và điều kiện tác giả do TA xác nhận.
Phần D chính67/67 ước tính giữ riêng. [PLAN](PLAN.md) được commit trước lượt đo.

## Chạy lại

Tại root với Python3.12/.venv và dependency theo [SETUP-yolox](../yolox/SETUP-yolox.md).
Để giữ raw đã công bố, đặt một thư mục kết quả mới dưới data/:

```powershell
$env:LAB_BONUS_RESULTS = 'data/bonus-rerun-01/results'
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.yolox.download_assets
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.yolox.benchmark pytorch
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.yolox.benchmark onnx
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.bonus.gloo_bench
.\\.venv\\Scripts\\uv.exe python install 3.14.10t --install-dir data/python --cache-dir data/uv-cache --no-bin --no-registry
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.bonus.free_threading
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.bonus.verification_ladder --tag after_install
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
""")
    write("submission/yolox/SETUP-yolox.md", """
# Thiết lập YOLOX-tiny trên Windows/GPU local

Nguồn công cụ: [SOURCE_AND_TOOL_STATEMENT](../SOURCE_AND_TOOL_STATEMENT.md).
Kết quả: [RESULTS](RESULTS.md); tiêu chí: [yolox-challenge](../../docs/yolox-challenge.md).

## Source, weights, ảnh và phiên bản

Source chính thức [Megvii YOLOX](https://github.com/Megvii-BaseDetection/YOLOX)
Apache-2.0, tag0.3.0, commit419778480ab6ec0590e5d3831b3afb3b46ab2aa3.
Weights [release0.1.1rc0](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.pth)
40.755.013bytes, SHA2569de513de589ac98bb92d3bca53b5af7b9acfa9b0bacb831f7999d0f7afaee8f0.
Ảnh [dog.jpg0.3.0](https://github.com/Megvii-BaseDetection/YOLOX/blob/0.3.0/assets/dog.jpg)
163.759bytes, SHA2565a9522051c3cec2bbd2f6323fccba32e8fbf3ddcc2b3e2fd46b04c720bc6f866.
Đường dẫn/hash nằm trong [assets.json](../../results/yolox/assets.json).

| Tầng | Phiên bản thực tế |
|---|---|
| OS/Python | Windowsx64/Python3.12.10 |
| GPU/driver | RTX3050Ti Laptop4GiB/572.70 |
| torch/torchvision | 2.14.1+cu126/0.29.1+cu126 |
| CUDA runtime/cuDNN | 12.6/9.10.2 |
| numpy/OpenCV | 2.5.5/4.11.0.86 |
| ONNX/ORT GPU | 1.18.0/1.22.0 |

Tất cả dependency thực tế được pin trong
[requirements-bonus.lock.txt](requirements-bonus.lock.txt), không dùng đường dẫn
wheel tuyệt đối của máy trong lockfile. [Log cài dependency](../../results/bonus/install_dependencies.log).

## Lệnh trên checkout mới

Python phải là3.12x64. Tại root repo đã clone, tạo .venv nếu chưa có; không ghi
đè môi trường đang dùng nếu đã cài đúng phiên bản.

```powershell
python --version
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r submission/yolox/requirements-bonus.lock.txt
New-Item -ItemType Directory -Force data/yolox
git clone --branch 0.3.0 --depth 1 https://github.com/Megvii-BaseDetection/YOLOX.git data/yolox/YOLOX
git -C data/yolox/YOLOX rev-parse HEAD
$env:LAB_BONUS_RESULTS = 'data/bonus-rerun-01/results'
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.yolox.download_assets
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.yolox.benchmark pytorch
.\\.venv\\Scripts\\python.exe -X utf8 -m submission.yolox.benchmark onnx
Remove-Item Env:LAB_BONUS_RESULTS
```

Nếu source đã tồn tại, kiểm commit rồi dùng lại; không clone đè. Đặt thư mục kết
quả mới ở mỗi lần đo. Asset downloader kiểm SHA; đọc checkpoint bằng
torch.load(weights_only=True), strict=True, không thực thi pickle tùy ý.
Inference không cần train, dataset COCO, pip install-e YOLOX hoặc extension C++.
Mã wrapper thêm source checkout vào sys.path; không sửa source YOLOX.

## Lỗi thực tế và cách xử lý

1. Git trên Windows báo hai fileJava Android chỉ khác chữhoa/thường. Các file này
   thuộc demoAndroid, không thuộc đường chạy Python. Giữ tag/source; import,
   load toàn bộ weights và forwardCUDA đã kiểm thành công:
   [setup_smoke.log](../../results/yolox/setup_smoke.log).
2. Upstream requirements pin ONNX1.8.1/ORT1.8.0 và gồm dependency training.
   Không ép bộ cũ vào Python3.12; dùng dependency inference trong lockfile.
   Đây là lựa chọn tương thích đọc từ source, không ghi thành lỗi build đã xảy ra.
3. `uv.exe` từ WinGet alias có sẵn không khởi chạy được. Cài uv0.13.10 trong
   .venv và gọi đường dẫn .venv/Scripts/uv.exe. Không đổi PATH/Python hệ thống.
4. ONNX export được nhưng assertion np.allclose(rtol=atol1e-3) thất bại ở lượt đầu:
   [log nguyên bản](../../results/yolox/run_onnx_attempt1.log). Tắt TF32 cho cả
   PyTorch và CUDAExecutionProvider, giữ tolerance; lượt sau raw/detection guard đạt.
5. Export legacy có DeprecationWarning; chọn rõ dynamo=False/opset17 để dùng
   graph YOLOX0.3.0 tĩnh. ORT cảnh báo ScatterND; giữ cảnh báo, kiểm output số và
   detection trên ảnh demo. Không suy ra graph đã kiểm mọi shape/ảnh.
6. ORT dùng CUDA12/cuDNN9 DLL trong wheel PyTorch: import torch trước tạo session,
   theo [tài liệu ORT](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html).
   Không cài gói onnxruntime CPU cạnh onnxruntime-gpu. pip check đạt.

Log native ORT trên Windows có đoạnUTF16 đan với outputPythonUTF8; raw log được
giữ nguyên. JSON kết quả UTF8 dùng để đọc số; không sửa log để xóa cảnh báo.
Weights/source/ONNX/Python tải về đều ở data/ đã ignore, không nằm trong repo public.
""")
    closure_path = ROOT / "results/bonus/driver_setup/closure.json"
    closure = json.loads(closure_path.read_text()) if closure_path.exists() else {}
    if closure.get("installation_evidence_complete"):
        path = ROOT / "submission/bonus/RESULTS.md"
        text = path.read_text(encoding="utf-8").split("## Driver → CUDA runtime → PyTorch")[0]
        text += """## Driver → CUDA runtime → PyTorch — hồ sơ đề nghị +1

[INSTALLATION](INSTALLATION.md) tập hợp bộ cài NVIDIA ký số,1.031hash payload,
CIM/registry/INF, đối chiếu DLL theo wheel gốc và CUDA API trực tiếp.
[Windows device-install](../../results/bonus/driver_setup/windows_device_install.json)
ghi SUCCESS trong lượt cài hiện tại, giải quyết khoảng trống chỉ có log2025.
[Audit sau cài](../../results/bonus/driver_setup/stack_audit_after_driver.json) đạt.

Lỗi registry/CPL hậu kỳ của NVIDIA được giữ nguyên. PnPUtil sau đó trả259 và báo
up-to-date; không đổi mã đó thành0 hoặc ghi cả bộ cài NVIDIA thành công.
Nguồn cài driver là log Windows device stage, tách khỏi trạng thái wrapper.
Chi tiết và mọi lỗi nằm trong INSTALLATION; điểm chính thức cần TA xác nhận.
"""
        write("submission/bonus/RESULTS.md", text)
        path = ROOT / "submission/bonus/README.md"
        text = path.read_text(encoding="utf-8")
        text = text.replace("+1 cần TA đối chiếu", "+1 đề nghị xét")
        text = text.replace("Log cài driver18/04/2025, cài wheel local hôm nay, [ladder](../../results/bonus/verification_ladder_after_install.json); log không chứng minh danh tính người cài", "[INSTALLATION](INSTALLATION.md): Windows device-install SUCCESS lượt mới, ký số/hash, CUDA/PyTorch sau cài đạt; lỗi wrapper được giữ")
        text = text.replace("Có bằng chứng đo cho **9điểm**, và hồ sơ kỹ thuật để xét thêm1điểm cài đặt.\nKhông cộng tự động thành10; điểm bonus và điều kiện tác giả do TA xác nhận.", "Đã hoàn tất **hồ sơ kỹ thuật đề nghị xét +10**: YOLOX6 + Gloo2 +3.14t1 + cài đặt1.\n[Closure](../../results/bonus/driver_setup/closure.json) COMPLETE; điểm chính thức và điều kiện tác giả do TA xác nhận.")
        text = text.replace("## Chạy lại", "## Hồ sơ cài đặt\n\n[INSTALLATION](INSTALLATION.md) ghi từng tầng và lỗi thực tế. Windows device-install\nđạt SUCCESS; NVIDIA suite lỗi hậu kỳ registry/CPL. PnPUtil259 là up-to-date, không\nđược tính thành một lượt cài mới. CUDA/PyTorch sau cài được kiểm độc lập.\n\n## Chạy lại")
        write("submission/bonus/README.md", text)
    summary = {"created_utc": datetime.now(timezone.utc).isoformat(),
               "pytorch_best_tag": best["tag"], "pytorch_best_images_s": best["images_per_s"],
               "pytorch_speedup": best["images_per_s"] / baseline["images_per_s"],
               "onnx_images_s": ort["images_per_s"],
               "free_threaded_4_vs_gil_4": comparison["free_vs_gil_enabled_speedup_by_threads"]["4"],
               "technical_evidence_points": 10 if closure.get("installation_evidence_complete") else 9,
               "installation_closure": closure.get("status", "not available"),
               "official_bonus_score": None}
    write("results/bonus/summary.json", json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
