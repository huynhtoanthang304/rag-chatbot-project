# Vì sao P95 cao?

**Cả sáu lượt chậm nhất của bản tối ưu đều gọi Qwen3 1.7B hai lần liên tiếp.** Bước xác minh dùng 52,51% và bước sinh dùng 46,25% tổng thời gian của nhóm này. Tính trong hai lượt gọi, riêng phần xử lý prompt chiếm 71,74% thời gian toàn nhóm. Cross-encoder chiếm 0,84%, còn ghi SQLite và trả kết quả chiếm 0,27%. Không thấy thời gian chờ hàng đợi đáng kể trong phép đo tuần tự.

![Dashboard hiển thị sáu lượt chạm P95](dashboard.png)

## Đối chứng 110 câu trên CPU

| Lượt đo | Tổng thời gian | P50 | P95 |
|---|---:|---:|---:|
| Trước tối ưu, lần đầu | 377,22 s | 3,273 s | 11,127 s |
| Sau tối ưu, lần đầu | 295,06 s | 0,152 s | 11,782 s |
| Trước tối ưu, chạy lại có giám sát | 331,84 s | 2,900 s | 9,357 s |
| Sau tối ưu, chạy lại có giám sát | 250,04 s | 0,112 s | 9,368 s |

Các dòng chạy lại gồm thời gian lưu trace. Dashboard hiển thị độ trễ bên trong runtime, tương ứng P95 của hai bản là 9,343 và 9,346 giây. Trung vị chi phí ghi và trả kết quả ở bản tối ưu là 11,53 ms. Tất cả 110 câu có cùng nội dung và ID nguồn qua bốn cấu hình. Cả hai bản đạt 66/74 trên phần có nhãn dẫn chứng. Không có fallback, không trúng cache. Mỗi phiên bản chỉ đo một lần trong mỗi đợt.

**Mức tăng 5,9% ở lần đầu không lặp lại.** Chênh lệch P95 sau khi chạy lại chỉ còn 10,88 ms. Khi giữ nguyên các lượt khác và thay riêng 31 lượt có thể trả trực tiếp bằng thời gian mới, P95 không đổi ở cả hai lần. Những lượt này giúp P50 và thông lượng nhưng nằm dưới ngưỡng P95. Lần đầu chưa có trace chi tiết từng bước. Không đủ căn cứ để quy mức tăng 655 ms khi đó cho một thay đổi cụ thể hoặc cho tải CPU. Cả sáu ID chậm nhất ở mỗi cấu hình lần đầu cũng đi qua hai lượt gọi ở lần chạy lại tương ứng.

| Số lượt gọi Ollama trên một câu sau tối ưu | Số câu | P50 | P95 |
|---|---:|---:|---:|
| 0 | 62 | 0,067 s | 0,145 s |
| 1 | 38 | 3,807 s | 5,360 s |
| 2 | 10 | 9,370 s | 11,027 s |

Ví dụ, câu `blind-7` mất 6,19 giây xác minh và 4,70 giây sinh. Cần ưu tiên thử hợp nhất hai bước chọn dẫn chứng và từ chối trong cùng một lần gọi có đầu ra cấu trúc. Khi thử, phải đo lại tỷ lệ từ chối nhầm và mức đầy đủ dẫn chứng. Bản hiện tại vẫn giữ hai bước để đối chứng.

[Phương pháp và vận hành](METHOD.md) · [So sánh từng câu](paired.csv) · [Kết quả tổng hợp](summary.json) · [Báo cáo giai đoạn 1](../inference/README.md)
