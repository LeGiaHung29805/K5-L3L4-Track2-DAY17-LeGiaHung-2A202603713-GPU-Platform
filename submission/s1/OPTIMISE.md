# CP2 · Tối ưu pipeline một GPU

**Nguồn tác giả:** Codex soạn phân tích này theo yêu cầu trực tiếp của LeGiaHung, dựa trên các lệnh và số đo chạy trên GPU local của học viên. Đây là nội dung có AI hỗ trợ, cần học viên kiểm chứng và giải thích; không phải bằng chứng học viên tự viết phân tích. `RULES.md` yêu cầu phần phân tích do học viên tự viết; việc có tài liệu này không tự bảo đảm điểm TA hoặc điều kiện tác giả khi nộp.

## 1. Phạm vi và phép đo

Máy: NVIDIA GeForce RTX 3050 Ti Laptop GPU 4 GiB, driver 572.70, PyTorch 2.14.1+cu126, CUDA runtime 12.6, Python 3.12.10 trên Windows. Xem [STACK.md](STACK.md), [env.json](../../results/env.json) và [local.json](../../results/local.json).

Dữ liệu: CIFAR-10 gồm 10.000 ảnh train và 2.000 ảnh test, cân bằng 10 lớp. Giữ resize PIL bilinear 32×32 → 64×64, mean/std của đề và mô hình ResNet-18. Mỗi lượt train đủ một epoch; không sửa benchmark hoặc seed.

Baseline và profile được chạy trước khi thay pipeline. Bản phân tích này được viết sau các lượt đo. Các giả thuyết/thành phần cần thử đã được lưu trước từng lượt trong [RUN_LOG.jsonl](RUN_LOG.jsonl); code theo từng tag nằm ở [pipeline_snapshots/](pipeline_snapshots/). Commit Git giữ cả code và kết quả ở từng mốc; không viết lại thời điểm dự đoán.

## 2. Nút thắt trước khi tối ưu

[Profile baseline](../../results/s1/profile_baseline_summary.json) cho median **4,82 ms chờ dữ liệu** và **19,10 ms move+compute** mỗi bước. Trong tổng hai thành phần này, move+compute chiếm khoảng 80%. Đây là phép đo của vòng profile FP32, có overhead profiler, nên không nhân trực tiếp median đó với số bước để suy ra epoch benchmark.

Chẩn đoán ban đầu: ưu tiên phần truyền dữ liệu/tính toán. Không coi 19,10 ms là toàn bộ thời gian kernel GPU: nó còn gồm chuyển tensor, công việc phía host và đồng bộ. [Log profile](../../results/s1/run_profile_baseline.log) cũng cho thấy convolution backward và SGD update đáng kể; vì vậy thử AMP/layout và sau đó optimizer có cơ sở từ profile.

## 3. Kết quả gốc

Speed-up = throughput của tag / throughput baseline. Loss là trung bình 20% bước cuối do harness ghi, không phải test accuracy. Agreement so với mô hình tham chiếu FP32 trên **cùng weights của từng tag**, không phải tỷ lệ phân loại đúng nhãn.

| Tag | Train ảnh/s | Train/base | Infer ảnh/s | Infer/base | Loss cuối | Agreement | p95 batch ms | Cold s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [baseline](../../results/s1/bench_baseline.json) | 890.4 | 1.00× | 2238.9 | 1.00× | 1.8376 | 100.00% | 4.38 | 0.167 |
| [amp](../../results/s1/bench_amp.json) | 724.6 | 0.81× | 1668.6 | 0.75× | 1.8477 | 99.95% | 7.95 | 0.181 |
| [amp_channels_last](../../results/s1/bench_amp_channels_last.json) | 770.6 | 0.87× | 1673.7 | 0.75× | 1.8630 | 100.00% | 7.82 | 0.145 |
| [amp_cl_batch128](../../results/s1/bench_amp_cl_batch128.json) | 769.4 | 0.86× | 3780.0 | 1.69× | 1.8630 | 100.00% | 5.67 | 0.187 |
| [gpu_normalize](../../results/s1/bench_gpu_normalize.json) | 796.3 | 0.89× | 7659.8 | 3.42× | 1.8507 | 99.80% | 8.48 | 0.187 |
| [deferred_loss](../../results/s1/bench_deferred_loss.json) | 789.0 | 0.89× | 7417.2 | 3.31× | 1.8507 | 99.80% | 9.77 | 0.213 |
| [train_batch32](../../results/s1/bench_train_batch32.json) | 1096.7 | 1.23× | 7287.0 | 3.25× | 1.6973 | 99.95% | 6.18 | 0.203 |

Mỗi lượt chỉ đổi một yếu tố so với `parent_tag` trong execution log, không phải luôn so với baseline. Các tỉ lệ trong bảng dùng baseline để tiện đối chiếu chung.

## 4. Từng phép thử: mục tiêu → thay đổi → kết quả → diễn giải

### `amp` ← `baseline`

- Mục tiêu trước sửa: giảm chi phí tính khi move+compute chiếm phần lớn profile.
- Thay đổi: autocast FP16 ở train/inference, dùng GradScaler ở train; giữ batch 16, loader và kiến trúc.
- Đo: train 890,4 → 724,6 ảnh/s; infer 2.238,9 → 1.668,6 ảnh/s; agreement 99,95%, loss vẫn đạt guard.
- Diễn giải: AMP đơn lẻ **không giúp trong phép đo này**. Với ảnh nhỏ và batch nhỏ, chi phí host, chuyển kiểu, autocast và scaler có thể lớn hơn phần compute tiết kiệm. Đây là giả thuyết từ kết quả, chưa phải bằng chứng đã cô lập từng chi phí bằng profiler AMP. Không kết luận AMP luôn chậm trên GPU này.

### `amp_channels_last` ← `amp`

- Mục tiêu: thử layout ảnh/model thuận lợi hơn cho convolution khi đã dùng FP16.
- Thay đổi: model và input dùng `channels_last`; không đổi batch hoặc optimizer.
- Đo: train 724,6 → 770,6 ảnh/s; infer 1.668,6 → 1.673,7 ảnh/s. Vẫn chậm hơn baseline; agreement 100%.
- Diễn giải: có cải thiện train trong lần đo, còn chênh lệch inference khoảng 0,3% quá nhỏ để nhận là một lợi ích chắc chắn. Chưa có phép đo lặp để tách nhiễu xung nhịp/tải máy. Layout không giải quyết hết overhead của batch nhỏ.

### `amp_cl_batch128` ← `amp_channels_last`

- Mục tiêu: giảm số lần gọi inference, truyền tensor và đồng bộ cho cùng 2.000 ảnh.
- Thay đổi: chỉ tăng batch inference 16 → 128; batch train vẫn 16.
- Đo: infer 1.673,7 → 3.780,0 ảnh/s; p95 batch 7,82 → 5,67 ms trong hai lượt; train gần như giữ nguyên, agreement 100%.
- Diễn giải: xử lý nhiều ảnh mỗi lần gọi làm giảm overhead trên mỗi ảnh và tăng mức sử dụng GPU. Tổng số batch giảm 125 → 16, batch cuối có 80 ảnh. Không suy ra tăng batch luôn giảm p95: đây là các lần đo riêng và p95 được tính trên số batch khác nhau.

### `gpu_normalize` ← `amp_cl_batch128`

- Mục tiêu: giảm chuyển tensor/chuẩn hóa từng ảnh trên CPU khi compute inference đã được gom batch.
- Thay đổi: giữ nguyên resize PIL; Dataset trả ảnh uint8, chuyển ảnh sang device rồi đổi float, chia 255 và normalize theo batch. Payload pixel uint8 bằng một phần tư float32 cùng shape. Mean/std không đổi.
- Đo: infer 3.780,0 → 7.659,8 ảnh/s; train 769,4 → 796,3 ảnh/s; agreement 99,80%.
- Diễn giải: loại nhiều lời gọi chuyển đổi/chuẩn hóa CPU cho từng ảnh, thay bằng phép tensor theo batch. Giảm payload có thể góp phần; phép thử này đổi cả vị trí chuẩn hóa và biểu diễn dữ liệu của cùng một bước tiền xử lý, chưa tách riêng mức đóng góp của từng phần.
- Kiểm chứng bổ sung: 16 ảnh đại diện được so với tiền xử lý FP32 độc lập theo tham chiếu; sai lệch tuyệt đối lớn nhất 4,77×10⁻⁷. Agreement được kiểm trên toàn bộ 2.000 ảnh test bởi harness.

### `fused_sgd` ← `gpu_normalize` — bị loại vì không hữu hạn

- Mục tiêu: giảm chi phí optimizer update thấy trong profile baseline.
- Thay đổi: thử fused CUDA SGD, giữ learning rate, momentum và weight decay.
- Kết quả: 622/625 loss không hữu hạn; checkpoint có 40 tensor chứa giá trị không hữu hạn. Chưa xác định nguyên nhân gốc bằng một phép thử tối thiểu riêng.
- Vì vậy không dùng throughput của lượt này để chọn phương án. Agreement 100% ở lượt NaN không chứng minh mô hình đúng: các argmax trên đầu ra hỏng vẫn có thể trùng nhau. Cờ `valid` của harness chỉ phản ánh thiết bị GPU, nên cần kiểm finite bổ sung.
- [Raw JSON](../../results/s1/failed/bench_fused_sgd.json) và [log](../../results/s1/failed/run_fused_sgd.log) được giữ nguyên, chuyển vào `failed/` với SHA được ghi trong RUN_LOG; lịch sử Git còn bản tại vị trí ban đầu. Sau đó khôi phục optimizer ổn định, không sửa JSON hoặc grader để hợp thức hóa lượt lỗi.

### `deferred_loss` ← `gpu_normalize`

- Mục tiêu: giảm đồng bộ CPU↔GPU do gọi loss.item ở mỗi bước.
- Thay đổi: giữ scalar loss đã detach trên device, đọc cả lịch sử cuối epoch; log tiến độ mỗi 100 bước vẫn đồng bộ. Không giữ computation graph và không bỏ loss khỏi phép đo.
- Đo: train 796,3 → 789,0 ảnh/s; infer 7.659,8 → 7.417,2 ảnh/s. Loss/weights hữu hạn, agreement 99,80%.
- Diễn giải: **không có cải thiện quan sát được**. Vòng train vẫn có scaler, copy và các điểm đồng bộ khác; giảm một điểm chờ chưa bảo đảm tăng end-to-end throughput. Chênh lệch inference không thể quy cho thay đổi chỉ ở vòng train: code inference không đổi và weights/loss như lượt cha, nên cần tính đến nhiễu đo.

### `train_batch32` ← `deferred_loss`

- Mục tiêu: giảm overhead trên mỗi ảnh khi batch train 16 tạo quá nhiều bước nhỏ.
- Thay đổi: chỉ tăng batch train 16 → 32, giữ learning rate/optimizer và batch inference 128.
- Đo: train 789,0 → 1.096,7 ảnh/s; loss cuối 1,6973; infer 7.287,0 ảnh/s; agreement 99,95%.
- Diễn giải: số bước cho một epoch giảm 625 → 313, nên bớt lần gọi kernel và optimizer cho cùng 10.000 ảnh. Batch cũng đổi động lực học SGD; guard loss đạt không có nghĩa weights hoặc chất lượng mô hình hoàn toàn giống baseline. Đây là cấu hình được chọn vì cùng đạt mục tiêu tốc độ train và inference trong một phiên bản code đã đo.

## 5. Phương án chọn và đánh đổi

`train_batch32`: train batch 32, inference batch 128, AMP, channels_last, ảnh uint8 và chuẩn hóa trên device, NUM_WORKERS=0. Giữ bản code khớp hash benchmark; không sửa thêm sau lượt đo cuối.

- Train nhanh **1,23×** và infer nhanh **3,25×** so baseline.
- Loss cuối 1,6973 ≤ **2,1133**, tức 1,15 × loss baseline 1,8376. Toàn bộ sáu lượt ứng viên còn lại cũng đạt guard và agreement ≥98%.
- p95 batch inference tăng từ 4,38 ms (batch 16) lên 6,18 ms (batch 128), dù throughput tăng. Thời gian chờ gom batch, hàng đợi request và mạng không nằm trong p95 này.
- Cold của lượt chọn là **0,2027 s**. Theo harness, nó gồm tạo/load model, prepare và batch đầu; không gồm toàn bộ khởi động Python, import thư viện hay tạo loader/đọc NPZ. Không lấy trực tiếp con số này làm SLA khởi động một server mới.
- `gpu_normalize` có inference cao nhất 7.659,8 ảnh/s nhưng train chậm hơn baseline; vẫn giữ số đo đó. Không ghép throughput của tag này với cold/batch của tag khác trong export.

## 6. Tái lập và kiểm tra

Dùng `.venv/Scripts/python.exe` của máy này. Các lệnh đã chạy tại root:

```text
python run.py check env
python run.py check local
python run.py s1 data
python run.py s1 bench --tag baseline
python run.py s1 profile --tag baseline
python run.py s1 bench --tag <tag>
python run.py s1 report
python run.py s1 export --tag train_batch32
```

Khi tái lập một tag cũ, khôi phục snapshot code tương ứng và dùng tag mới để tránh ghi đè bằng chứng. Máy laptop có thể thay đổi xung nhịp, nhiệt và tải nền; các lượt trên chưa cung cấp khoảng tin cậy thống kê.

[Kết quả export](../../results/s1.json) dẫn đúng `bench_train_batch32.json`. [Kiểm tra kỹ thuật](../../results/s1/verification_local.json) xác nhận 15 hash FROZEN, snapshot code, finite weights/loss, agreement, timing nhất quán và export khớp raw. Phần script S1 ước tính 25/25; ngưỡng GPU còn chưa hiệu chuẩn và điểm TA/tác giả/vấn đáp chưa được xác nhận.

## Nguồn tham khảo và công cụ

- [PyTorch AMP](https://docs.pytorch.org/docs/2.14/amp.html): autocast, GradScaler.
- [PyTorch tuning guide](https://docs.pytorch.org/tutorials/recipes/recipes/tuning_guide.html): layout, chuẩn bị dữ liệu và đồng bộ.
- [PyTorch SGD](https://docs.pytorch.org/docs/2.14/generated/torch.optim.SGD.html): tham số fused đã thử rồi loại.
- Codex hỗ trợ thiết lập, sửa code, chạy lệnh, kiểm tra và soạn tài liệu này. Số đo được tạo bằng harness gốc trên máy học viên; không dùng fixture và không sửa tay kết quả.
