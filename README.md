# GPU Platform · CP1–CP5 và bonus local

**LeGiaHung · MSSV 2A202603713 · L3A · Day17 ngày 01/12/2026.**

Pipeline GPU, thực nghiệm song song trên CPU và thiết kế scale dịch vụ phân loại
ảnh VisionLab 100. Toàn bộ phép đo trong bài dùng máy local RTX 3050 Ti.

## Hồ sơ bài nộp

- [Trang tổng hợp CP1–CP5](submission/README.md)
- [Báo cáo cá nhân](report/individual/2A202603713_LeGiaHung.md)
- [Đối chiếu rubric đầy đủ](submission/s3/RUBRIC_REVIEW.md)
- [Checklist và link LMS](submission/SUBMISSION_CHECKLIST.md)
- [Bonus local: YOLOX, ONNX CUDA, Gloo, Python3.14t và ladder](submission/bonus/README.md)
- [Nội dung chuẩn bị vấn đáp](submission/VIVA_GUIDE.md)
- [Nguồn số liệu và công cụ sử dụng](submission/SOURCE_AND_TOOL_STATEMENT.md)

## Kết quả tự kiểm

| Phần | Kết quả |
|---|---:|
| S1 · Một GPU | 25/25 điểm script |
| S2 · Một cụm | 30/30 điểm script |
| S3 · Thiết kế scale | 12/12 điểm script |
| Tổng D | **67/67 ước tính** |
| Kiểm tra S3 | **19/19** |
| Status | **14/14** |

Nguồn: [score_public.json](results/score_public.json), [log grade](results/s3/run_grade.log)
và [kiểm tra bổ sung](results/verification_cp5.json). Điểm J/seed ẩn chưa có kết quả;
ngưỡng GPU của đề chưa hiệu chuẩn. Bonus đã có hồ sơ kỹ thuật đề nghị xét+10, gồm Windows device-install và ladder
sau cài; lỗi hậu kỳ NVIDIA được nêu trong trang bonus. Chưa có điểm chính thức.

## Các checkpoint

| CP | Sản phẩm |
|---|---|
| CP1 | [env](results/env.json), [local](results/local.json), [STACK](submission/s1/STACK.md) |
| CP2 | [OPTIMISE](submission/s1/OPTIMISE.md), [S1 export](results/s1.json), baseline/profile và sáu lượt hợp lệ |
| CP3 | [Dự đoán ban đầu](submission/s2/predictions.yaml), [matrix 12/12](results/s2/matrix.json), [scaling](results/s2/scale_w1_processes.json), Amdahl |
| CP4 | [FINDINGS](submission/s2/FINDINGS.md), [shard](results/s2/shard.json), hai policy và [S2 export](results/s2.json) |
| CP5 | [DESIGN](submission/s3/DESIGN.md), [design.yaml](submission/s3/design.yaml), [bốn manifest](submission/s3/manifests/), [ứng dụng HTTP/CUDA](submission/s3/app/README.md) |

## Tái kiểm tra

Chạy tại root với môi trường đã cài:

```text
python run.py s3 check
python run.py status
python run.py grade
python -m submission.s3.verify_design
```

Dữ liệu, checkpoint và trace lớn không nằm trong Git theo quy định nộp bài.
Hướng dẫn chạy lại: [setup](docs/setup.md), [app README](submission/s3/app/README.md).
Giữ bằng chứng cũ trước khi chạy benchmark lại bằng tag mới.

## Nguồn và mốc công bố

- Repo đề bài: [VinUni-AI20k/K5-L3L4-Track2-Day17-GPU-Platform](https://github.com/VinUni-AI20k/K5-L3L4-Track2-Day17-GPU-Platform).
- [Mốc CP1–CP5 b68b263](https://github.com/LeGiaHung29805/K5-L3L4-Track2-DAY17-LeGiaHung-2A202603713-GPU-Platform/commit/b68b263ec3c9db2dd0a5352516c0f0794584ee0a) được giữ nguyên trong lịch sử.
- [Biên nhận công bố](results/publication.json); các cập nhật sau hoàn thiện hồ sơ, không đổi raw hoặc dự đoán ban đầu.
- Điều kiện nộp: [RULES](RULES.md), [RUBRIC](RUBRIC.md), [SUBMISSION](SUBMISSION.md).

Hạn lab sáng theo đề: **23:59 GMT+7 ngày 01/12/2026**, trừ thông báo khác của coach.
Việc nộp LMS và kết quả vấn đáp cần biên nhận/kết quả riêng.
