# CP5 · Đối chiếu rubric

Bản đối chiếu do Codex soạn theo yêu cầu. Số thực nghiệm có nguồn raw; tải, SLO, capacity dự phòng và chi phí là các giả định đã nêu trong DESIGN. Chưa có điểm TA.

| Câu hỏi / tiêu chí | Bằng chứng | Trạng thái và giới hạn |
|---|---|---|
| 1. Ứng dụng và tải 100× | DESIGN §1, design.yaml.load | Một camera 5 FPS → 100 camera, peak 500 RPS, peak/avg 4, SLO mục tiêu 500 ms |
| 2. Nút thắt có số S1/S2 và app thật | DESIGN §2, app benchmark JSON | Có số GPU, concurrency, queue và API CUDA thật; chưa profile riêng thành phần API |
| 3. Sizing, Little, cold headroom | DESIGN §3, planning calculations | Hai tầng; công thức tái lập; tách mean/p95 và cold harness/process/Pod budget |
| 4. Kiến trúc và tín hiệu | DESIGN §4, Mermaid, HPA, CronJob | RPS/concurrency/queue và prewarm; cần cài adapter và kiểm trên cluster |
| 5. GPU, chia sẻ và quota | DESIGN §5, ResourceQuota | Một GPU nguyên/pod, ba peak + một spare; Kueue cho batch pool riêng ở mức đề xuất |
| 6. Manifest | Bốn file manifests/*.yaml | Probe theo contract model-ready; selector, Service, HPA, quota và RBAC được kiểm tĩnh; chưa build/deploy |
| 7. Hỏng hóc riêng | DESIGN §7, sáu failure_modes | Có phát hiện và phản ứng cho dữ liệu sai, model SHA, stale frame, GPU/node, chất lượng, metrics; chưa fault-inject cluster |
| 8. Chi phí và phương án rẻ hơn | DESIGN §8, calculations | Tính cả reservation nhàn rỗi và spare; giá giả định; phương án đổi FPS/HA và điểm hòa vốn |
| Sáng tạo có lý do | DESIGN §3–7 | Latest-frame/TTL thay backlog dài; gate chất lượng; prewarm vì cold dài hơn SLO |
| Giả định sai | DESIGN §7 | Tải 3× cần 9 API/7 GPU, vượt quota; có admission/degrade và cảnh báo |

## Kết quả tự kiểm

- **S3: 19/19 kiểm tra** — [log](../../results/s3/run_s3_check.log).
- **Status: 14/14** — [log](../../results/s3/run_status.log).
- **Grade: 67/67 điểm script ước tính**, gồm S1 25 + S2 30 + S3 12 — [log](../../results/s3/run_grade.log), [score JSON](../../results/score_public.json).
- [Kiểm tra bổ sung](../../results/verification_cp5.json): 15 FROZEN nguyên vẹn, giữ 25 raw JSON CP1–CP4, dự đoán không đổi; kiểm nguồn app, cost và wiring manifest.

```text
python run.py s3 check
python run.py status
python run.py grade
python -m submission.s3.verify_design
```

## Phần cần con người xác nhận

1. **Tác giả và vấn đáp:** RULES yêu cầu học viên tự viết; các bản phân tích, thiết kế và báo cáo hiện có ghi nguồn AI. Chưa được TA chấp thuận và chưa có vấn đáp.
2. **Điểm chính thức:** ngưỡng GPU chưa hiệu chuẩn; seed ẩn và 33 điểm TA chưa chấm. Không suy ra 100/100 từ 67/67 script.
3. **Chất lượng:** model 37,55% accuracy chỉ dùng demo học tập; gate đề xuất 90% chưa đạt.
4. **Triển khai:** chưa build image Linux, deploy cluster, kiểm adapter/WAN hoặc fault injection. Chưa xác nhận SLO cho 100 camera.
5. **Nộp bài:** học viên đã cho phép công bố MSSV/email và mốc CP1–CP5 b68b263 đã được push, [đối chiếu đủ 189 blob](../../results/publication.json). Xem [checklist](../SUBMISSION_CHECKLIST.md). Việc tự nộp LMS và xác nhận nộp vẫn do học viên thực hiện.

Không tự nhận bonus khi thiếu code, phép đo và giải thích tương ứng. Không sửa raw JSON hoặc grader để thay điểm.
