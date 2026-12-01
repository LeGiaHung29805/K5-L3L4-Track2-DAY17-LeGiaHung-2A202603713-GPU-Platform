# Chuẩn bị vấn đáp hai phút

Nội dung trình bày dựa trên raw kết quả và các giả định đã công bố.
[Nguồn và công cụ sử dụng](SOURCE_AND_TOOL_STATEMENT.md) được khai riêng.
Các kết luận cần gắn với điều kiện đo, đơn vị và giới hạn bằng chứng.

## Bản trình bày tham khảo khoảng hai phút

Bài lab sử dụng ResNet-18 trên 10.000 ảnh train và 2.000 ảnh test, chạy bằng RTX 3050 Ti local. Baseline train khoảng 890 ảnh/giây và inference khoảng 2.239 ảnh/giây. Profile cho 4,82 ms chờ dữ liệu so với 19,10 ms move+compute, nên phần tính toán và truyền dữ liệu được ưu tiên thử trước. AMP riêng không giúp trong lượt đo này. Cấu hình chọn dùng batch train 32, inference 128 và chuẩn hóa theo batch trên GPU, đạt train 1,23 lần và inference 3,25 lần baseline, đồng thời qua loss guard và agreement.

Ở phần song song, process phù hợp với Python thuần, còn threads/async hữu ích cho thư viện C hoặc IO theo từng workload. Lỗi spawn được xử lý bằng main guard và hàm có thể pickle. Shard dùng full ID cùng SHA256, đạt đủ 6.000 kiện không mất hoặc trùng. Queue policy giảm p95 chờ từ 142 xuống 2 giây trong mô phỏng vì phản ứng với backlog, trong khi CPU policy không thấy đúng áp lực IO.

CP5 thiết kế VisionLab 100 cho 100 camera, mỗi camera 5 FPS. API được đo riêng và đạt khoảng 750 request/giây local, thấp hơn throughput model. Hai tầng có hai replica tối thiểu và ba ở peak; cần prewarm vì cold process dài hơn SLO 500 ms. Chi phí tính cả GPU spare và reservation nhàn rỗi. Model chỉ đạt 37,55% accuracy nên mọi nhãn vẫn là gợi ý có con người xác nhận. Kết quả hiện đạt 67/67 điểm script ước tính; chất lượng production, seed ẩn và điểm TA chưa được xác nhận.

## Giải thích chi tiết theo câu hỏi

| Câu hỏi TA có thể chọn | Nguồn và số cần chỉ được | Điểm phải phân biệt |
|---|---|---|
| Vì sao agreement 99,95% mà accuracy chỉ 37,55%? | [S1 tag chọn](../results/s1/bench_train_batch32.json), [API test](../results/s3/app_benchmark.json) | Agreement so với FP32 cùng weights; accuracy so với nhãn thật. 751/2.000 ảnh đúng; không dùng model chấm tự động |
| Vì sao 7.287 ảnh/s không phải 7.287 API request/s? | [S1](../results/s1.json), [HTTP](../results/s3/app_benchmark.json) | S1 batch128 và scope harness; API khoảng750 RPS, batch trung bình16, có HTTP/queue/preprocess. Chưa tách riêng mọi nguyên nhân của chênh lệch |
| Một thay đổi không giúp là gì? | [AMP](../results/s1/bench_amp.json), [baseline](../results/s1/bench_baseline.json) | AMP riêng train724,6 <890,4 ảnh/s và infer1.668,6 <2.238,9. Không suy ra AMP luôn chậm trên mọi workload |
| Vì sao loại fused SGD dù agreement 100%? | [Lượt lỗi](../results/s1/failed/bench_fused_sgd.json), [log S1](s1/RUN_LOG.jsonl) | Loss/weights có NaN; argmax hỏng vẫn có thể trùng. Cờ valid của harness phản ánh GPU, chưa đủ kiểm chất lượng |
| Vì sao threads giúp W2/W3 nhưng W1 không tăng gần4×? | [Matrix](../results/s2/matrix.json), [FINDINGS](s2/FINDINGS.md) | Python thuần giữ GIL; checksum C có nhả GIL; IO có thể chồng lấp. Chênh lệch W1 threads1,14× trong một lượt không chứng minh GIL biến mất |
| s≈19,49% có nghĩa gì? | [Amdahl fit](../results/s2/amdahl_fit.json) | Fit normalized time của process runner, gồm startup/IPC. Không phải tỷ lệ chính xác của code tuần tự trong thuật toán; chưa có confidence interval |
| Vì sao dùng full ID + SHA256? | [Shard](../results/s2/shard.json), [code](../lab/s2/shard.py) | Salt Python hash khác giữa interpreter; depot quá thô gây hot shard. Max1538/(6000/4)=1,02533, mất0/trùng0 |
| Queue dùng nhiều worker-seconds hơn sao vẫn rẻ? | [S2](../results/s2.json) | CPU227 +0,2×122368=24700,6; queue395 +0,2×2=395,4. Phạt chờ chi phối, không chỉ so số worker |
| Vì sao CPU không thấy hàng đợi dài? | [CPU replay](../results/s2/autoscale_cpu_sim.json) | IO-bound worker bận vẫn chỉ khoảng15% CPU, target60%; queue tăng nhưng CPU policy không scale-up từ một worker |
| Có được lấy p95 queue2s của S2 để chứng minh SLO500ms không? | [S2](../results/s2.json), [DESIGN §3–4](s3/DESIGN.md) | Không. Replay1s, quyết định5s, khác đường API. CP5 đo app riêng và đề xuất prewarm/TTL; WAN/cluster chưa được nghiệm thu |
| Cold0,203s, process10,17s và budget45s khác gì? | [S1](../results/s1.json), [app](../results/s3/app_benchmark.json), [planning](../results/s3/planning_calculations.json) | Scope harness khác startup process. 45s là giả định scheduling/cache/provisioning budget, không phải số đo Pod |
| λTcold=22.500 frame thì buffer hết được không? | [Planning](../results/s3/planning_calculations.json) | 500×45=22500; đợi45s phá SLO500ms. Prewarm và bỏ frame cũ, không giấu cold start bằng backlog dài |
| Vì sao Little cho40 và30 nhưng không cộng thành70? | [design.yaml](s3/design.yaml) | 500×0,08=40 ở gateway; 500×0,06=30 ở worker. Gateway đang chờ worker nên hai tập chồng nhau; W là mean kế hoạch, không phải p95 đo |
| Vì sao cần ba replica peak? | [design.yaml](s3/design.yaml) | API ceil(500/(240×0,7))=3; GPU ceil(500/(384×0,6))=3. X240/384 là planning derate từ app thật, chưa phải capacity Linux/cgroup được chứng minh |
| Có bốn GPU nhưng chỉ ba Pod thì tính tiền thế nào? | [Cost](../results/s3/planning_calculations.json) | Bốn node reserved kể cảspare:96GPUh×0,11=10,56USD/ngày; thêm gateway1,002 vàplatform2 ⇒13,562USD/ngày. Giá đều giả định nội bộ |
| GPU memory allocated70MiB có cho phép chia hàng chục model? | [API benchmark](../results/s3/app_benchmark.json), [DESIGN §5](s3/DESIGN.md) | Không gồm toàn bộ context/driver/khác process. Chưa đo sharing; dùng GPU nguyên, MIG trên máy báo N/A |
| Mất node hoặc metrics adapter thì sao? | [Failure modes](s3/design.yaml), [controls](s3/manifests/30-controls.yaml) | Remove endpoint, thay trên spare, chỉ retry frame mới; CronJob nâng HPA floor trước peak. Các đường lỗi cluster chưa fault-inject |

Kiểm tra trước vấn đáp: chọn ba con số, mở raw nguồn, tính lại và nêu tác động
khi batch, hardware, số camera hoặc cold start thay đổi. Kết quả vấn đáp được
ghi nhận sau buổi đánh giá thực tế.
# Câu hỏi bổ sung cho bonus local

Nguồn: [hồ sơ bonus](bonus/README.md), [YOLOX](yolox/RESULTS.md),
[Gloo/3.14t/ladder](bonus/RESULTS.md).

| Câu hỏi | Trả lời và số đối chiếu |
|---|---|
| Batch8 tăng2,172× thì latency có giảm không? | Throughput147,42ảnh/s so67,86ảnh/s; thời gian/batch tăng14,736→54,267ms. Chọn batch theo yêu cầu chờ, không chỉ ảnh/s. |
| Vì sao FP16 không được chọn? | Batch1 FP16 chỉ55,13ảnh/s; raw box nền lệch, detection vẫn qua guard. Chưa đo kernel/occupancy để khẳng định nguyên nhân; giữ kết quả chậm. |
| ONNX thật sự chạy GPU không? |213node-event CUDA trong profile,0compute-event CPU ở lần kiểm; không chỉ kiểm provider name. Session.run6,575ms gồm copy, khác forward-only. |
| Một ảnh đúng có chứng minh giữ chất lượng detector không? | Chỉ chứng minh5detection ảnh mẫu khớp, minIoU≈0,999999 cho ONNX; chưa có COCOmAP. |
| B trong ring lấy ở đâu? | Ping-pong độc lập:2S/medianRTT. Với16MiB,N=2: dự báo13,625ms, đo19,163ms; mô hình thiếu latency/reduction và tranh chấp CPU/RAM. |
| 3,260× và2,948× khác gì? |3,260× so4threads GILbật/GILtắt;2,948× so tuần tự/4threads trong cùng GILtắt. Khác mẫu số; cùng executable/W1 và kết quả hash. |
| Có cài driver hôm nay không? | Có log lịch sử2025 và cài bổ sung mới: Windows device-install SUCCESS, CUDA/PyTorch sau cài đạt; NVIDIA suite lỗi registry/CPL, PnPUtil259/up-to-date. Chi tiết trong INSTALLATION. |
