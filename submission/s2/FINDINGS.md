# S2 · FINDINGS — CP3 và CP4

**Nguồn tác giả:** Codex soạn tài liệu và dự đoán ban đầu theo yêu cầu trực tiếp của học viên, từ phép đo trên máy local của LeGiaHung. Đây là nội dung AI hỗ trợ, cần học viên kiểm chứng và giải thích; `RULES.md` yêu cầu dự đoán/phân tích của học viên. Tài liệu này không xác nhận điều kiện tác giả hoặc điểm TA. Phần CP4 được bổ sung sau khi chạy shard và các mô phỏng, giữ nguyên toàn bộ dự đoán CP3 ban đầu.

## 1. Điều kiện và lịch sử

Python 3.12.10 trên Windows, 12 logical CPU; matrix dùng **4 worker**. CP3 là thí nghiệm CPU/IO, không dùng GPU để làm W1/W2/W3 dù fingerprint vẫn ghi GPU hiện có trên máy.

[Dự đoán gốc](predictions.yaml) có đủ chín số và lý do, được commit tại **ef7f6d2 trước lần matrix đầu tiên**. Đây là dự đoán do Codex đề xuất, được đánh dấu ngay trong file trước khi đo; không thay thành lời tự nhận của học viên. Hash và thời điểm được đối chiếu trong [RUN_LOG.jsonl](RUN_LOG.jsonl). Không sửa dự đoán sau khi đã thấy kết quả.

- Starter: [matrix 8/12 ô](../../results/s2/before_fix/matrix.json), ba ô processes lỗi pickle lambda và W3 async chưa cài đặt. [Demo spawn ban đầu](../../results/s2/before_fix/run_spawn.log) tạo pool khi module được import lại, dẫn đến lỗi khởi động process.
- Sửa code tại [executors.py](../../lab/s2/executors.py), [demo_spawn.py](../../lab/s2/demo_spawn.py), commit **af795dc** trước khi đo bản sửa. Giữ nguyên start method `spawn`.
- Sau sửa: [matrix 12/12 ô](../../results/s2/matrix.json), [spawn thành công](../../results/s2/run_spawn.log). [Mười kiểm tra chức năng](../../results/s2/run_functional_checks.log) kiểm thứ tự, nhiều đối số, giới hạn async, hủy task, worker spawn và kết quả IO thật; timing matrix tự nó không kiểm đủ các tính chất này.

## 2. Dự đoán so với kết quả

Speed-up cho từng workload = thời gian sequential / thời gian mode tương ứng trong **cùng lượt matrix**. Chênh lệch trong bảng là đo − dự đoán, đơn vị hệ số ×, không phải phần trăm sai số. Sequential: W1 **2.2147 s**, W2 **1.6714 s**, W3 **6.5380 s**.

| Việc | Mode | Dự đoán ban đầu | Đo được | Chênh lệch | Thời gian s |
|---|---|---:|---:|---:|---:|
| W1 | threads | 0.95× | 1.14× | +0.19× | 1.9381 |
| W1 | processes | 2.50× | 2.06× | -0.44× | 1.0760 |
| W1 | async | 1.00× | 1.04× | +0.04× | 2.1199 |
| W2 | threads | 3.00× | 3.38× | +0.38× | 0.4948 |
| W2 | processes | 2.50× | 2.08× | -0.42× | 0.8022 |
| W2 | async | 1.00× | 1.02× | +0.02× | 1.6332 |
| W3 | threads | 3.80× | 4.27× | +0.47× | 1.5321 |
| W3 | processes | 3.20× | 3.55× | +0.35× | 1.8416 |
| W3 | async | 3.90× | 4.06× | +0.16× | 1.6098 |

### W1 — Python thuần, GIL và overhead process

Threads đạt 1,14× thay vì dự đoán 0,95×, nhưng không có mức tăng gần bốn lần. Một lượt đo nhỏ hơn sequential không chứng minh các phép tính Python đã chạy song song qua GIL; chưa có đo lặp để tách xung nhịp, tải nền và nhiễu.

Processes đạt 2,06×, thấp hơn dự đoán 2,50×. Mỗi process có interpreter/GIL riêng nên có thể chạy các task độc lập trên nhiều core; timer còn bao gồm tạo pool bằng spawn, gửi task, gom kết quả và đóng pool. Chỉ có 16 task nên overhead không được khấu hao như một job dài. Chưa có profile tách riêng từng khoản overhead để gán chính xác phần chênh lệch.

Async đạt 1,04× so dự đoán 1,00×. Harness gọi W1 đồng bộ ngay trong coroutine; không có await bên trong phép tính CPU, nên event loop vẫn bị chiếm. Đây là gần tuần tự trong lần đo, không phải cơ chế để tăng số core cho Python thuần.

### W2 — checksum C có nhả GIL

Threads đạt 3,38× so dự đoán 3,00×; processes đạt 2,08× so dự đoán 2,50×. W2 gọi hashlib với block lớn, thực thi ở C và nhả GIL; vì thế threads có thể chồng lấp phần tính trên nhiều core, đồng thời không cần khởi động interpreter con. Process vẫn có khả năng song song, nhưng trả thêm chi phí spawn/IPC trong phép đo này.

Async đạt 1,02×, gần dự đoán 1,00×: hàm checksum vẫn đồng bộ trong coroutine; việc hàm C nhả GIL không tự tạo thêm thread hoặc làm event loop chạy nhiều checksum cùng lúc. Không kết luận threads luôn thắng processes cho mọi thư viện C hoặc kích thước task.

### W3 — IO, giới hạn concurrency và số đo vượt bốn

Threads/processes/async đạt lần lượt 4,27× / 3,55× / 4,06×, so dự đoán 3,80× / 3,20× / 3,90×. Cả ba có thể chồng lấp thời gian chờ server; processes thấp hơn hai cách còn lại trong lượt đo này, phù hợp với việc phải trả thêm startup.

Giới hạn bốn yêu cầu đang chạy không có nghĩa tỉ số thời gian đo bắt buộc ≤4 trong mọi lượt. Mốc lý tưởng 4× giả định chi phí mỗi request không đổi; thực tế sequential và concurrent chịu scheduling, connection overhead, độ trễ server và tải nền khác nhau. Chưa có lặp đo/interval để khẳng định mức 4,27× là một lợi ích ổn định; không diễn giải nó như tăng năng lực thuật toán vượt giới hạn concurrency.

## 3. Vì sao code sửa chạy được

`demo_spawn` giữ hàm square ở top level và chỉ tạo pool dưới `if __name__ == "__main__"`. Process con import module mà không tạo tiếp một pool. Context vẫn là spawn.

`run_processes` gửi trực tiếp hàm có thể import/pickle cùng các đối số bằng submit, thay lambda cục bộ. Kết quả đọc từ danh sách Future theo thứ tự task đầu vào; task hoàn tất sớm hơn không làm đảo kết quả.

`run_async` dùng Semaphore(n), await hàm IO bên trong semaphore và gom kết quả theo thứ tự đầu vào bằng gather. Nếu một task lỗi hoặc runner bị hủy, các task còn lại được hủy và await hoàn tất cleanup. Đây là việc kiểm tính đúng/giới hạn tài nguyên; không sửa harness để làm đẹp tốc độ.

## 4. Đường scaling W1 và fit Amdahl

Lệnh đã chạy:

```text
python run.py s2 scale --w w1 --mode processes --ns 1,2,4,8
python -m submission.s2.fit_amdahl
```

[Raw scaling](../../results/s2/scale_w1_processes.json) dùng **T(1) của process runner** làm mốc, bao gồm cả chi phí process; khác với mốc sequential trong matrix. Không trộn hai mốc để tính speed-up. Các điểm là những lần chạy khác nhau nên thời gian n=4 cũng có thể khác ô W1/processes của matrix.

| Process n | T(n) s | S(n) đo | Hiệu suất S(n)/n | S(n) fit |
|---:|---:|---:|---:|---:|
| 1 | 2.4221 | 1.000× | 100.0% | 1.000× |
| 2 | 1.2955 | 1.870× | 93.5% | 1.674× |
| 4 | 0.8953 | 2.705× | 67.6% | 2.524× |
| 8 | 0.8576 | 2.824× | 35.3% | 3.384× |

Mô hình: `S(n) = 1 / (s + (1-s)/n)`. Script [fit_amdahl.py](fit_amdahl.py) fit least squares không trọng số trên **T(n)/T(1)**, dùng dạng tuyến tính `T(n)/T(1) = 1/n + s*(1-1/n)`, rồi ràng buộc `0 ≤ s ≤ 1`. Cụ thể `a_n=1−1/n`, `b_n=T(n)/T(1)−1/n`, và `s=sum(a_n*b_n)/sum(a_n²)` trước khi clip.

Kết quả [amdahl_fit.json](../../results/s2/amdahl_fit.json): **s = 0.194911**, khoảng **19.49%**; normalized-time RMSE **0.04485**. Giới hạn lý tưởng `1/s ≈ 5.13×` chỉ là ngoại suy của mô hình.

Đây là phần không song song **hiệu dụng** trên workload/harness này: gồm overhead pool, IPC, task scheduling và các yếu tố phần cứng; không phải kết luận rằng đúng tỷ lệ đó trong thuật toán route cost là code tuần tự.

Tăng 4 → 8 process chỉ tăng speed-up khoảng 4,4%, trong khi hiệu suất giảm 67,6% → 35,3%. Mô hình fit dự báo n=8 nhanh hơn điểm đo thực tế; overhead không hằng và tài nguyên CPU/xung nhịp có thể làm mô hình lý tưởng không khớp. Với một lần đo mỗi n và không có confidence interval, không bảo đảm tiếp tục tăng process sẽ tiến tới 5,13×. Số worker dự đoán ban đầu vẫn giữ nguyên là 4.

[Kiểm tra hàm fit](../../results/s2/run_fit_checks.log) phục hồi đúng tham số từ dữ liệu mô hình tổng hợp và từ chối đầu vào không hợp lệ. Dữ liệu tổng hợp chỉ dùng kiểm tra công thức, không được dùng thay cho phép đo máy thật.

## 5. CP4 — Chia dữ liệu và autoscale

### 5.1. Hai lỗi shard và bằng chứng trước/sau

[Starter shard](../../results/s2/before_cp4/shard.json) xử lý đúng một lần **284/6.000** kiện, có **2066 mã kiện bị xử lý nhiều lần và **3650 kiện bị mất. `duplicates` đếm số mã kiện có số lần xử lý >1, không phải tổng số thao tác dư.

Hai nguyên nhân độc lập:

1. `hash(key)` của Python được salt khác nhau giữa các interpreter. Với spawn, mỗi process tự phân công từ toàn bộ danh sách nhưng có thể tính rank khác nhau cho cùng khóa, gây mất/trùng.
2. Khóa chỉ lấy depot gom quá nhiều kiện vào một nhóm; HCM/HN có phân bố lệch. Chỉ thay hash ổn định vẫn chưa giải quyết lệch tải khi khóa vẫn quá thô.

Sửa [shard.py](../../lab/s2/shard.py): dùng nguyên parcel ID gồm depot–route–sequence làm khóa, SHA256 trên UTF-8 rồi đổi digest thành số nguyên modulo n. Với cùng ID và n, rank nhất quán giữa process; hash phân tán cả các kiện cùng depot. Không đặt PYTHONHASHSEED chung để che lỗi.

[Shard sau sửa](../../results/s2/shard.json), **6000/6.000** kiện đúng một lần, mất **0**, trùng **0**:

| Rank | Số kiện |
|---:|---:|
| 0 | 1513 |
| 1 | 1485 |
| 2 | 1464 |
| 3 | 1538 |

Imbalance = max số kiện / (6.000/4) = **1.025333×**, đạt giới hạn ≤1,25×. Thời gian wall của lượt này là **1.9767 s**, gồm startup process và checksum do runner thực hiện. Đây là độ cân bằng theo số kiện, chưa chứng minh cân bằng chi phí nếu mỗi kiện có kích thước hoặc thời gian xử lý khác nhau.

[Kiểm tra CP4](../../results/s2/run_cp4_functional_checks.log) xác nhận rank giống nhau ở ba interpreter có PYTHONHASHSEED khác nhau, kiểm phân bố trên năm seed dữ liệu khác và các n=2/4/8/16, cùng các trường hợp n không hợp lệ. Mọi rank phải dùng cùng số shard n; thay n giữa lúc xử lý cần cơ chế phối hợp riêng mà bài này chưa cài đặt.

### 5.2. Policy A — CPU baseline vì sao không tăng worker

Policy CPU tham chiếu được giữ nguyên. Trong replay, công việc IO-bound có CPU tối đa khoảng 15% khi worker bận hoàn toàn, trong khi target CPU là 60%. Hàng đợi dài không làm CPU vượt target, nên baseline xuất phát một worker và không có quyết định scale-up. Worker Running/starting vẫn tốn chi phí nhưng chỉ worker Ready mới phục vụ được task.

Đây là kết luận từ [sim.py](../../lab/s2/sim.py) và timeline của lượt đo, không phải khẳng định rằng CPU luôn là metric không phù hợp cho mọi ứng dụng.

### 5.3. Policy B — Ước lượng từ hàng đợi và cold start

Chỉ thay hàm `policy_queue` trong [policy.py](../../lab/s2/policy.py); giữ Obs, constants và policy_cpu của đề. Bản code được lưu trước phép đo tại commit **7c546f2**, [snapshot](code_snapshots/cp4_queue_v1/policy.py) và [execution log](RUN_LOG.jsonl).

Ký hiệu q là task đang chờ, c là capacity task/s/worker, R là worker Ready, P là worker đang Starting, Δt là khoảng giữa hai quan sát. Khi có backlog, ước lượng:

```text
arrival_rate = max(0, (q - q_prev)/Δt + min(R_prev, R)*c)
rate = max(arrival_rate, 0.6*arrival_rate + 0.4*rate_prev)
projected_backlog = q + max(0, rate - R*c)*T_cold
horizon = max(DECIDE_EVERY, T_cold)
needed_total = ceil((rate + projected_backlog/horizon)/c)
```

Ở quan sát đầu có backlog, dùng `R*c + q/DECIDE_EVERY` làm ước lượng khởi tạo. Ước lượng tăng ngay theo tải tăng và giảm có làm mượt. Đây là xấp xỉ: nếu queue mới xuất hiện giữa hai quan sát thì worker chưa chắc đã bận đủ cả Δt; code không biết arrival rate thật hoặc tương lai.

- Đơn vị: q/horizon là task/s; cộng với rate rồi chia c cho ra số worker. `needed_total` là tổng worker mong muốn, không phải số cần cộng thêm vào R+P.
- Pending workers được tính một lần trong `current=R+P`; không coi P đang phục vụ task ngay. Khi q>0, giữ ít nhất current để tránh hủy worker đang khởi động, đồng thời tăng nếu tổng nhu cầu cao hơn.
- Khi q=0, chờ quiet window `max(15 s, T_cold)`. Còn starting thì giữ nguyên; sau quiet window giảm một worker mỗi lần quyết định 5 s, giữ tối thiểu một worker. Cách này hạn chế hủy startup và scale-down rồi phải trả lại cold start.
- Kẹp kết quả trong giới hạn 1–16 của đề. Không đọc seed, MSSV, arrivals tương lai hoặc bảng reference cost trong policy.

Dự báo backlog coi phần công suất thiếu hiện tại tiếp tục thiếu trong T_cold; không biết chính xác thời điểm từng worker đang Starting sẽ Ready. Nó có thể dự phòng quá nhiều nếu burst ngắn hơn cold start hoặc worker sắp Ready. Đây là đánh đổi giữa tiền worker và thời gian chờ, không phải bộ dự báo chính xác tải tương lai.

### 5.4. So sánh A/B cùng điều kiện

Các lệnh đã chạy tại root:

```text
python run.py s2 shard
python run.py s2 autoscale --policy cpu
python run.py s2 autoscale --policy queue
python run.py s2 export
```

Đây là **mô phỏng deterministic bằng replay gốc**, không phải kết quả chạy cluster live. Hai policy dùng cùng seed **1519**, capacity 8 task/s/worker, trace 90 s và `T_cold = 0.2027124000 s` từ [S1 export](../../results/s1.json). Replay tiếp tục drain hàng đợi sau khi ngừng nhận task nên thời gian chạy mô hình có thể vượt 90 s. Độ phân giải replay là 1 s; cold 0,2027 s sẽ được quan sát Ready ở mốc giây kế tiếp, không phải mô phỏng dưới giây chính xác.

| Metric | A: CPU | B: Queue |
|---|---:|---:|
| Task phục vụ | 1790 | 1790 |
| p95 thời gian chờ s | 142.0 | 2.0 |
| Tỷ lệ chờ >2 s | 92.6816% | 0.1117% |
| Worker-seconds | 227.0 | 395.0 |
| Late-task-seconds | 122368.0 | 2.0 |
| Cost theo đề | 24700.6 | 395.4 |
| Số lần đổi worker | 0 | 10 |

Nguồn: [CPU raw](../../results/s2/autoscale_cpu_sim.json), [queue raw](../../results/s2/autoscale_queue_sim.json), [log CPU](../../results/s2/run_autoscale_cpu_sim.log), [log queue](../../results/s2/run_autoscale_queue_sim.log).

Cost = worker-seconds + 0,2 × tổng max(wait−2, 0) theo từng task. Vì vậy A = 227 + 0,2×122.368 = 24.700,6; B = 395 + 0,2×2 = 395,4. Queue dùng thêm **168 worker-seconds** nhưng giảm **98.40%** cost tổng hợp nhờ giảm phạt chờ. Đây là đơn vị cost của lab, chưa phải hóa đơn tiền cloud.

CPU có một worker và cần drain lâu; queue có nhiều worker hơn nhưng hoàn tất trace với ít chờ. Không chỉ so riêng worker-seconds để kết luận policy nào tiết kiệm theo hàm mục tiêu đã cho. p95 queue bằng 2 s cũng không có nghĩa mọi task đều đạt SLO: vẫn có một tỷ lệ nhỏ >2 s như bảng.

### 5.5. Kiểm tra rộng hơn và giới hạn kết luận

[Generalisation check](../../results/s2/policy_generalisation.json) chạy **60** tổ hợp: seed 23/47/83/101/211, cold 0,2027/10/20/40 s và capacity 4/8/16 task/s. Cả 60 tổ hợp phục vụ đủ arrivals và queue có cost thấp hơn CPU; tỉ số queue/CPU lớn nhất **0.5839**. Đây là so sánh với CPU ở các seed bổ sung, không phải biết trước đáp án hay reference policy của seed ẩn.

Mười kiểm tra chức năng CP4 còn kiểm target có giới hạn, không sửa Obs đầu vào, queue tăng khi CPU thấp, pending không bị đếm hai lần và scale-down có cooldown. [Tự kiểm S2 gốc](../../results/s2/run_s2_public_check.log) đạt **30/30 điểm script**; riêng sáu case public của queue có tỉ số cost/reference khoảng **1,24 / 0,90 / 1,05 / 0,94 / 1,07 / 0,87**, đều trong ngưỡng 1,25. Chưa biết kết quả seed ẩn; mức gần 1,25 không phải bảo đảm an toàn trên mọi tải.

Chưa chạy `--live`, chưa đo tác động mất worker, network failure hoặc capacity thay đổi theo thời gian. Startup thực tế còn có scheduling/import/khởi động process; mô phỏng chỉ dùng T_cold theo contract của đề. Các kết quả replay không phải SLA của một dịch vụ production.

### 5.6. Kết quả tổng hợp

[results/s2.json](../../results/s2.json) được xuất bằng CLI gốc, gồm matrix, scaling, shard và cả hai policy CPU/queue. Export lược bỏ timeline; raw JSON vẫn giữ timeline đầy đủ. [Dự đoán](predictions.yaml) và toàn bộ raw CP3 được giữ nguyên khi làm CP4. CP5 đã được hoàn thiện trong bước tiếp theo: [DESIGN](../s3/DESIGN.md) và [báo cáo cá nhân](../../report/individual/2A202603713_LeGiaHung.md); các raw S2 ở checkpoint này được giữ nguyên.

## 6. Nguồn và công cụ

- [Python ProcessPoolExecutor](https://docs.python.org/3.12/library/concurrent.futures.html): pickling và thứ tự kết quả.
- [Python multiprocessing](https://docs.python.org/3.12/library/multiprocessing.html): spawn và import main an toàn.
- [Python asyncio tasks](https://docs.python.org/3.12/library/asyncio-task.html): gather/cancellation.
- [Python asyncio Semaphore](https://docs.python.org/3.12/library/asyncio-sync.html): giới hạn số coroutine trong vùng làm việc.
- [Python hashlib](https://docs.python.org/3.12/library/hashlib.html): SHA256 ổn định trên cùng bytes đầu vào.
- Codex hỗ trợ chọn dự đoán ban đầu, sửa code, chạy lệnh, fit, kiểm tra shard/policy và soạn tài liệu. Giữ nguyên số đo JSON do CLI gốc sinh ra; không có fixture hoặc chỉnh tay thời gian. Các diễn giải nguyên nhân có nêu giới hạn bằng chứng, không coi giả thuyết là kết luận profile đã chứng minh.
