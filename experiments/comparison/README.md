# So sánh Llama 3.2 1B và Qwen3 1.7B

Thử nghiệm cục bộ ngày 14/12/2026, Ollama trên CPU, temperature 0, tắt thinking. Mỗi cấu hình chạy một lượt. Truy xuất BM25 cố định 10 câu có tài liệu, gồm câu có bảng và câu cần hai nguồn. Hai câu ngoài phạm vi trong bộ smoke test không gọi mô hình nên không tính. Tệp JSON chứa câu hỏi, nguồn, đầu ra gốc, kết quả sau lọc, dữ kiện và thời gian. [Tổng hợp](summary.json) tính lại bước kiểm tra từ đầu ra đã lưu.

## Sinh câu trả lời

| Cấu hình | Gốc có đủ chuỗi đích | Trích lại nguồn | Trung vị |
|---|---:|---:|---:|
| Llama · prompt cũ | 8/10 | 7/10 | 4,75 giây |
| Llama · prompt tiếng Việt | 3/10 | 10/10 | 2,10 giây |
| Qwen · prompt tiếng Việt | 9/10 | 8/10 | 3,74 giây |

Cột đầu kiểm tra sự xuất hiện của các chuỗi đã đánh dấu. Ví dụ, viết 10000 thay vì 10.000 có thể bị tính thiếu. Ngược lại, câu trả lời có thể chứa đúng số nhưng gắn sai điều kiện. Một câu của Qwen nêu đúng phí và hạn mức nhưng gắn miễn phí nội bộ vào phần hạn mức. Câu này đã bị bộ lọc loại. Bộ lọc cũ và mới khác nhau nên chỉ so sánh riêng tác động mô hình trên hai dòng cùng prompt tiếng Việt.

## Chọn dẫn chứng

| Mô hình | Chọn đủ chuỗi trước xử lý | Hệ thống chỉnh lựa chọn | Đủ chuỗi sau xử lý | Trung vị |
|---|---:|---:|---:|---:|
| Llama | 10/10 | 2/10 | 10/10 | 2,87 giây |
| Qwen | 8/10 | 7/10 | 10/10 | 1,46 giây |

Mô hình chọn ID câu. Python giữ nguyên thứ tự, bổ sung điều kiện bị bỏ sót, khôi phục đoạn bị thiếu và đối chiếu tên dòng bảng. Llama thường chọn gần hết nguồn. Qwen trả ID nhanh hơn trong lần chạy này nhưng cần chỉnh nhiều hơn. Các tệp select lưu trường final ở thời điểm chạy, trước khi cải tiến đối chiếu “mã QR” với “mã”. Lệnh summarize áp dụng lại quy tắc hiện tại lên raw.

## Kiểm tra mô hình chấm

12 mẫu tổng hợp có nhãn định trước, gồm 3 chủ đề, mỗi chủ đề có 4 tổ hợp đúng/sai về bám nguồn và liên quan. Cả hai nhãn phải đúng mới được tính.

| Mô hình | Đúng cả hai nhãn | Sau quy tắc bổ trợ |
|---|---:|---:|
| Llama · cũ | 3/12 | 7/12 |
| Llama · tiếng Việt | 5/12 | 9/12 |
| Qwen · tiếng Việt | 4/12 | 9/12 |

Các quy tắc đối chiếu số và đơn vị, kiểm tra câu trích nguyên văn và loại thông tin được hỏi. Đây là tập phát triển đã dùng để chỉnh quy tắc. Cần tập mới có người đánh giá trước khi sử dụng điểm judge để ra quyết định. Sai lệch về thứ tự hành động vẫn có thể lọt qua.

Thời gian đo từ lúc gửi yêu cầu đến khi nhận kết quả Ollama, không bao gồm truy xuất. Một số lượt sinh và chấm dùng chung tài nguyên đồng thời. Chênh lệch tốc độ chỉ mang tính tham khảo.

## Chạy lại từ thư mục dự án

Dùng Ollama có cả hai mô hình trên cổng đã đặt. Tệp kết quả cùng tên sẽ được ghi lại.

```powershell
$env:FINMATE_OLLAMA_PORT = "11436"
python -m evaluation.comparison llama3.2:1b --baseline
python -m evaluation.comparison llama3.2:1b --baseline --judge
foreach ($model in 'llama3.2:1b','qwen3:1.7b') {
    python -m evaluation.comparison $model
    python -m evaluation.comparison $model --select
    python -m evaluation.comparison $model --judge
}
python -m evaluation.summarize
```
