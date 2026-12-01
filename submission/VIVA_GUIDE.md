# Chuẩn bị vấn đáp hai phút

Tài liệu gợi ý do Codex soạn từ các bằng chứng, không phải lời tự nhận của học viên.
Hãy mở raw file, tự tính lại và giải thích bằng lời của mình. Thuộc một đáp án không
thay thế việc hiểu điều kiện đo hoặc yêu cầu tác giả trong RULES.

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

Trước khi nộp: tự chọn ba con số bất kỳ, mở nguồn, tính lại bằng máy tính và giải
thích điều gì thay đổi nếu batch, hardware, số camera hoặc cold start khác đi.
Nếu chưa giải thích được, cần học lại phần đó; không đánh dấu vấn đáp là đã hoàn tất.
