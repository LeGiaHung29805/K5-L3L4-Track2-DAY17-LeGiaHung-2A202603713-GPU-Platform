# VisionLab 100 — thiết kế CP5

> **Tác giả bản nháp:** Codex, theo yêu cầu của LeGiaHung, L3A, MSSV 2A202603713. Các số đo được tạo trên máy học viên bằng code đã lưu; các giả định được đánh dấu riêng. RULES.md yêu cầu thiết kế/báo cáo do học viên tự viết. Bản nháp AI này cần học viên tự kiểm chứng, giải thích và xử lý yêu cầu tác giả trước khi nộp; không tự bảo đảm điểm TA.

## Tóm tắt đọc trong hai phút

VisionLab 100 phục vụ **100 trạm camera học tập × 5 FPS = 500 request/s**, tăng 100 lần từ một trạm. SLO đề xuất p95 **500 ms** cho request hợp lệ được nhận. Hai tầng Deployment đều **2 replica tối thiểu, 3 tại peak**; mỗi classifier chiếm nguyên một RTX 3050 Ti 4 GiB. Dự phòng thêm một node GPU để thay thế/rolling update, tức pool dự kiến bốn GPU; hiện mới đo một GPU local, chưa có cluster bốn node.

Điểm tựa là số đo của **chính ứng dụng HTTP hai process**: 749.90 request/s, p95 51.65 ms local; open-loop 500 request/s hoàn tất 1.000/1.000 request. Sizing dùng mức giảm dự phòng thành 240 RPS/gateway và 384 RPS/classifier, không lấy 7.287 ảnh/s của benchmark S1 làm throughput API. Model chỉ đạt **37,55% top-1**: mọi kết quả dùng làm gợi ý học tập và phải được con người xác nhận, không tự động chấm điểm.

Ngân sách minh họa **13.562 USD/ngày**, khoảng **0.001255741 USD/1.000 request**, tính cả **bốn GPU đã đặt chỗ kể cả lúc nhàn rỗi**. Đây là giá phân bổ nội bộ giả định, chưa phải báo giá nhà cung cấp hoặc hóa đơn thực tế. Chưa deploy Kubernetes và chưa xác nhận SLO trên WAN.

## 1. Ứng dụng, tải và chất lượng

Người học gửi ảnh RGB 32×32 của mười nhóm CIFAR-10 để xem nhãn gợi ý, confidence và học về lỗi mô hình. Một request chứa đúng một ảnh, do đó image/s và request/s quy đổi 1:1 trong thiết kế này. Gateway kiểm schema/kích thước; GPU worker resize PIL bilinear lên 64×64, gom batch tối đa 128 trong tối đa 5 ms, normalize đúng S1, suy luận rồi trả kết quả.

**Giả định tải, không phải số đã đo ở cluster:** baseline một camera 5 FPS; 100 camera tạo peak 500 RPS; trung bình 125 RPS, peak/average=4. Một lịch tương thích là 2 giờ/ngày ở 500 RPS, 6 giờ ở trung bình 333,33 RPS và 16 giờ nghỉ: 10,8 triệu request/ngày. Floor hai replica vẫn giữ khi nghỉ để tránh cold start và hỗ trợ thay thế.

SLO 500 ms tính từ lúc client gửi request hợp lệ tới lúc nhận gợi ý; tỷ lệ nhận thành công mục tiêu ≥99% khi đủ warm capacity. Đây là **mục tiêu cần load-test sau triển khai**, không phải điều đã chứng minh cho 100 trạm. Không hứa giữ SLO này trong mọi sự cố node hoặc quá tải. Không lưu ảnh lâu dài; đầu vào mẫu không chứa dữ liệu người học ngoài request ID. Nếu mở sang ảnh người thật, phải bổ sung quy tắc thu thập/giữ dữ liệu và sự đồng ý phù hợp.

Model một epoch chỉ đạt 751/2.000 ảnh đúng (**37,55%**) trong phép đo API; 69,65% request bị đánh dấu review ở threshold 0,55. Nhóm 607 ảnh confidence cao cũng chỉ đúng khoảng **56,84%**. Vì vậy confidence cao vẫn là candidate, không phải đáp án đáng tin cậy. Đặt gate đề xuất ≥90% trên held-out domain và kiểm calibration trước mọi chức năng tự động chấm. Chưa huấn luyện lại hoặc khẳng định đạt gate đó.

## 2. Nút thắt và nguồn số liệu

| Nguồn | Số liệu thật | Dùng vào quyết định |
|---|---|---|
| [S1 export](../../results/s1.json) | 7.287,02 ảnh/s, batch 128; p95 batch 6,18 ms; cold 0,2027 s | Trần tham khảo của pipeline, không thay cho năng lực HTTP hoặc startup Pod |
| [Profile baseline](../../results/s1/profile_baseline_summary.json) | Chờ data 4,82 ms; move+compute 19,10 ms | Cơ sở các phép thử tối ưu; không phải profile của API mới |
| [S2 export](../../results/s2.json) | W1 process4 khoảng 2,06×; W2 threads 3,38×; W3 threads 4,27× | Python thuần cần process; IO gateway phù hợp concurrency; không gán nguyên speed-up đó cho code ảnh khác |
| [S2 A/B](../s2/FINDINGS.md) | p95 wait CPU 142 s → queue 2 s; cost 24.700,6 → 395,4 | Dùng queue và demand thay CPU cho serving IO/batching; kết quả mô phỏng không chứng minh SLO 500 ms |
| [API local](../../results/s3/app_benchmark.json) | Worker HTTP 773.89 RPS; gateway+GPU 749.90 RPS; mean 41.78 ms, p95 51.65 ms | Xây sizing từ serving path thực, kể cả decode/HTTP/queue/batching |
| [Streaming local](../../results/s3/app_stream_benchmark.json) | Offered 200/350/500 RPS đều 1.000/1.000 thành công; tại 500 RPS throughput kể cả drain 480.96 RPS | Giảm rủi ro chỉ đo closed-loop có backpressure; mỗi profile vẫn chỉ khoảng vài giây |

Gateway có phần CPU validate/base64 và phần chờ IO tới worker. GPU tier cần CUDA nhưng tốc độ end-to-end còn bị host, batch nhỏ và HTTP giới hạn. Khoảng cách 7.287 → 750 không chứng minh riêng GPU hoặc riêng CPU là nguyên nhân duy nhất: batch API trung bình chỉ 16.00, khác batch 128 của S1. `bound: gpu` trong YAML mô tả tầng sở hữu GPU, không phải kết luận mọi millisecond đều là kernel GPU.

Tất cả phép đo app dùng cùng checkpoint và pipeline như S1, trên một Windows host, 32 client đồng thời. App chưa được đo dưới cgroup CPU quota, Linux container, nhiều node, TLS hay WAN. Phải benchmark lại trên đúng node pool trước khi mua thêm hoặc triển khai thực tế.

## 3. Sizing, Little và cold-start headroom

Phép tính được tái lập bởi [build_design.py](build_design.py); kết quả ở [planning_calculations.json](../../results/s3/planning_calculations.json), dữ liệu checker ở [design.yaml](design.yaml).

Lấy throughput open-loop đã quan sát 480,95697 RPS, rồi dùng **hệ số lập kế hoạch giả định**: gateway floor(0,5×480,95697)=240; worker floor(0,8×480,95697)=384. X của gateway là lower-bound dẫn xuất từ cả pipeline có upstream; chưa đo riêng điểm bão hòa gateway hoặc chứng minh hệ số 0,5 bù đủ CPU quota. Không nhận hai hệ số này là phép đo mới.

| Tầng | λ peak | X kế hoạch RPS/replica | ρ | ceil(λ/(Xρ)) | Min | W mean kế hoạch | L=λW |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gateway | 500 | 240 | 0,70 | ceil(2,9762)=3 | 2 | 0,080 s | 40 |
| GPU worker | 500 | 384 | 0,60 | ceil(2,1701)=3 | 2 | 0,060 s | 30 |

Hai floor tính max(2, ceil(125/(Xρ))) để còn ít nhất hai replica. Gateway 80 ms và worker 60 ms là **giả định mean sojourn cho planning**, không phải p95 đo. Gateway giữ request trong lúc đợi worker, nên hai tập in-flight chồng nhau: **không cộng 40+30 thành số request khác nhau, hoặc cộng hai W như các bước tuần tự độc lập**. Little áp dụng cho từng ranh giới hệ thống theo mean khi ổn định.

Tại peak, budget service gateway 3×240×0,7=504 RPS; GPU 3×384×0,6=691,2 RPS. Hai gateway off-peak có budget 336 RPS, khá sát mức off-peak 333,33; cần cảnh báo trước khi sát ngưỡng và cho phép HPA giữ replica thứ ba lâu hơn, làm chi phí thực tăng so kịch bản điển hình.

**Không dùng cold S1 thay cold Pod:**

- Harness S1: 0,2027 s ⇒ λT = **101.36 ảnh**; không gồm import Python/CUDA context/tạo loader.
- Hai startup process worker đã đo: khoảng 5,40 và 10,17 s. Dùng giá trị lớn đã thấy ⇒ **5085.64 ảnh**. Hai sample không đủ để gọi đây là p95 startup.
- Budget cluster giả định cho worker: **45 s** trên node đã có driver/runtime, đã cache image ⇒ λT = **22.500 ảnh**. Gateway budget 2 s ⇒ **1.000 request**. Đây là budget cần nghiệm thu, không phải guarantee nếu phải cấp node/pull image mới.

Buffer 22.500 frame trong 45 s sẽ phá SLO 500 ms. Vì vậy không dùng hàng đợi dài để che cold start: prewarm floor ba replica trước peak 60 s, giữ hai replica ngoài peak, dùng queue age 100 ms và loại frame cũ. Budget hàng đợi toàn hệ thống mong muốn λ×0,1=50 frame; app demo mới áp giới hạn 256 job/pod và TTL 100 ms, chưa có bộ admission 50 frame toàn cluster. Cần bổ sung admission/coalescing theo camera trước khi coi thiết kế là production-ready.

SLO budget đề xuất: gateway validate 10 ms, đợi gom batch tối đa 5 ms, queue age ≤100 ms, xử lý/HTTP nội bộ 100 ms, WAN 150 ms, UI 20 ms =385 ms, còn115 ms dự phòng. Đây là phân bổ mục tiêu, không cộng các p95 đo độc lập để chứng minh p95 end-to-end.

## 4. Kiến trúc và tín hiệu scale

```mermaid
flowchart LR
    C[100 camera học tập · 5 FPS] --> A[Gateway · 2–3 pods]
    A --> S[GPU ClusterIP Service]
    S --> Q[Queue mỗi pod · TTL 100 ms]
    Q --> G[ResNet GPU · 2–3 pods]
    G --> A
    A --> R[Candidate + confidence · người học xác nhận]
    A -. metrics .-> M[Prometheus + adapter]
    G -. metrics .-> M
    M --> H[HPA v2 · RPS + concurrency/queue]
    H -. replicas .-> A
    H -. replicas .-> G
    P[Cron prewarm · floor 3 trước peak] --> H
```

Gateway và GPU là Deployment stateless + ClusterIP. HTTP response trả thẳng cho client; không cần một broker lưu ảnh lâu vì frame camera có giá trị theo độ mới. Queue chỉ trong RAM của worker, nên mất node có thể mất request; client gửi frame mới, không retry vô hạn frame đã cũ. Request ID định danh camera/sequence/model dự kiến giúp audit/idempotency ở client, không hứa exactly-once trong mạng. Bài shard S2 chỉ chứng minh phân công đúng trên danh sách cố định, không giải quyết mọi retry serving.

Metrics thực từ `/metrics`: requests, active, pending, errors. HPA gateway dùng RPS target168/replica và concurrency target13,44; GPU dùng RPS target230,4 và queue depth23. HPA chọn khuyến nghị lớn nhất trong các metric, giới hạn2–3. Prometheus phải gắn namespace/pod labels; adapter phải expose alias `visionlab_rps`, `visionlab_concurrency`, `visionlab_queue_depth`. ConfigMap rules là **mẫu cần merge vào adapter đang chạy**, không tự cài adapter bằng việc tạo ConfigMap.

HPA/kỳ tính rate 1 phút không thể phản ứng trong 500 ms; vì thế schedule/warm floor là cơ chế đón peak, HPA là cơ chế bổ sung. CP4 quyết định mỗi5 s và có p95 queue2 s; không mang nguyên policy đó sang rồi tuyên bố đạt500 ms. Trong lịch minh họa Asia/Bangkok:08:59 tăng floor lên3;11:00 trả floor2; scale-down stabilization60 s và giảm1 pod/60 s. Dự phòng6 phút/ngày cho warm/drain trong cost. Chỉ Role patch hai HPA được cấp cho CronJob; serving Pods không có service-account token.

## 5. GPU, cô lập và quota nhiều team

Chọn cùng lớp **RTX3050Ti Laptop 4GiB** đã đo, một GPU nguyên/pod. Pool tương lai bốn node GPU: tối đa ba phục vụ và một spare/rollout. User hiện chỉ có một GPU được đo; các node còn lại là đề xuất capacity, không phải tài sản đã được xác minh. Node label `visionlab.example/gpu-family=rtx3050ti` do quản trị đặt sau kiểm chứng model/driver, không suy ra tự động từ tên node. Kế hoạch Linux cần đo lại; chưa chứng minh cùng tốc độ như Windows.

Không chọn time-slicing/MPS cho online tier: chỉ mới có số đo khi một workload dùng GPU; chưa có bằng chứng latency/cô lập khi chia sẻ. NVIDIA nêu time-slicing không có memory/fault isolation giữa replicas như MIG. Máy local báo MIG N/A; không đề xuất MIG slice cho GPU này. Dedicated giúp đơn giản contract, nhưng không chữa các bottleneck CPU/HTTP.

Allocator peak đã đo **70.33 MiB**, không bao gồm mọi byte CUDA context/driver hoặc process khác. Không lấy số nhỏ này để nhận có thể chia hàng chục model an toàn trên4GiB. Mô hình CNN không có KV cache của LLM; VRAM gồm weights FP32, activation, cuDNN workspace và CUDA runtime.

Online namespace có ResourceQuota **4 GPU**, đủ cho3 peak +1 surge, không cho team training mượn reservation này. Với nhiều team, đề xuất batch pool riêng và Kueue ClusterQueue/LocalQueue: quota danh nghĩa1GPU/team, borrowingLimit0 ở giai đoạn đầu, Job checkpoint được trước preemption. Các Kueue resources đó là chính sách đề xuất cho pool khác, chưa được tạo trong bốn file online và chưa đưa chi phí training vào cost serving. Không có đảm bảo lấy lại một GPU đang train nếu không triển khai cơ chế preemption/checkpoint.

## 6. Bốn manifest và contract triển khai

| File | Resource và mục đích |
|---|---|
| [00-platform.yaml](manifests/00-platform.yaml) | Namespace, quota4GPU, model/pipeline SHA, mẫu adapter rules |
| [10-api.yaml](manifests/10-api.yaml) | Gateway Deployment/Service/HPA/PDB, Ingress TLS và tài nguyên CPU/RAM |
| [20-gpu.yaml](manifests/20-gpu.yaml) | GPU Deployment/Service/HPA/PDB, GPU integer1, anti-affinity giữa node |
| [30-controls.yaml](manifests/30-controls.yaml) | CronJob prewarm/reset, Role hạn chế, NetworkPolicy ingress GPU |

GPU readiness chỉ thành công sau SHA weights/pipeline đúng, state hữu hạn, load model, chạy warm-up CUDA và synchronize. Startup probe cho tối đa120 s; budget vận hành45 s có cảnh báo riêng. Gateway readiness còn kiểm upstream ready. Liveness không dùng queue dài làm lý do restart; lỗi GPU fatal đặt failed để controller thay thế Pod. PDB chỉ giúp voluntary disruption, không bảo đảm sống sót trước mất điện node.

Manifests dùng `nvidia.com/gpu: 1` cả requests/limits. maxSurge1 cần quota và node spare; imagepull/cache/driver/NVIDIA device plugin phải sẵn. Images `visionlab-gateway:cp5-local`, `visionlab-worker:cp5-local` là tên build local, **chưa có trong registry**. Trước triển khai cần build, kiểm Linux wheels, load/push image lên registry được phép và thay bằng digest, cấp node labels, cài monitoring/adapter/CNI thực thi NetworkPolicy, TLS/device auth và admission theo camera. IngressClass `campus`, domain `visionlab.example.invalid` và TLS Secret `visionlab-tls` là contract cần cấu hình thật; secret không có trong repo. Ingress access logs phải xuất rate 400/413 theo camera. Không có secret thật trong repo.

Build dự kiến từ root (chưa thực thi image build):

```text
docker build --target gateway -f submission/s3/app/Dockerfile -t visionlab-gateway:cp5-local .
docker build --target worker -f submission/s3/app/Dockerfile -t visionlab-worker:cp5-local .
```

Dockerfile-specific ignore chỉ đưa app/lab/requirements và đúng checkpoint vào context; bỏ .venv/data/Git. Checkpoint không commit theo SUBMISSION, nhưng build image worker cần file local hoặc lấy đúng artifact từ kho được phép rồi kiểm SHA. Container build/deploy và custom-metrics API chưa được kiểm chứng bằng cluster thật; checker YAML không thay thế các bước này.

## 7. Khi nó hỏng: phát hiện sớm và giảm tác động

| Lỗi riêng của ứng dụng | Phát hiện | Phản ứng |
|---|---|---|
| Camera sends a JPEG or wrong-size buffer to the fixed RGB protocol | Ingress 400/413 access-log rate per camera >1% over 1 min | Convert to 32x32 RGB on client, cap body at 8192 bytes, quarantine faulty client version |
| Checkpoint or normalization pipeline does not match the deployed model version | MODEL_SHA256/PIPELINE_SHA256 mismatch; startup/readiness fails; canary agreement drops | Do not route traffic, stop rollout and restore the pinned image/model pair |
| Synchronized camera frames create stale queued work during GPU warm-up | pending age >100 ms, HTTP 429 >1%, all workers starting or HPA at max | Keep latest frame per camera, drop stale work, reduce 5 to 2 FPS temporarily, prewarm before class |
| GPU node resets or CUDA fails while a frame batch is executing | worker /readyz 503, GPU error/NodeNotReady, failed requests and batch completion stall | Remove endpoint, reschedule on one reserved spare GPU; retry only a fresh frame with bounded backoff |
| Single-epoch model is too inaccurate for automatic classroom grading | Measured test accuracy 37.55%; held-out canary below proposed 90% release gate; confidence drift | Keep every output advisory and human-confirmed; retrain/calibrate separately before any automated grading |
| Custom metrics adapter stops publishing queue and RPS before a scheduled peak | HPA FailedGetPodsMetric/ScalingActive=False or metrics missing for 30 s | Scheduled RBAC-limited job raises both HPA floors to peak; alert operator and keep warm replicas |

Test đã có:3 HTTP error paths (base64 sai, shape sai, quá kích thước), startup/ready thật với model CUDA,2.000 test image qua mỗi đường closed-loop và1.000 request/profile ở ba mức offered load. Chưa fault-inject mất node/driver/adapter hoặc ép OOM. Canary gate chất lượng và admission toàn cluster vẫn phải nghiệm thu trước triển khai.

Kịch bản giả định sai: λ tăng3× thành1.500 RPS cần ceil(1500/168)=9 gateway và ceil(1500/230,4)=7 worker, vượt max3/quota4 hiện tại. Không tự mua/scale vô hạn: giảm camera15FPS về5FPS hoặc phản hồi429 cho frame dư, ưu tiên frame mới; báo cần cấp thêm capacity nếu tải nghiệp vụ thật sự tăng. Mất một GPU tại peak làm hai worker chịu250RPS/worker, có điểm local350RPS tham khảo nhưng chưa chứng minh SLO khi failover nhiều node.

## 8. Chi phí, phương án rẻ hơn và điểm hòa vốn

**Giá là giả định lập ngân sách, không phải giá cloud đã tra được:** GPU node-hour0,11USD gồm node/CPU host của worker; ví dụ capex1.200USD khấu hao3năm (~0,04566/h), power100W×0,15USD/kWh (=0,015/h), vận hành30USD/tháng (~0,04167/h), tổng~0,10233 làm tròn lên0,11. Các giá/chu kỳ này đều giả định, không phải giá mua máy hoặc giá điện của học viên. Gateway0,02USD/replica-hour; platform/monitoring/network nội bộ2USD/ngày. WAN egress ngoài campus, lưu ảnh, training và nhân sự ngoài khoản giả định chưa được báo giá.

Phải phân biệt **GPU đang chạy Pod** và **GPU đã đặt chỗ**:

- Active floor:2×24=**48 GPU-hour/ngày**; active cả ngày ở peak:3×24=**72 GPU-hour/ngày**.
- Profile điển hình22−0,1 giờ floor +2,1 giờ peak ⇒ **50,1 active GPU-hour** và50,1 gateway-replica-hour.
- Pool đặt chỗ cả spare:4×24=**96 GPU-hour/ngày** vẫn phải tính tiền; không nhận scale-down Pod là xóa chi phí node đã reserve.
- Tổng:96×0,11 +50,1×0,02 +2 = **13.562 USD/ngày**.10,8 triệu request/ngày ⇒ **0.001255741 USD/1.000 request**. Nếu gateway cũng luôn ở peak24h, bound cùng giá là10,56+1,44+2=14USD/ngày, chưa tính rollout bất thường/egress thực.

**Economy:** giảm5→2FPS, chấp nhận một GPU và không có spare/HA GPU; gateway min1/peak2. Peak200RPS, avg50RPS; GPU1×24=24h, gateway26,1h. Tổng24×0,11+26,1×0,02+2=**5.162 USD/ngày**; xử lý4,32triệu request/ngày ⇒ **0.001194907 USD/1.000 request được xử lý**. Không dùng10,8triệu frame ban đầu làm mẫu số khi đã bỏ60% frame. Economy rẻ hơn theo ngày nhưng unit cost cao hơn vì fixed cost và ít request.

Tiết kiệm **8.400 USD/ngày** trong mô hình reservation/chargeback, đổi lại độ phân giải thời gian giảm và mất GPU là gián đoạn toàn bộ phục vụ. Nếu thêm50USD chi phí cấu hình/chuyển đổi (giả định), hòa vốn50/8.400 = **5.95 ngày**, với điều kiện thật sự giải phóng được ba GPU reservation và tải giữ như giả định. Nếu máy đã mua và không tái phân bổ được, khấu hao không biến thành cash saving khi tắt Pod; phải tính lại bằng điện/vận hành thực, không dùng thời gian hòa vốn này như ROI mua phần cứng.

Giới hạn quan trọng hơn chi phí: model còn không đạt chất lượng. Chưa nên mua thêm node chỉ để scale một tính năng tự chấm chưa đủ chính xác. Demo phục vụ việc học và đo hệ thống; gate chất lượng phải qua trước sản phẩm thật.

## 9. Tái lập và đối chiếu rubric

```text
python -m submission.s3.app.benchmark
python -m submission.s3.app.benchmark --stream-only
python -m submission.s3.build_design
python run.py s3 check
python run.py status
python run.py grade
```

Lệnh benchmark tạo số đo mới; sao lưu/tạo tag trước khi chạy lại để giữ lịch sử, không sửa raw cũ. Code server đo tương ứng commit5e92032. Xem [RUBRIC_REVIEW.md](RUBRIC_REVIEW.md) và [báo cáo](../../report/individual/2A202603713_LeGiaHung.md) để đối chiếu cả điểm script lẫn phần TA. Đạt checker chưa đồng nghĩa SLO, chất lượng, khả năng deploy hoặc yêu cầu tác giả đã được chấp nhận.

## Nguồn

- [Kubernetes GPU scheduling](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/)
- [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes HPA và custom metrics](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)
- [NVIDIA time-slicing và isolation](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/gpu-sharing.html)
- [Kueue ClusterQueue](https://kueue.sigs.k8s.io/docs/concepts/cluster_queue/)
- [Docker build context/ignore](https://docs.docker.com/build/concepts/context/)
- Toàn bộ thông số thực nghiệm từ các raw JSON đã dẫn; số lập kế hoạch từ script derivation. Codex soạn code, thực thi phép đo, tính toán và bản nháp theo yêu cầu; chưa xác nhận học viên tự trình bày được.
