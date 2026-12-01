# Bonus: kế hoạch trước khi đo

Nguồn công cụ: [SOURCE_AND_TOOL_STATEMENT](../SOURCE_AND_TOOL_STATEMENT.md).

- YOLOX-tiny upstream tag `0.3.0`, weights release `0.1.1rc0`, ảnh `dog.jpg`.
  Input BGR 416×416, letterbox 114, không đổi confidence .25 / NMS .45.
  Đo batch 1/4/8, FP16 và channels_last riêng, rồi tổ hợp FP16/NHWC/batch4.
  Giả thuyết: batch và FP16 có thể giảm chi phí GPU trên mỗi ảnh; preprocessing,
  D2H và NMS CPU vẫn giới hạn throughput tổng. Không suy ra lợi ích trước khi đo.
  Mỗi cấu hình warmup10,31 mẫu, sync CUDA trước clock; median và p95.
  Guard ảnh demo: số lượng/lớp detection giữ nguyên, ghép cùng lớp IoU≥.95,
  sai lệch score≤.02 và output hữu hạn. Đây không phải kiểm định COCO mAP.
- Export ONNX opset17, shape cố định batch1, chạy CUDAExecutionProvider thật;
  kiểm placement từ profiler, kết thúc profile trước timing. Kiểm raw allclose
  rtol/atol1e-3 và cùng guard detection; session.run gồm H2D/forward/D2H.
- Gloo CPU với2 process độc lập dùng spawn; payload64KiB/1MiB/4MiB/16MiB.
  Đo ping-pong riêng để ước lượng B, rồi đối chiếu
  `T_ring = 2(N−1)/N × S/B`; đo sum đúng trên mọi phần tử, không chỉ mẫu đầu.
  Loopback chung RAM/CPU không tương đương cụm nhiều máy và backend Gloo không
  được ép dùng ring. Startup và barrier nằm ngoài thời gian collective.
- Python3.14t: cùng executable, cùng W1 frozen, cùng số task, bật/tắt GIL bằng
  `-X gil=1/0`; kiểm `sys._is_gil_enabled` sau import. So tuần tự và threads1/2/4,
  ba lượt, đổi thứ tự các mode để giảm lệch nhiệt/tải; kiểm kết quả giống nhau.
- Driver572.70 đã tồn tại trước khi thiết lập lab. Có thể kiểm ladder driver →
  CUDA runtime → tensor/conv/backward → YOLOX/ONNX. Không gọi việc kiểm tra này
  là bằng chứng tự cài driver. Không tự nhận +1 khi chưa đủ hồ sơ cài cả ba tầng.

Raw CP1–CP5, dự đoán S2, FROZEN và hạ tầng chấm giữ nguyên. Kết quả bonus riêng
trong results/bonus và results/yolox; không commit weights, source tải về, ONNX
hoặc bản Python vào Git.
