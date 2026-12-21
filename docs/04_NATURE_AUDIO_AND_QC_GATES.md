# 04 — Quy luật Âm thanh Môi trường & Cổng Kiểm duyệt QC (Audio & QC Gates)

---

## 1. Quy luật Âm thanh Môi trường Thuần túy (`filmic_dot_matrix.audio`)

Đối với video relaxing loop thiên nhiên, **âm thanh môi trường tự nhiên thuần túy hiệu quả hơn hẳn nhạc nền synth**:

- **CẤM**:
  - Nhạc nền synth / chord pad kéo dài gây mệt tai hoặc lấn không khí thiên nhiên.
  - Chuông kim loại / celesta nhân tạo nếu không được yêu cầu.
  - Hiệu ứng gõ/plop có xung công kích quá nhanh (`< 15 ms`) — nghe như tiếng **"cạch cạch"** cực kỳ khó chịu khi lặp lại!
  - Nén âm lượng nền quá to (biến gió nhẹ thành tiếng bão/đường cao tốc, biến sóng hồ thành sóng biển gầm).
- **CHUẨN ÂM THANH TỰ NHIÊN (`NatureAudioEngine`)**:
  - **Khớp vòng lặp tuyệt đối 100%**: mọi nền nhiễu gió/nước được lọc bằng FFT tuần hoàn (`periodic_band_noise`) và điều biến bằng bội số nguyên của `tau = 2*pi*t/DURATION`.
  - **Mặt hồ rì rào**: kết hợp thân nước trầm êm (`110–650 Hz`, biên độ nhỏ `~0.022`) + tiếng nước vỗ sỏi dịu (`750–3200 Hz`, chỉ nâng nhẹ ở đỉnh sóng lệch pha trái/phải); dịu dần về 0 khi hồ đóng băng mùa đông.
  - **Gió & lá xào xạc**: gió thoáng êm (`160–610 Hz`, dốc hồng `slope=0.90`) + lá xào xạc (`1100–3500 Hz`) đồng bộ pha với nhịp cành cây đung đưa (`5` chu kỳ/24s); rõ hơn nhẹ ở mùa Thu (lá khô), êm và lạnh ở mùa Đông.
  - **Tiếng chim rừng xa (Xuân/Hè)**: nhiều mẫu hót tự nhiên (robin, warbler, finch) có đường luyến mềm và độ vang không gian mặt hồ (2 tiếng vọng trễ nhẹ `95ms` và `210ms` đảo kênh stereo) — tuyệt đối không phát khô như tiếng bíp điện tử.
  - **Cá nhảy khẽ**: tiếng xao nước dải `550–2600 Hz` với thời gian tăng âm mượt **`45 ms`** (triệt tiêu hoàn toàn tiếng "cạch/bụp").
  - **Master dịu tai**: lọc thông thấp mềm ở `5400 Hz` + giới hạn êm (`ceiling = 0.42`) để nghe bằng tai nghe cả tiếng vẫn thư thái.
- **Mẹo tốc độ**: Khi chỉ sửa âm thanh, dùng `VideoExporter.remux_audio()` (`ffmpeg -c:v copy`) — thay âm thanh trong **2 giây** mà không phải render lại 720 frame!

---

## 2. Quy trình Cổng Kiểm duyệt Bắt buộc (Mandatory QC Gates)

Không bao giờ render thẳng 720 frame (3–5 phút) trước khi qua đủ 3 cổng:

1. **Cổng 1 — Still-First Gate (Chốt 1 ảnh tĩnh trước)**:
   - Duyệt 1 ảnh tĩnh duy nhất về bố cục, tỉ lệ, ánh sáng, màu sắc, quang học dot-matrix.
2. **Cổng 2 — Keyframe Contact Sheet (`--keyframes`, ~2 giây)**:
   - Xuất bảng 2×2 kiểm tra cả 4 mùa + các mốc giao mùa (vd: `06.00s`, `12.00s`, `18.10s`, `19.05s`) và **bắt buộc mở xem trực tiếp bằng mắt** trước khi chạy full render.
3. **Cổng 3 — Full MP4 Inspection & Disk Hygiene**:
   - Kiểm tra `ffprobe` (đúng độ phân giải, `30 fps`, đúng thời lượng, đúng stereo AAC `44.1 kHz`).
   - Xem và nghe trực tiếp file `.mp4` thành phẩm từ giây đầu đến giây cuối.
   - Xóa sạch toàn bộ file tạm (`.wav`, ảnh QC diagnostic) sau khi xuất xong.

---

## 3. Danh sách Đen Các Lỗi Cấm Lặp Lại (Anti-Patterns Blacklist)

- [ ] Tự nặn toàn bộ bối cảnh bằng hình học toán học (SDF/tam giác/hình nón) → nhìn như clip-art trẻ con.
- [ ] Dùng `cv2.remap` bóp lồi/lõm ảnh nền → biến dạng kiểu thạch cao su.
- [ ] Vẽ cành liễu/nhành lá lơ lửng giữa trời không neo vào cành gỗ nhìn thấy được.
- [ ] Để cỏ bờ đứng cứng đơ trong khi cây cối đang rung theo gió.
- [ ] Dùng hình hộp chữ nhật loại trừ nước quanh vật thể chuyển động (vịt, đèn lồng) → lộ khung vuông di chuyển.
- [ ] Chuyển mùa bằng cách fade mờ toàn khung hình (`A*(1-w) + B*w`) thay vì chuyển từng điểm ảnh.
- [ ] Vẽ hàng trăm gạch ngang làm sóng nước, hoặc dùng `sin(row)` làm vệt nắng xếp tầng đều như "buồng chuối".
- [ ] Để đốm lấp lánh chạy dọc từ trên xuống (nhìn như mưa) hoặc vẽ dấu `+` chữ thập to như con trỏ.
- [ ] Rải quá nhiều chấm trắng lấp lánh khắp mặt hồ (`600+` chấm) làm rối mắt và chìm mất lá thu / tuyết rơi.
- [ ] Vẽ hoa bay / lá rơi / tuyết rơi trước bước phủ mặt băng `dot_ice_rgb` → tuyết trên mặt hồ bị xóa sạch.
- [ ] Xoay con lắc sai dấu góc OpenCV (làm đèn nghiêng ngược chiều dây treo) hoặc để bóng phản chiếu đèn tiền cảnh dính sát ngay dưới đáy đèn.
- [ ] Mở rộng 16:9 bằng cách ghép gương trực tiếp → tạo hòn đảo đối xứng giữa màn hình và nhân đôi vệt nắng sai trục mặt trời.
- [ ] Dùng âm thanh nền synth quá ồn hoặc hiệu ứng nước có tiếng click "cạch cạch".
- [ ] Quên dọn file tạm `.wav` và ảnh test sau khi hoàn tất.
