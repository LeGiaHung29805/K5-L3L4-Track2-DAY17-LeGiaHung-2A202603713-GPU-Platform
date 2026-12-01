# Nguồn số liệu và công cụ sử dụng

## Thông tin hồ sơ

- Họ tên: **LeGiaHung**.
- MSSV: **2A202603713**; lớp **L3A**.
- Email: **legiahung2908@gmail.com**.
- Ngày học Day17: **01/12/2026**.
- Môi trường đo: GPU local RTX 3050 Ti Laptop, Windows, Python 3.12.10.
- Mốc CP1–CP5 đã công bố: **b68b263**; các commit sau hoàn thiện hồ sơ.

## Công cụ và phạm vi thực hiện

**Công cụ AI: Codex.** Phạm vi sử dụng gồm thiết lập môi trường, viết/sửa mã,
đề xuất dự đoán ban đầu, thực thi lệnh đo, tính toán và biên soạn phân tích,
thiết kế, báo cáo cùng tài liệu vấn đáp. Đây là mức hỗ trợ thực tế; không chỉ
là tra cứu khái niệm hoặc chỉnh chính tả.

| Thành phần | Nguồn và cách thực hiện |
|---|---|
| Định danh, lớp, email, ngày học, lựa chọn chạy local và cho phép công bố | Thông tin đã xác nhận trong trao đổi |
| S1 | Lệnh gốc của đề được thực thi bằng Codex trên GPU local; số đo do chương trình sinh ra |
| Dự đoán CP3 | Đề xuất ban đầu bằng Codex, ghi rõ trong YAML và commit ef7f6d2 trước matrix; không đổi sau khi đo |
| Code và phép chạy S2 | Mã sửa trong phạm vi cho phép; spawn/matrix/scaling/shard/replay được thực thi bằng công cụ, giữ benchmark và policy CPU tham chiếu |
| Ứng dụng CP5 | Prototype HTTP hai tầng được viết và chạy bằng Codex, dùng checkpoint S1; có benchmark CUDA/HTTP thật |
| Phân tích, thiết kế và báo cáo | Nội dung biên soạn bằng Codex từ raw JSON và giả định đã đánh dấu; không phải phần tự viết độc lập |
| Bonus local | Wrapper YOLOX/ONNX, Gloo,3.14t, phép chạy và phân tích được thực hiện bằng Codex; raw sinh bởi chương trình trên máy local. Driver có log lịch sử18/04/2025 và lượt cài bổ sung bằng công cụ/Administrator, log Windows device-install SUCCESS; lỗi hậu kỳ NVIDIA không bị xóa |
| Công bố GitHub | Thực hiện sau xác nhận công bố MSSV/email; có biên nhận và đối chiếu Git tree |

## Bằng chứng và kiểm tra

Nguồn chính: [S1 export](../results/s1.json), [S2 export](../results/s2.json),
[API benchmark](../results/s3/app_benchmark.json) và
[stream benchmark](../results/s3/app_stream_benchmark.json). Không dùng fixture
thay cho GPU thật. Giá trị, thời gian và dấu vết nguồn trong raw kết quả được giữ
nguyên. Bonus có [bộ bằng chứng riêng](bonus/README.md), giữ cả lỗi ONNX ban đầu và snapshot theo hash. Lượt fused SGD có NaN được lưu nguyên và loại khỏi phương án chọn.

Các kiểm tra tự động đối chiếu hash FROZEN, snapshot code theo tag, finite,
agreement, loss guard, timing và nguồn export. Kiểm tra tự động không đồng nghĩa
đã có kết quả vấn đáp hoặc xác nhận tự kiểm chứng độc lập.

## Số đo và giả định

Throughput S1 7.287,02 ảnh/s, API khoảng 750 request/s, accuracy 37,55%,
spawn/scaling và replay là kết quả chương trình. Peak 500 RPS, SLO 500 ms,
hệ số giảm dự phòng capacity, cold budget 45 s và giá 0,11 USD/GPU-hour là giả
định thiết kế hoặc phép tính dẫn xuất, không phải báo giá hay SLA đã nghiệm thu.
Nguồn và công thức nằm trong [DESIGN](s3/DESIGN.md).

## Điều kiện tác giả và trạng thái đánh giá

[RULES.md](../RULES.md) yêu cầu nội dung nộp phản ánh phần tự làm, tự giải thích
và giới hạn phạm vi dùng AI. Phạm vi công cụ đã khai đầy đủ ở trên; việc khai
nguồn không tự thay thế điều kiện tác giả hoặc quyết định chấm.

| Việc | Trạng thái có căn cứ |
|---|---|
| Văn bản kỹ thuật, phân tích, thiết kế và khai báo công cụ | Đã soạn, có nguồn và liên kết bằng chứng |
| Công bố mốc CP1–CP5 | Đã thực hiện; xem [biên nhận](../results/publication.json) |
| Chuẩn bị nội dung vấn đáp | Đã có [VIVA_GUIDE](VIVA_GUIDE.md); không phải biên bản đã vấn đáp |
| Điểm script công khai | 67/67 ước tính; ngưỡng GPU chưa hiệu chuẩn |
| Điểm J, seed ẩn và điều kiện tác giả | Chưa có kết quả đánh giá được cung cấp |
| Nộp LMS | Chưa có biên nhận trong hồ sơ; repo public không tự chứng minh đã nộp |

## Bổ sung xác minh cài đặt

[Hồ sơ cài đặt](bonus/INSTALLATION.md) bổ sung phép đọc CIM/registry, xác minh ký
số driver, đối chiếu DLL với RECORD trong wheel và kiểm CUDA API trực tiếp.
Chuẩn bị bộ cài NVIDIA cùng phiên bản và 7zr chính thức thực hiện trong data/.
Lượt cài driver mới chỉ được xác nhận theo receipt và audit thực tế; quyền
Administrator/UAC phải do Windows cấp, không được suy ra từ yêu cầu trong chat.
