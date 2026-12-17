# Phát hiện câu ngoài phạm vi và cải thiện câu trả lời

**Giữ Qwen3 1.7B cho bản demo chạy CPU.** Mô hình đạt 46/50 trên tập hồi quy và 18/24 trên bộ kiểm tra mới. Qwen3 4B chọn dẫn chứng súc tích hơn nhưng độ trễ trung vị cao gấp 4,5 lần trong lượt đo này.

## Phân biệt câu ngoài phạm vi

| Bộ câu hỏi | Từ chối đúng trước | Từ chối đúng sau | Đúng nguồn trước và sau |
|---|---:|---:|---:|
| Phát triển | 12/17 | 17/17 | 117/133 sau lọc |
| Hồi quy | 2/10 | 10/10 | 36/40 |
| Kiểm tra bổ sung | 1/12 | 6/12 | 12/12 |

Trên 50 câu hồi quy, cả ba mô hình tăng từ 38 lên 46 câu đạt. Toàn bộ 8 câu tăng thêm đến từ việc từ chối đúng. Số yêu cầu cần gọi mô hình giảm từ 48 xuống 40. Bốn lỗi còn lại do truy xuất sai mục. Không từ chối nhầm câu có nguồn trên hai bộ 50 và 24 câu.

**Giới hạn quan trọng.** Đã phân tích lỗi của tập 50 câu để sửa quy tắc, nên tỷ lệ 10/10 có thể đánh giá quá cao khả năng khái quát. Trên [24 câu mới](../../data/scope-check.tsv), Qwen3 1.7B đủ dẫn chứng cho 12/12 câu hợp lệ, nhưng vẫn trả lời 6 câu ngoài phạm vi về vé phim, chuyển tiền quốc tế, học phí, điểm thành viên, thanh toán ở nước ngoài và roaming. Ví dụ, cụm “hóa đơn tiền nước” dẫn tới đúng tài liệu thanh toán nước, nhưng tài liệu không nói về điểm thưởng. Cần kiểm tra xem nguồn có trả lời đúng ý chính của câu hỏi.

## Chất lượng tạo câu trả lời

F1 sau xử lý tính theo từng tập câu dẫn chứng trên 40 câu khi có nguồn đúng. Cột cuối tính cả lỗi truy xuất. Độ dài đo bằng số câu trung bình khi có nguồn đúng.

| Mô hình | F1 cũ → mới | Số câu cũ → mới | F1 gồm lỗi truy xuất |
|---|---:|---:|---:|
| [Llama 3.2 1B](comparison-llama3.2-1b.json) | 49,52% → 57,20% | 4,93 → 4,13 | 45,01% → 51,27% |
| [Qwen3 1.7B](comparison-qwen3-1.7b.json) | 50,28% → 59,32% | 4,98 → 3,90 | 45,34% → 52,32% |
| [Qwen3 4B](comparison-qwen3-4b.json) | 49,69% → 64,62% | 4,95 → 3,53 | 44,51% → 58,04% |

Với Qwen3 1.7B, F1 tăng 9,04 điểm phần trăm (khoảng bootstrap 95% từ 4,77 đến 13,58 điểm). Bản rút gọn trung gian đạt F1 cao hơn ở mức 70,33%, nhưng chỉ 29/40 câu hợp lệ vừa đúng nguồn vừa đủ dẫn chứng. Giữ thêm ngữ cảnh trong cùng đoạn đưa chỉ số này lên 36/40. Chỉ 5/40 câu của 1.7B khớp chính xác toàn bộ tập câu tham chiếu khi có đúng nguồn, nên vẫn còn câu dư.

## Tài nguyên trên CPU

| Mô hình | P50 cũ → mới (s) | P95 cũ → mới (s) | CPU-giây/lượt cũ → mới | RAM đỉnh cũ → mới (GiB) |
|---|---:|---:|---:|---:|
| Llama 3.2 1B | 3,74 → 4,39 | 4,60 → 6,29 | 16,13 → 18,05 | 1,64 → 1,63 |
| Qwen3 1.7B | 2,64 → 2,38 | 3,73 → 3,30 | 14,60 → 13,63 | 1,98 → 1,98 |
| Qwen3 4B | 7,08 → 10,76 | 9,75 → 16,14 | 40,85 → 49,33 | 3,47 → 3,46 |

P50 và P95 dùng cùng 40 yêu cầu được giữ lại, nên mốc cũ khác báo cáo tính trên 48 yêu cầu. Mỗi mô hình chạy lại 45 yêu cầu và 4 lượt bổ sung đúng nguồn. Quy tắc cuối loại thêm 5 yêu cầu và xử lý lại lựa chọn đã lưu, không thay đổi đầu vào mô hình. Bộ bổ sung chạy thêm 18 yêu cầu trên Qwen3 1.7B. Tổng cộng 165 lượt suy luận mới, chưa tính làm nóng. Tải máy có thể khác nhau giữa các lần chạy, nên chưa thể quy thay đổi tốc độ cho bộ lọc.

[Phương pháp và lệnh chạy](METHOD.md) · [So sánh ba cấu hình](comparison.json) · [Kết quả 24 câu](additional/report.json) · [Mốc trước](../heldout/README.md)
