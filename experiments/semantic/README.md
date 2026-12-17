# Kiểm tra khả năng trả lời và đánh giá bằng LLM

Trên 110 câu tiếng Việt tự soạn, hệ thống từ chối đúng **33/40** câu ngoài phạm vi, tăng từ **18/40**. Một trong 70 câu hợp lệ bị chặn nhầm. Judge mới chấm đúng cả hai nhãn ở **20/24** trường hợp, tăng từ **16/24**. Chỉ nên bật xác minh ngữ nghĩa khi chấp nhận thêm độ trễ để giảm trả lời thiếu căn cứ.

## Trước khi sinh câu trả lời

| Bộ câu hỏi | Từ chối đúng cũ → mới | Chặn nhầm cũ → mới | Đạt toàn hệ thống cũ → mới |
|---|---:|---:|---:|
| [50 câu hồi quy](final_test.json) | 10/10 → 10/10 | 0 → 1 | 46 → 45, cả ba model |
| [24 câu bổ sung](final_extra.json) | 6/12 → 9/12 | 0 → 0 | 18 → 21, Qwen3 1.7B |
| [20 câu kiểm tra](final_fresh.json) | 2/10 → 8/10 | 0 → 0 | Chỉ đo phân loại |
| [16 câu sau khi chốt quy tắc](final_blind.json) | 0/8 → 6/8 | 0 → 0 | Chỉ đo phân loại |

Kết quả phân loại đúng tăng từ 88/110 lên 102/110. Bộ 16 câu là phép kiểm tra mới nhất. Ba bộ trước đã được xem khi phân tích lỗi. Trên hai bộ có nhãn dẫn chứng, tổng số câu đạt của Qwen3 1.7B tăng từ 64 lên 66 trong 74 câu. Đã chạy lại truy xuất và xác minh, rồi chấm lại kết quả sinh đã lưu khi đầu vào giữ nguyên.

Trong [thử nghiệm trung gian](summary.json), việc yêu cầu Qwen3 1.7B chọn câu hỗ trợ khi độ liên quan thấp hoặc có từ lạ chỉ giúp từ chối thêm 2 câu trên 94 câu đầu. [Bản cuối](final_summary.json) kết hợp điểm cross-encoder với dấu hiệu thiếu thuật ngữ và quy tắc về chữ viết tắt. Do đó không thể quy toàn bộ mức tăng cho mô hình ngữ nghĩa.

Một câu không dấu hỏi việc mở lại màn hình xác minh có đặt lại bộ đếm OTP hay không bị chặn do điểm −4,48 và từ lạ “thoat”. Hai lỗi còn lại trong bộ 16 câu là phí chuyển tiền tới sàn bán hàng và dùng hộ chiếu thay căn cước. Tài liệu có liên quan nhưng không trả lời được điều kiện cụ thể.

### Chi phí

Số lượt cần sinh giảm từ 92 xuống 76, kèm 13 lượt gọi xác minh. Với cấu hình mỗi câu được chấp nhận gọi một model sinh, tổng số lượt LLM dự kiến giảm từ 92 xuống 89. Trung vị thời gian truy xuất và kiểm tra của 79 lượt chỉ dùng cross-encoder sau lọc là 90 ms. Với 13 lượt phải hỏi thêm Qwen, trung vị là 5,35 giây. Các con số này chưa tính sinh câu trả lời. Judge chạy ngoại tuyến.

## Sau khi sinh câu trả lời

So sánh hai phiên bản Judge dùng cùng Qwen3 1.7B trên 12 ca cũ và 12 ca bổ sung. Có 6 câu đúng cả hai tiêu chí và 18 câu có ít nhất một tiêu chí sai.

| Chỉ số | Cũ | Mới |
|---|---:|---:|
| Chấm đúng tính có căn cứ | 20/24 | 21/24 |
| Chấm đúng mức độ liên quan | 20/24 | 22/24 |
| Đúng cả hai nhãn | 16/24 | 20/24 |
| Chấp nhận nhầm câu sai | 4/18 | 2/18 |
| Loại nhầm câu đúng | 0/6 | 0/6 |
| Trung vị mỗi lượt | 5,12 s | 5,09 s |

Judge mới phân biệt tốt hơn trường hợp đảo thứ tự tra soát và hoàn tiền. Tuy nhiên, khi hỏi số tiền nạp tối thiểu, Judge vẫn cho qua câu chỉ nói về miễn phí và câu lạc đề về mua cổ phiếu. Trên riêng 12 ca bổ sung, chấm đúng tính có căn cứ giảm từ 11 xuống 10. Cần kiểm tra thủ công trước khi dùng Judge để duyệt câu trả lời.

Hệ thống đánh dấu 16 ca tự động. [Danh sách cần duyệt](review_queue.json) gồm 18 ca vì bổ sung hai ca sai so với nhãn chuẩn nhưng không có cảnh báo. Trường đánh giá của con người còn trống. Độ đầy đủ và trích dẫn mới chỉ là dữ liệu hỗ trợ kiểm tra.

[Chi tiết từng lượt Judge](judge.json) · [Tổng hợp Judge](judge_summary.json) · [Phương pháp và cách chạy lại](METHOD.md) · [Mốc trước](../scope_v2/README.md)
