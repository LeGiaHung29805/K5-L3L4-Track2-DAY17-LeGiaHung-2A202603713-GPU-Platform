# Đối chiếu rubric CP1–CP5

Đối chiếu [RUBRIC](../../RUBRIC.md), [CHECKPOINTS](../../CHECKPOINTS.md) và
[SUBMISSION](../../SUBMISSION.md). Số thực nghiệm có nguồn raw; tải, SLO,
capacity dự phòng và chi phí là giả định thiết kế đã đánh dấu.
[Nguồn và công cụ](../SOURCE_AND_TOOL_STATEMENT.md) được khai riêng.

## 1. Kết quả tổng thể

| Phần | D tối đa | D tự kiểm | J tối đa | Nội dung J trong hồ sơ |
|---|---:|---:|---:|---|
| S1 / CP1–CP2 | 25 | 25 | 10 | Stack đúng tầng, profile trước sửa, từng phép thử và thay đổi không giúp ích |
| S2 / CP3–CP4 | 30 | 30 | 10 | Dự đoán so với đo, giải thích chênh lệch, Amdahl và so sánh policy |
| S3 / CP5 | 12 | 12 | 13 | Đủ tám câu hỏi, giả định, nút thắt, đánh đổi, failure modes và chi phí |
| Tổng chính | **67** | **67** | **33** | J và vấn đáp chưa có kết quả |

**Kết luận:** không thiếu sản phẩm kỹ thuật bắt buộc của CP1–CP5; đạt trần script
công khai trong điều kiện hiện tại. Chưa có cơ sở kết luận 100/100 chính thức.
Điều kiện tác giả, khả năng giải thích trong vấn đáp, seed ẩn và ngưỡng GPU chính
thức vẫn cần kết quả đánh giá tương ứng.

## 2. S1 — 25 D + 10 J

| Tiêu chí D | Điểm | Bằng chứng |
|---|---:|---|
| Baseline hợp lệ trên GPU | 3/3 | [bench_baseline.json](../../results/s1/bench_baseline.json), [env](../../results/env.json) |
| Ít nhất ba lượt tối ưu giữ dự đoán | 6/6 | Sáu lượt hữu hạn, agreement ≥98%; [bảng tag](../s1/OPTIMISE.md) |
| Speed-up inference | 8/8 | Tốt nhất 3,42×; [gpu_normalize](../../results/s1/bench_gpu_normalize.json). Tag export đạt 3,25× |
| Speed-up train và loss guard | 4/4 | 1,23×; loss 1,6973 ≤2,1133; [tag chọn](../../results/s1/bench_train_batch32.json) |
| Timing nhất quán | 2/2 | Raw per-batch và [kiểm tra](../../results/s1/verification_local.json) |
| Export từ lượt đo thật | 2/2 | [s1.json](../../results/s1.json) |

Phần J có đủ tài liệu: [STACK](../s1/STACK.md) trình bày hardware/driver/runtime/framework
và hai tình huống tương thích; [OPTIMISE](../s1/OPTIMISE.md) dùng profile trước sửa,
[RUN_LOG](../s1/RUN_LOG.jsonl) lưu mục tiêu thử trước từng lượt. AMP riêng và deferred
loss là các thay đổi không có lợi được giữ lại. Lượt fused SGD có NaN được lưu nguyên,
không dùng làm ứng viên. Chưa chấm 10 J hoặc xác nhận phần tác giả/vấn đáp.

## 3. S2 — 30 D + 10 J

| Tiêu chí D | Điểm | Bằng chứng |
|---|---:|---|
| Dự đoán lưu trước phép đo | 3/3 | [predictions.yaml](../s2/predictions.yaml), commit ef7f6d2 trước matrix; nội dung giữ nguyên |
| Matrix đủ 12 ô | 6/6 | [matrix.json](../../results/s2/matrix.json) |
| Demo chạy với spawn | 3/3 | [log spawn](../../results/s2/run_spawn.log) |
| Shard đúng một lần | 4/4 | [shard.json](../../results/s2/shard.json): 6.000/6.000, mất0/trùng0 |
| Shard cân bằng | 3/3 | Imbalance 1,02533× ≤1,25× |
| Queue cost so reference public | 8/8 | Sáu tỉ số 1,24/0,90/1,05/0,94/1,07/0,87; [log](../../results/s2/run_s2_public_check.log) |
| Đường scaling W1 | 3/3 | [n=1/2/4/8](../../results/s2/scale_w1_processes.json), [fit Amdahl](../../results/s2/amdahl_fit.json) |

[FINDINGS](../s2/FINDINGS.md) có đối chiếu cả chín dự đoán, lý do chênh lệch,
fit s≈0,194911 và A/B cùng seed/cold. Queue giảm p95 wait142→2s và cost24.700,6→395,4
trong mô phỏng. [S2 export](../../results/s2.json) đủ năm phần. Dự đoán ban đầu có
nguồn công cụ đã khai; không sửa sau khi xem kết quả. Chưa chấm 10 J hoặc seed ẩn.

## 4. S3 — 12 D + 13 J

Checker đạt **19/19**, tương ứng **12/12 D**. Đối chiếu phần nội dung:

| Câu hỏi / tiêu chí | Bằng chứng | Trạng thái và giới hạn |
|---|---|---|
| 1. Ứng dụng và tải 100× | [DESIGN §1](DESIGN.md), [design.yaml](design.yaml) | Một camera5FPS→100 camera, peak500RPS, peak/avg4, SLO mục tiêu500ms |
| 2. Nút thắt có S1/S2 và app thật | DESIGN §2, [app benchmark](../../results/s3/app_benchmark.json), [stream](../../results/s3/app_stream_benchmark.json) | Có số GPU, concurrency, queue và API CUDA thật; chưa profile riêng thành phần API |
| 3. Sizing, Little, cold headroom | DESIGN §3, [calculations](../../results/s3/planning_calculations.json) | Hai tầng, công thức tái lập; tách mean/p95 và cold harness/process/Pod budget |
| 4. Kiến trúc và tín hiệu | DESIGN §4, Mermaid, HPA, CronJob | RPS/concurrency/queue và prewarm; adapter/cluster cần kiểm thực tế |
| 5. GPU, chia sẻ, quota | DESIGN §5, [platform](manifests/00-platform.yaml) | GPU nguyên/pod,3peak+1spare; Kueue batch pool riêng ở mức đề xuất |
| 6. Manifest | [Bốn file](manifests/) | Probe, selector, Service, HPA, quota, RBAC kiểm tĩnh; chưa build/deploy |
| 7. Hỏng hóc riêng | DESIGN §7, sáu failure_modes | Có phát hiện và phản ứng; chưa fault-inject cluster |
| 8. Chi phí và phương án rẻ hơn | DESIGN §8, calculations | Tính reservation idle/spare; giá giả định; đổi FPS/HA và điểm hòa vốn |
| Sáng tạo có lý do | DESIGN §3–7 | Latest-frame/TTL, quality gate và prewarm khi cold dài hơn SLO |
| Kịch bản giả định sai | DESIGN §7 | Tải3× cần9API/7GPU vượt quota; có admission/degrade/cảnh báo |

Chưa chấm 13 J. Accuracy 37,55% chỉ hỗ trợ demo học tập có kiểm duyệt, không nhận
đã đạt gate90% hoặc đã nghiệm thu SLO cho100camera. Đo app thật đáp ứng một phần
bằng chứng thiết kế; không thay kết quả triển khai Linux/cluster/WAN.

## 5. Bonus tối đa +10 — bằng chứng local

| Mục | Tối đa | Trạng thái |
|---|---:|---|
| YOLOX setup | 2 | [SETUP-yolox](../yolox/SETUP-yolox.md), tag/source/assets hash, forward CUDA thật |
| YOLOX tối ưu | 2 | [RESULTS](../yolox/RESULTS.md), batch1/4/8, FP16/NHWC,31 mẫu sync, CPU preprocessing/NMS; tốt nhất2,172× |
| ONNX GPU | 2 | [Raw](../../results/yolox/benchmark_onnx.json),213node CUDA, allclose1e-3,5detection,92,53ảnh/s |
| Gloo/ring | 2 | [Phân tích](../bonus/RESULTS.md),2process,4payload, ping-pongB độc lập, kiểm tổng mọi phần tử |
| Python3.14t | 1 | Cùng executable/W1, GIL1/0,3lượt,4threads nhanh3,260× giữa hai mode |
| Driver/CUDA/PyTorch local | 1 đề nghị xét | Bộ cài ký số, Windows device-install SUCCESS lượt mới, DLL khớp wheel và audit GPU sau cài đạt; lỗi hậu kỳ NVIDIA/PnPUtil259 được giữ |

[Hồ sơ cài đặt chi tiết](../bonus/INSTALLATION.md) có kiểm ký số/CIM/registry,
đối chiếu DLL với wheel và CUDA API trực tiếp; trạng thái lượt cài mới ở
[closure](../../results/bonus/driver_setup/closure.json).

[Audit bonus](../../results/bonus/verification.json) đạt; [mục lục/lệnh chạy lại](../bonus/README.md).
Bằng chứng kỹ thuật bao phủ **hồ sơ đề nghị xét+10**. Closure cài đặt COMPLETE dựa
vào Windows device-install và GPU sau cài, không dựa vào suy đoán từ log2025.
Lỗi registry/CPL hậu kỳ NVIDIA được giữ; PnPUtil259 không được đổi thành0. Điểm
bonus chính thức chưa có kết quả chấm. Raw core, dự đoán
S2 và các file FROZEN giữ nguyên. Bonus tách khỏi67/67 D và33điểm J.

## 6. Kiểm tra và phần còn lại

- [Grade](../../results/score_public.json), [log](../../results/s3/run_grade.log): **67/67 D ước tính**.
- [S3](../../results/s3/run_s3_check.log): **19/19**; [status](../../results/s3/run_status.log): **14/14**.
- [Audit](../../results/verification_cp5.json): 15 FROZEN nguyên vẹn, raw CP1–CP4 và dự đoán không đổi, nguồn app/cost/manifest khớp.
- [Nguồn và công cụ](../SOURCE_AND_TOOL_STATEMENT.md): phạm vi hỗ trợ và điều kiện tác giả được khai rõ.
- [Checklist](../SUBMISSION_CHECKLIST.md): công bố repo đã thực hiện; chưa có biên nhận LMS hoặc kết quả vấn đáp trong hồ sơ.

```text
python run.py s3 check
python run.py status
python run.py grade
python -m submission.s3.verify_design
```

Ngưỡng GPU chưa hiệu chuẩn, seed ẩn và điểm J chưa có kết quả. Các điểm này không
thể chuyển thành trạng thái đạt chỉ bằng chỉnh câu chữ hoặc đánh dấu checklist.
