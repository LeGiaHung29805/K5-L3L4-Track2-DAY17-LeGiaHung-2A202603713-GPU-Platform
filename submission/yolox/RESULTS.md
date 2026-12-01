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
| baseline | 1 | 10.054 | 14.736 | 67.86 | 1.000× | 20.243 |
| batch4 | 4 | 12.092 | 27.685 | 144.48 | 2.129× | 35.151 |
| batch8 | 8 | 23.005 | 54.267 | 147.42 | 2.172× | 58.604 |
| fp16 | 1 | 13.661 | 18.140 | 55.13 | 0.812× | 22.666 |
| channels_last | 1 | 10.128 | 14.708 | 67.99 | 1.002× | 18.385 |
| fp16_channels_last_batch4 | 4 | 12.492 | 38.475 | 103.96 | 1.532× | 43.197 |

Batch4 FP32 tăng throughput≈2.13×;
batch8 tăng≈2.17× nhưng latency/batch tăng.
FP16 riêng giảm throughput còn≈0.81×;
channels_last riêng gần như không thay đổi. Tổ hợp FP16/NHWC/batch4 không thắng
batch4FP32. Không chọn cấu hình chỉ vì precision thấp hơn.

## Nút thắt và thay đổi không giúp ích

Giả thuyết trước đo là forward GPU và overhead theo batch; sau đo, forward
baseline chiếm phần lớn thời gian. Khi batch tăng, chi phí CPU theo số ảnh trở
thành đáng kể. Các số dưới là median từng stage độc lập, nên tổng các median
không nhất thiết bằng median tổng.

| Cấu hình | Preprocess CPU ms | H2D ms | Forward GPU ms | D2H ms | NMS CPU ms |
|---|---:|---:|---:|---:|---:|
| baseline | 1.670 | 0.622 | 10.054 | 0.418 | 1.519 |
| batch4 | 6.897 | 1.992 | 12.092 | 1.079 | 5.431 |
| batch8 | 13.777 | 3.712 | 23.005 | 2.204 | 11.341 |
| fp16 | 1.764 | 0.656 | 13.661 | 0.427 | 1.558 |
| channels_last | 1.782 | 0.719 | 10.128 | 0.399 | 1.524 |
| fp16_channels_last_batch4 | 13.998 | 2.120 | 12.492 | 1.219 | 8.187 |

Ở batch8, preprocess+NMS có median riêng cộng≈
25.12ms/batch,
cùng bậc với forward 23.00ms. Trong lượt tổ hợp,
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

ONNX Runtime1.22.0 CUDAExecutionProvider có **213 sự kiện node CUDA**
trong profiler; không có sự kiện compute của CPUExecutionProvider ở lần kiểm.
CPU provider có đăng ký để hỗ trợ runtime; không suy ra chạy GPU chỉ từ tên provider.
Profiler kết thúc trước warmup/timing. Các node và file profile đầy đủ nằm trong JSON.

- Raw allclose rtol/atol1e-3 đạt; box abs max0.002937px,
  score abs max0.00000566; mean abs0.000002090.
- Cùng5detection; min matched IoU0.999999285,
  max score abs0.00000221.
- Median session.run H2D+graph+D2H **6.575ms**;
  tổng **10.807ms**, **92.53ảnh/s**,
  p95 tổng12.108ms.
- So cùng batch1, throughput tổng≈1.364× baseline PyTorch.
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
