# Khai báo nguồn số liệu và phạm vi công cụ hỗ trợ

Nội dung được Codex soạn theo yêu cầu của LeGiaHung từ hồ sơ thực thi. Đây là bản
khai báo đã viết đầy đủ về nguồn và công cụ, không phải chữ ký của học viên hoặc
quyết định chấp thuận của TA.

## Thông tin hồ sơ

Học viên **LeGiaHung**, MSSV **2A202603713**, lớp **L3A**, email
**legiahung2908@gmail.com**. Ngày học Day17 **01/12/2026** do học viên cung cấp.
Repo cá nhân độc lập và công khai; học viên đã cho phép công bố CP1–CP5 cùng MSSV
và email. Mốc kỹ thuật đã duyệt là b68b263; các bổ sung sau đó hoàn thiện hồ sơ.

## Nguồn công việc và số liệu

| Thành phần | Nguồn thực tế và cách thực hiện |
|---|---|
| Định danh, lớp, email, ngày học và lựa chọn chạy local | Học viên cung cấp hoặc xác nhận trong trao đổi |
| Môi trường và phép đo S1 | Codex thiết lập và thực thi lệnh của đề trên GPU local RTX 3050 Ti của học viên; số đo do chương trình sinh ra |
| Dự đoán CP3 | Codex đề xuất theo yêu cầu, ghi rõ tác giả và commit ef7f6d2 trước matrix; không đổi nội dung sau khi đo |
| Code thực hành và S2 | Codex sửa các file được phép, chạy spawn/matrix/scaling/shard và mô phỏng; giữ benchmark và policy CPU tham chiếu |
| Ứng dụng CP5 | Codex viết prototype HTTP hai tầng, chạy CUDA với checkpoint S1, đo đường HTTP và các mức tải gửi đều |
| Phân tích, thiết kế, báo cáo và tài liệu vấn đáp | Codex soạn từ raw JSON và các giả định được đánh dấu; không nhận đây là phần học viên tự viết |
| Công bố GitHub | Thực hiện sau khi học viên cho phép công khai, có biên nhận và đối chiếu Git tree |

Nguồn số liệu chính là [S1 export](../results/s1.json), [S2 export](../results/s2.json),
[API benchmark](../results/s3/app_benchmark.json) và
[stream benchmark](../results/s3/app_stream_benchmark.json). Không dùng fixture thay
cho GPU thật. Không sửa giá trị, dấu thời gian hoặc dấu vết nguồn trong raw kết quả.
Lượt fused SGD chứa NaN được lưu nguyên để đối chiếu và bị loại khỏi phương án chọn.

Các kiểm tra tự động đối chiếu hash FROZEN, code snapshot theo tag, tính hữu hạn,
agreement, loss guard, timing và nguồn export. Đây là kiểm tra thực thi do công cụ
thực hiện, không phải xác nhận học viên đã tự kiểm tra hoặc đã trả lời vấn đáp.

## Phân biệt số đo và giả định

Các giá trị 7.287,02 ảnh/s của S1, khoảng 750 request/s của app, accuracy 37,55%,
thời gian spawn/scaling và các kết quả replay là đầu ra chương trình. Các giá trị
500 RPS peak, SLO 500 ms, hệ số dự phòng capacity, cold budget 45 s và giá GPU-hour
0,11 USD là giả định thiết kế hoặc phép tính dẫn xuất; không phải báo giá, số đo
cluster hay cam kết SLA. Nguồn và công thức nằm trong [DESIGN](s3/DESIGN.md).

## Kết luận kiểm tra và trạng thái

Phần tự kiểm hiện có **67/67 điểm script ước tính**, **19/19 kiểm tra S3**,
**14/14 status**; điểm chính thức, seed ẩn và 33 điểm TA chưa có kết quả. Model
37,55% accuracy chỉ phục vụ demo học tập có con người xác nhận, không tự chấm điểm.

[RULES.md](../RULES.md) yêu cầu phần bài nộp phản ánh công việc học viên tự làm và
tự giải thích được, đồng thời giới hạn phạm vi dùng AI. Mức hỗ trợ thực tế được
liệt kê ở trên để người chấm đánh giá trực tiếp; việc khai nguồn không tự thay thế
yêu cầu tác giả hoặc sự chấp thuận của TA.

| Việc | Trạng thái có căn cứ trong hồ sơ |
|---|---|
| Văn bản kỹ thuật, phân tích, thiết kế và khai báo công cụ | Đã soạn và có liên kết bằng chứng |
| Công bố repo và mốc CP1–CP5 được duyệt | Đã thực hiện; xem [biên nhận](../results/publication.json) |
| Giải thích các con số để chuẩn bị vấn đáp | Đã soạn trong [VIVA_GUIDE](VIVA_GUIDE.md); không phải biên bản đã vấn đáp |
| TA chấp thuận tác giả hoặc chấm 33 điểm | Chưa có thông tin/kết quả được cung cấp |
| Học viên thực sự tham gia và đạt vấn đáp | Chưa có biên bản hoặc kết quả được cung cấp |
| Nộp LMS | Chưa có biên nhận nộp LMS trong hồ sơ; repo công khai không tự chứng minh đã nộp |
