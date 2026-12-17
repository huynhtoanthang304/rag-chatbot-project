# So sánh ba mô hình cho RAG Chatbot tiếng Việt

**Giữ Qwen3 1.7B cho bản demo chạy CPU.** Qwen3 4B chọn dẫn chứng tốt nhất khi được cung cấp đúng nguồn. Tuy nhiên, sau khi ứng dụng tự bổ sung câu, cả ba cấu hình đều đạt 38/50 trên luồng truy xuất thực tế. Độ trễ trung vị của 4B cao gấp 2,78 lần 1.7B và RAM đỉnh tăng 1,49 GiB.

## Dữ liệu và kết quả toàn hệ thống

Trong 200 câu tiếng Việt tự soạn cho FinMate, 150 câu dùng để phát triển và [50 câu dành riêng cho kiểm thử](../../data/test.tsv). Các câu hỏi và mục chứa đáp án được tách giữa hai tập. Các mục có thể thuộc cùng tài liệu cha. Bộ test chưa được người đánh giá độc lập thẩm định.

Trên [tập phát triển](dev.json), BM25 đạt Recall@1 là 88,72% và Recall@5 là 100% trên 133 câu có nguồn. Trên tập test, cả ba mô hình dùng cùng [kết quả truy xuất đã lưu](split.json).

| Tiêu chí trên tập test | Kết quả của từng mô hình |
|---|---:|
| Đúng mục nguồn và đủ câu dẫn chứng sau xử lý | 36/40 |
| Từ chối đúng câu ngoài phạm vi | 2/10 |
| Tổng số câu đạt | 38/50 |

Trong 12 câu trượt, 8 câu ngoài phạm vi vẫn được trả lời và 4 câu có nguồn bị truy xuất sai. Tiêu chí này cho phép câu thừa. Điểm bằng nhau vẫn có thể đi kèm khác biệt về độ súc tích.

## Chọn dẫn chứng khi có đúng nguồn

Với 4 câu truy xuất sai, chạy thêm mỗi mô hình trên nguồn tham chiếu để tách lỗi tìm kiếm khỏi lỗi chọn câu. F1 là trung bình trên 40 câu có đáp án, giảm khi chọn thiếu hoặc thừa câu. Cột “Khớp hoàn toàn” yêu cầu chọn đúng tập câu trước xử lý.

| Mô hình | Precision | Recall | F1 ban đầu | Khớp hoàn toàn | F1 sau xử lý |
|---|---:|---:|---:|---:|---:|
| Llama 3.2 1B | 28,69% | 59,17% | 35,72% | 3/40 | 49,52% |
| Qwen3 1.7B | 48,70% | 82,50% | 57,91% | 8/40 | 50,28% |
| Qwen3 4B | 73,28% | 87,08% | 71,26% | 14/40 | 49,69% |

Qwen3 4B tăng 13,35 điểm phần trăm F1 ban đầu so với 1.7B (khoảng tin cậy 95% từ 3,92 đến 23,39 điểm) và 35,54 điểm so với Llama (21,02 đến 49,43 điểm). Ước lượng dùng bootstrap ghép cặp theo 20 mục tài liệu. Phép đo chỉ đánh giá chọn câu theo nhãn, chưa đánh giá văn phong sinh tự do hay năng lực LLM-as-a-Judge.

Ví dụ, ở câu số 6 “Cùng mã hoàn xuất hiện cả ở lịch sử lẫn thông báo, phải cộng các dòng hoàn thế nào?”, chỉ Qwen3 4B chọn đúng toàn bộ tập câu và không lấy thừa. Sau khi ứng dụng bổ sung nội dung, F1 của 4B giảm từ 1 xuống 0,57. Xem [điểm từng câu](scores.csv).

## Độ trễ và tài nguyên

Máy Windows có 6 lõi vật lý, 12 luồng và 15,90 GiB RAM. Chạy lần lượt từng mô hình trên CPU với cửa sổ ngữ cảnh 4.096 token. Ollama báo 0 GiB VRAM cho cả ba.

| Mô hình | Lượng tử hóa | P50 | P95 | CPU-giây/lượt | RAM đỉnh | Token sinh/giây |
|---|---|---:|---:|---:|---:|---:|
| [Llama 3.2 1B](llama3.2-1b.json) | Q8_0 | 3,70 s | 4,63 s | 16,06 | 1,64 GiB | 21,66 |
| [Qwen3 1.7B](qwen3-1.7b.json) | Q4_K_M | 2,63 s | 3,94 s | 14,63 | 1,98 GiB | 24,70 |
| [Qwen3 4B](qwen3-4b.json) | Q4_K_M | 7,30 s | 9,89 s | 41,93 | 3,47 GiB | 11,33 |

Mỗi mô hình có 48 lượt gọi Ollama trên luồng thực tế và 4 lượt bổ sung, tổng cộng 156 lượt cho ba mô hình. Hai câu bị từ chối trước khi gọi mô hình. P50, P95 và CPU chỉ tính 48 lượt sau làm nóng, loại thời gian tải và các bước khác của ứng dụng. RAM đỉnh là tổng RSS của Ollama và tiến trình con, gồm cả lượt bổ sung. Kết quả phản ánh một lần chạy trên máy này với các mức lượng tử hóa khác nhau.

## Hướng cải thiện

Ưu tiên hiệu chỉnh ngưỡng từ chối trên tập phát triển, sau đó thử bổ sung có chọn lọc các điều kiện bắt buộc thay vì trả cả đoạn. Theo dõi đồng thời số câu bị từ chối nhầm, độ đầy đủ và F1 sau xử lý. Dùng một tập mới để xác nhận nếu các ví dụ lỗi ở đây được dùng để sửa hệ thống.

[Phương pháp và lệnh tái lập](METHOD.md) · [Kết quả tổng hợp](summary.json)
