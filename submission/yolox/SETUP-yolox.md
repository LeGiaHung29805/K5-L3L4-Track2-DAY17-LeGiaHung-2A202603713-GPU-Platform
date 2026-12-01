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
.\.venv\Scripts\python.exe -m pip install -r submission/yolox/requirements-bonus.lock.txt
New-Item -ItemType Directory -Force data/yolox
git clone --branch 0.3.0 --depth 1 https://github.com/Megvii-BaseDetection/YOLOX.git data/yolox/YOLOX
git -C data/yolox/YOLOX rev-parse HEAD
$env:LAB_BONUS_RESULTS = 'data/bonus-rerun-01/results'
.\.venv\Scripts\python.exe -X utf8 -m submission.yolox.download_assets
.\.venv\Scripts\python.exe -X utf8 -m submission.yolox.benchmark pytorch
.\.venv\Scripts\python.exe -X utf8 -m submission.yolox.benchmark onnx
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
