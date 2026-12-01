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
| 64KiB | 0.533 | 0.123 | 0.408 | 3.313× |
| 1024KiB | 1.418 | 0.739 | 1.026 | 1.388× |
| 4096KiB | 1.534 | 2.735 | 6.009 | 2.197× |
| 16384KiB | 1.231 | 13.625 | 19.163 | 1.406× |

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
| Tuần tự | 1.675932 | 1.628908 | 1.029× | 1.000× |
| 1 threads | 1.813900 | 1.647776 | 1.101× | 0.989× |
| 2 threads | 1.791260 | 0.903514 | 1.983× | 1.803× |
| 4 threads | 1.801552 | 0.552566 | 3.260× | 2.948× |

Raw [GIL bật](../../results/bonus/python314t_gil1.json),
[GIL tắt](../../results/bonus/python314t_gil0.json),
[đối chiếu](../../results/bonus/python314t_comparison.json),
[log](../../results/bonus/run_python314t.log),
[snapshot](code_snapshots/free_threading_measured.py). Hash executable, workload và
kết quả đều khớp giữa hai chế độ. Không so trực tiếp số tuyệt đối với matrixPython3.12
vì số task và runtime khác; dự đoán S2 ban đầu giữ nguyên.

GIL bật: threads không cải thiện W1 Python arithmetic. GIL tắt:4threads đạt
2.948× tuần tự, còn giới hạn bởi
overhead/thread scheduling và phần không song song. Tỉ số3.260×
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
