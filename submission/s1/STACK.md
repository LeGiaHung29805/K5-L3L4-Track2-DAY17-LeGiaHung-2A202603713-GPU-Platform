# Stack môi trường S1 · GPU local

Thông tin được đối chiếu từ `results/env.json` của lần chạy local hiện tại. Codex hỗ trợ thiết lập, sửa pipeline, thực thi và kiểm tra; số đo do benchmark gốc sinh ra. Học viên cần tự kiểm chứng và giải thích trong vấn đáp, đồng thời khai công cụ và mục đích sử dụng trong báo cáo cá nhân.

| Tầng | Phiên bản / thiết bị thực tế |
|---|---|
| Phần cứng | NVIDIA GeForce RTX 3050 Ti Laptop GPU, 4096 MiB, compute capability 8.6 (`sm_86`) |
| Driver NVIDIA | 572.70 |
| CUDA runtime của PyTorch | 12.6 |
| cuDNN | 91002 (mã phiên bản do PyTorch trả về) |
| Framework | PyTorch 2.14.1+cu126 |
| Thư viện vision | torchvision 0.29.1+cu126 |
| Python / OS | 3.12.10 / Windows 10 |

Chuỗi thực thi: pipeline Python → PyTorch/torchvision → CUDA runtime + cuDNN → driver NVIDIA → GPU `sm_86`.

## Kiểm chứng

- `python run.py check env`: CUDA khả dụng, có tên GPU và compute capability trong JSON.
- `python run.py check local`: Python, spawn và IO đều đạt; xem `results/local.json`.
- `python run.py s1 data`: dùng lại tập CIFAR-10 đã chuẩn bị, 10.000 train và 2.000 test cân bằng 10 lớp.
- Baseline và các lượt tối ưu phải có `device: cuda`, `valid: true`, cùng thông tin máy trong raw benchmark.

## Hai câu hỏi của đề

**Wheel cần runtime mới hơn khả năng driver:** nếu vượt phạm vi tương thích mà driver hỗ trợ, lỗi nằm ở ranh giới driver/runtime, trước khi có một phép đo GPU hợp lệ. Biểu hiện có thể là CUDA không khởi tạo được hoặc thông báo driver không đủ mới. Không suy ra tương thích chỉ bằng so sánh số phiên bản; CUDA còn có quy tắc minor-version compatibility. Với máy này, phép chạy GPU thực tế xác nhận runtime đang hoạt động.

**Image chỉ chứa mã cho `sm_90`:** GPU hiện tại là `sm_86`, nên không chạy được kernel chỉ có binary `sm_90`; có thể gặp lỗi không có kernel image phù hợp. Muốn chạy phải có mã cho kiến trúc tương thích hoặc PTX mà GPU/driver hiện tại có thể biên dịch; PTX dành riêng cho kiến trúc mới hơn không làm GPU cũ trở thành `sm_90`.

## Nguồn

- [NVIDIA CUDA compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html)
- [CUDA 12.6 Programming Guide, binary compatibility](https://docs.nvidia.com/cuda/archive/12.6.3/cuda-c-programming-guide/index.html#binary-compatibility)
- [PyTorch AMP: autocast và GradScaler](https://docs.pytorch.org/docs/2.14/amp.html)
- [PyTorch tuning guide: channels-last và chuẩn bị dữ liệu](https://docs.pytorch.org/tutorials/recipes/recipes/tuning_guide.html)
- [PyTorch SGD: fused implementation đã thử và loại do loss không hữu hạn](https://docs.pytorch.org/docs/2.14/generated/torch.optim.SGD.html)
- Bằng chứng chính: `results/env.json`, `results/local.json`, `results/s1/bench_baseline.json`.
