# Hồ sơ driver, CUDA runtime và PyTorch local

Nguồn công cụ: [SOURCE_AND_TOOL_STATEMENT](../SOURCE_AND_TOOL_STATEMENT.md).
Đối chiếu nguyên văn [rubric](../../RUBRIC.md): “Tự cài driver, CUDA và PyTorch
trên GPU local, có verification ladder”, tối đa +1. Điểm chính thức cần kết quả chấm.

## Bằng chứng đã kiểm chứng

| Tầng | Lệnh hoặc phép kiểm | Bằng chứng |
|---|---|---|
| Lịch sử cài driver | Windows SetupAPI: NVIDIA Installer, 18/04/2025, SUCCESS | [Trích đoạn có hash/số dòng](../../results/bonus/driver_install_evidence.json) |
| Sản phẩm Windows đang cài | CIM signed-driver + registry uninstall: 572.70, InstallDate20250418 | [windows_stack.json](../../results/bonus/driver_setup/windows_stack.json), [collector](collect_stack.ps1) |
| Driver kernel/UMD | Chữ ký Windows hợp lệ của nvlddmkm.sys/nvcuda.dll, cùng32.0.15.7270 | windows_stack.json; không thu device-instance hoặc tên tài khoản |
| INF | oem24.inf, nvaci.inf và cachedINF cùng SHA256882faf6c… | windows_stack.json và trích đoạn cài đặt |
| Cài CUDA/PyTorch | pip cài lại wheel2.14.1+cu126, giữ dependency, SHA25697e3bc87… | [Log cài](../../results/bonus/install_pytorch_cuda.log), [receipt](../../results/bonus/local_install_receipt.json) |
| Nguồn DLL đã cài | cudart, cuDNN, cuBLAS, torch_cuda: hash thực khớp RECORD trong wheel tải về | [stack_audit.json](../../results/bonus/driver_setup/stack_audit.json), [code](audit_install_stack.py) |
| CUDA trực tiếp | cudaRuntimeGetVersion=12060; cudaMalloc→cudaMemset→sync→cudaMemcpy→cudaFree, kiểm đủ4.096byte | stack_audit.json; gọi cudart bằng ctypes, không thay bằng torch.cuda.is_available |
| PyTorch/cuDNN | ConvCPU↔GPU đúng tolerance, backward hữu hạn, SGD đổi weights/loss giảm, pip check đạt | stack_audit.json; [ladder trước đó](../../results/bonus/verification_ladder_after_install.json) |

DriverAPI tối đa12.8 khác runtime12.6 đi cùng wheel. Bộ runtime/cuDNN được cài
trong.venv, không đồng nghĩa cài toolkit/nvcc vào Windows. Không có yêu cầu build
CUDA C++ trong mục bonus này; thư viện runtime được kiểm bằng cả API trực tiếp
và phép tính PyTorch. [Tài liệu ORT](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html#compatibility-with-pytorch)
mô tả cách dùng CUDA/cuDNN DLL từ wheel PyTorch.

## Lượt cài driver mới có transcript

Trạng thái máy đọc được: [closure.json](../../results/bonus/driver_setup/closure.json).
Chỉ khi có receipt cài bằng Administrator, exit0, không chờ reboot và audit GPU
sau cài đạt, `installation_evidence_complete` mới chuyển thành true. Tải bộ cài
hoặc kiểm driver hiện có không được tính thành một lần cài mới.

Bộ cài cùng phiên bản572.70 từ [CDN NVIDIA chính thức](https://us.download.nvidia.com/Windows/572.70/572.70-notebook-win10-win11-64bit-international-dch-whql.exe),
845.036.880byte. [prepare_driver.py](prepare_driver.py) kiểm chữ ký Authenticode
NVIDIA và hash trước khi dùng. [extract_driver.py](extract_driver.py) giải nén
trong data/ bằng [7zr chính thức](https://www.7-zip.org/download.html), không cài7-Zip
hoặc sửa PATH. Manifest giải nén ghi hash mọi file payload.

[install_driver_admin.ps1](install_driver_admin.ps1) kiểm lại chữ ký setup và
mọi hash payload trước khi chạy. Lệnh NVIDIA chuẩn là:

```text
setup.exe -s -n Display.Driver -log:<thu-muc-log-local> -loglevel:6
```

Chỉ chọn Display.Driver; không dùng clean/uninstall, không tự reboot. Theo
[NVIDIA Windows installation](https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/latest/windows.html),
exit0 thành công; exit1 cần reboot; mã khác là lỗi. Log đầy đủ ở data/ giữ riêng,
receipt công khai chỉ chứa thời gian, lệnh, exit code, hash và phiên bản trước/sau.

Kiểm preflight không thay hệ thống:

```powershell
.\submission\bonus\install_driver_admin.ps1 -CheckOnly
```

Lượt thực thi yêu cầu PowerShell có quyền **Administrator**, được Windows UAC
cho phép. Phiên công cụ ban đầu không có token này. Không có cơ chế bỏ qua UAC.
Khi mở PowerShell Administrator, chạy tại root:

```powershell
Set-Location E:\Lab_VinUni\Track2_Day17
.\submission\bonus\install_driver_admin.ps1
```

Sau khi receipt báo exit0 và không cần reboot:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m submission.bonus.audit_install_stack --after-driver
.\.venv\Scripts\python.exe -X utf8 -m submission.bonus.verify_install_closure
.\.venv\Scripts\python.exe -X utf8 -m submission.bonus.verify_bonus
.\.venv\Scripts\python.exe -X utf8 -m submission.s3.verify_design
```

Giữ các raw cũ và commit ef08b04 làm mốc; hồ sơ bổ sung ghi thời gian thực tế.
Chưa ghi điểm +10 khi closure còn chờ UAC, reboot hoặc kiểm GPU sau cài.

## Kiểm chuẩn bị đã chạy

Preflight đạt: setup có chữ ký NVIDIA hợp lệ và toàn bộ1.031hash payload khớp;
token Administrator=false, hệ thống chưa thay đổi. [Kết quả](../../results/bonus/driver_setup/preflight.json).
Windows PowerShell5.1 gặp lỗi autoload Security; chuyển sang PowerShell7 để
kiểm chữ ký, giữ [log lỗi](../../results/bonus/driver_setup/prepare_attempt1.log).
7zr báo phần dữ liệu cuối archive của gói SFX, trả exit0; chữ ký toàn bộ EXE
vẫn hợp lệ. [Log giải nén](../../results/bonus/driver_setup/extraction.log) được giữ nguyên.
