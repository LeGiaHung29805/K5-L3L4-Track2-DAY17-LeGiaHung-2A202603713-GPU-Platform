# Hồ sơ nộp CP1–CP5

**LeGiaHung · MSSV 2A202603713 · lớp L3A · Day17: 01/12/2026.**

[Báo cáo cá nhân](../report/individual/2A202603713_LeGiaHung.md) là điểm bắt đầu đọc bài.
Repo cá nhân độc lập, không phải fork. Mốc CP1–CP5 đã công bố
tại [b68b263](https://github.com/LeGiaHung29805/K5-L3L4-Track2-DAY17-LeGiaHung-2A202603713-GPU-Platform/commit/b68b263ec3c9db2dd0a5352516c0f0794584ee0a).
Các commit sau mốc đó bổ sung hồ sơ và bonus local; giữ nguyên số đo core và dự đoán ban đầu.

| Checkpoint | Bằng chứng chính | Kết quả kỹ thuật |
|---|---|---|
| CP1 | [env](../results/env.json), [local](../results/local.json), [STACK](s1/STACK.md) | CUDA, Python, spawn, IO và dữ liệu đạt |
| CP2 | [OPTIMISE](s1/OPTIMISE.md), [S1 export](../results/s1.json), [raw](../results/s1/) | Sáu lượt hợp lệ; tag chọn train 1,23× / infer 3,25×; agreement 99,95% |
| CP3 | [Dự đoán](s2/predictions.yaml), [matrix](../results/s2/matrix.json), [scaling](../results/s2/scale_w1_processes.json), [fit](../results/s2/amdahl_fit.json) | Matrix 12/12; spawn đạt; Amdahl s≈19,49% |
| CP4 | [FINDINGS](s2/FINDINGS.md), [shard](../results/s2/shard.json), [S2 export](../results/s2.json) | 6.000 kiện không mất/trùng; imbalance 1,025×; queue giảm cost mô phỏng |
| CP5 | [DESIGN](s3/DESIGN.md), [design YAML](s3/design.yaml), [bốn manifest](s3/manifests/), [app](s3/app/README.md) | Đủ tám câu hỏi; có đo ứng dụng HTTP/CUDA thực và phân biệt giả định |

## Bonus local

[Hồ sơ bonus](bonus/README.md): YOLOX setup/tối ưu/ONNX CUDA, Gloo all-reduce
và Python3.14t có số đo và hồ sơ cài đặt mới, đề nghị xét tối đa+10. Windows device-install
đạt SUCCESS, CUDA/PyTorch sau cài đạt; lỗi hậu kỳ NVIDIA được ghi đầy đủ.

## Tự kiểm và rubric

- [Grade](../results/score_public.json): **67/67 điểm script ước tính** = S1 25 + S2 30 + S3 12.
- [S3 checker](../results/s3/run_s3_check.log): **19/19**; [status](../results/s3/run_status.log): **14/14**.
- [Kiểm tra CP5](../results/verification_cp5.json): FROZEN nguyên vẹn, raw CP1–CP4 không đổi, manifest/cost/nguồn app khớp.
- [Rubric review](s3/RUBRIC_REVIEW.md), [checklist nộp bài](SUBMISSION_CHECKLIST.md), [chuẩn bị vấn đáp](VIVA_GUIDE.md).
- [Khai báo nguồn và công cụ](SOURCE_AND_TOOL_STATEMENT.md) đã viết đầy đủ phạm vi hỗ trợ, nguồn số đo và trạng thái hồ sơ.
- [Biên nhận công bố](../results/publication.json) xác nhận toàn bộ file của mốc đã duyệt khớp GitHub.

Các lệnh tại root với môi trường đã cài:

```text
python run.py s3 check
python run.py status
python run.py grade
python -m submission.s3.verify_design
```

Không cần dữ liệu, model checkpoint hoặc trace lớn trong Git để đọc/chấm bằng chứng.
Muốn chạy lại train/API cần chuẩn bị chúng theo [setup](../docs/setup.md) và [app README](s3/app/README.md).
Không chạy lại benchmark bằng tag cũ khi chưa giữ bản đo trước đó.

## Kết luận và trạng thái hồ sơ

[Nguồn và công cụ sử dụng](SOURCE_AND_TOOL_STATEMENT.md) được khai đầy đủ.
Yêu cầu tác giả và vấn đáp áp dụng theo [RULES](../RULES.md). 33 điểm TA, seed ẩn và ngưỡng GPU chính thức chưa được xác nhận.
Model 37,55% accuracy chỉ là demo học tập, không dùng tự động chấm điểm. Chưa deploy
cluster hoặc xác nhận SLO trên WAN; các giới hạn đều được nêu trong DESIGN.

**Bước cuối:** nộp link repo trên LMS trước 23:59 GMT+7 ngày 01/12/2026
(theo ngày học đã xác nhận và quy định lab sáng, trừ thông báo khác của coach).
