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

## Đánh giá chi tiết và trạng thái thực tế

**Nguồn và tác giả.** [Bản khai báo](../SOURCE_AND_TOOL_STATEMENT.md) đã nêu người cung cấp thông tin, máy chạy, phần Codex thực hiện, nguồn số liệu và các giả định. Đây là khai báo nội dung thực tế, không phải xác nhận TA đã chấp thuận yêu cầu tác giả. Phần trình bày và giải thích các số đã được viết đầy đủ trong báo cáo và VIVA_GUIDE; chưa có kết quả vấn đáp thực tế.

**Điểm và bằng chứng.** Các phép tự kiểm đạt 67/67 D, S3 19/19 và status 14/14. Raw CP1–CP4, dự đoán trước matrix và FROZEN được giữ nguyên. Ngưỡng GPU còn chưa hiệu chuẩn; seed ẩn và 33 điểm TA chưa có kết quả. Vì vậy kết luận phù hợp là đã đạt trần script công khai trong điều kiện hiện tại, chưa phải 100/100 chính thức.

**Chất lượng và cách sử dụng.** Model đạt 751/2.000 ảnh đúng, tương ứng 37,55% top-1; agreement 99,95% chỉ phản ánh sự khớp FP32 cùng weights. Thiết kế dùng kết quả làm gợi ý học tập có kiểm duyệt. Gate 90% là mục tiêu chất lượng đề xuất, chưa đạt; chưa có cơ sở tự động chấm điểm.

**Triển khai và khả năng mở rộng.** Bốn manifest chứa cấu hình tài nguyên, readiness, HPA, lịch prewarm, quota và RBAC đã được kiểm tĩnh. Các phép đo app thật hỗ trợ các giả định, nhưng chưa có image Linux build, cluster deployment, adapter/WAN test hoặc fault injection. Các mục này là giới hạn nghiệm thu sản phẩm, không được nhận là đã triển khai chỉ vì YAML parse thành công.

**Nộp bài.** Mốc b68b263 đã được học viên cho phép công bố MSSV/email và đã push, [đối chiếu đủ 189 blob](../../results/publication.json). Các cập nhật hồ sơ giữ nguyên mốc kỹ thuật đó. [Checklist](../SUBMISSION_CHECKLIST.md) ghi phần văn bản đã hoàn thành và phân biệt với việc nộp LMS/vấn đáp chưa có biên nhận hoặc kết quả trong hồ sơ.

Không tự nhận bonus khi thiếu code, phép đo và giải thích tương ứng. Không sửa raw JSON hoặc grader để thay điểm.
