# S2 · FINDINGS — phần CP3

**Nguồn tác giả:** Codex soạn tài liệu và dự đoán ban đầu theo yêu cầu trực tiếp của học viên, từ phép đo trên máy local của LeGiaHung. Đây là nội dung AI hỗ trợ, cần học viên kiểm chứng và giải thích; `RULES.md` yêu cầu dự đoán/phân tích của học viên. Tài liệu này không xác nhận điều kiện tác giả hoặc điểm TA. CP4 chưa nằm trong phạm vi thực hiện hiện tại.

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

## 5. Phạm vi CP4 còn lại

Chưa thực hiện shard, autoscale CPU/queue hoặc so sánh policy A/B trong yêu cầu CP3 này. Chưa export `results/s2.json` tổng hợp để tránh nhận bản CP3 là toàn bộ S2. Phần so sánh policy của FINDINGS sẽ bổ sung sau các phép đo CP4; giữ nguyên dự đoán matrix khi tiếp tục.

## 6. Nguồn và công cụ

- [Python ProcessPoolExecutor](https://docs.python.org/3.12/library/concurrent.futures.html): pickling và thứ tự kết quả.
- [Python multiprocessing](https://docs.python.org/3.12/library/multiprocessing.html): spawn và import main an toàn.
- [Python asyncio tasks](https://docs.python.org/3.12/library/asyncio-task.html): gather/cancellation.
- [Python asyncio Semaphore](https://docs.python.org/3.12/library/asyncio-sync.html): giới hạn số coroutine trong vùng làm việc.
- Codex hỗ trợ chọn dự đoán ban đầu, sửa code, chạy lệnh, fit và soạn tài liệu. Giữ nguyên số đo JSON do CLI gốc sinh ra; không có fixture hoặc chỉnh tay thời gian. Các diễn giải nguyên nhân có nêu giới hạn bằng chứng, không coi giả thuyết là kết luận profile đã chứng minh.
