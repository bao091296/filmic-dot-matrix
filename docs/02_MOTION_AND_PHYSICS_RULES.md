# 02 — Quy luật Chuyển động & Vật lý (Motion & Physics Rules)

> Điểm ăn tiền tạo cảm giác thư giãn sâu của video relaxing loop không phải là hiệu ứng ầm ĩ, mà là **chuyển động nhỏ, êm, có vật lý thật, tuần hoàn trọn vẹn trong khung hình, và đổi màu/trạng thái ở đúng cấp độ từng điểm ảnh**.

---

## 1. Điều cấm số 1: 0% `cv2.remap` (CẤM bóp lồi/lõm ảnh tĩnh!)

- **Tuyệt đối KHÔNG dùng `cv2.remap` / displacement warp để uốn éo ảnh nền** (bầu trời, cành cây, cỏ bờ, mặt hồ). Làm vậy sẽ gây hiệu ứng "thạch/cao su lồi lõm" làm méo đường chân trời và khiến người xem cảm thấy cực kỳ giả tạo.
- **Giải pháp chuẩn**:
  - Giữ bầu trời & mặt nền tĩnh 100% cứng vững.
  - **Vẽ lại tươi mới ở mọi khung hình (fresh rasterization)** toàn bộ vật thể mềm:
    - 4–5 cành gỗ cong queo chính (`cubic Bezier + crook + wind flex`).
    - 50–74 nhành lá rủ (`fronds`) **neo gốc trực tiếp lên tọa độ thật của cành gỗ (`eval_bough_pt`)** để không bao giờ có nhành lá lơ lửng giữa trời không có bối cảnh!
    - 106–180 ngọn cỏ bờ hồ uốn lượn theo gió + sóng pha lệch tự nhiên theo vị trí `x` và độ cứng riêng của từng ngọn cỏ.

---

## 2. Quy luật Dao động Điều hòa Trong Khung hình (In-Frame Harmonic Motion)

- Mọi chuyển động lặp tuần hoàn dùng bội số nguyên của `tau = 2 * pi * t / DURATION` để đảm bảo **vòng lặp 00:00 ↔ 24:00 khớp tuyệt đối 100% không giật khung**.
- **Con lắc cứng 1 trục xoay (Single-Pivot Rigid Pendulum — đèn lồng, xích đu, quả châu)**:
  - Dây treo, quai đèn và thân đèn phải luôn thẳng hàng (collinear), xoay cứng quanh **đúng 1 điểm móc treo trên cành `(hx, hy)`** đang nhún nhẹ theo gió.
  - **Công thức dấu góc xoay chuẩn trong hệ tọa độ ảnh Y hướng xuống (Y-down)**:
    - Khi `theta > 0` (đèn văng sang **PHẢI**):
      ```python
      x_new = hx + dx * cos(theta) + dy * sin(theta)
      y_new = hy - dx * sin(theta) + dy * cos(theta)
      ```
    - Trong OpenCV: `cv2.getRotationMatrix2D(center, +math.degrees(theta), 1.0)` xoay ngược chiều kim đồng hồ trong ảnh Y-down, khớp chính xác `(0, +1) -> (+sin(theta), +cos(theta))` = sang PHẢI! (Dùng dấu `-degrees(theta)` sẽ làm đèn nghiêng ngược chiều cực kỳ phản vật lý!).

---

## 3. Quy luật Mặt nước & Phản chiếu Nắng Lóng lánh (Reference Optical Recipe)

Học trực tiếp từ cận cảnh mặt nước chuẩn của ảnh mẫu:

1. **Sóng mặt hồ = Mảng màu & độ bão hòa FBM tỉ lệ 5:1 (KHÔNG kẻ hàng trăm gạch ngang!)**:
   - Dùng 2 lớp nhiễu FBM dị hướng tỉ lệ ngang/dọc **5:1** (`aniso_x ≈ 4.8`) trôi ngược chiều thật êm trên mặt nước để tạo các mảng nước xanh đậm / xanh ngọc sáng đan xen tự nhiên.
   - **CẤM** đẩy sóng chạy từ trong bờ ra ngoài khơi; **CẤM** vẽ hàng trăm vạch kẻ ngang dày đặc vô nghĩa.
2. **Phản chiếu nắng mặt trời = Đảo sóng trắng tinh vỡ mảnh (KHÔNG xếp tầng như "buồng chuối", KHÔNG bệt mảng trắng!)**:
   - **CẤM** dùng `sin(row * k)` làm vệt nắng xếp tầng đều tăm tắp.
   - Kết hợp 2 trường FBM dị hướng 5:1 (`fbm_sun_a` + `fbm_sun_b` tần số cao làm `crest_break`) để tách dải nắng thành **nhiều đảo sóng trắng tinh (`1.0, 1.0, 1.0`) vỡ mảnh xen kẽ kẽ nước xanh ngọc**, chuyển động lung linh tự nhiên.
   - Nắng phản chiếu phải **trắng sáng rõ nét** (trắng tinh ở Xuân/Hè, trắng ánh vàng ở hoàng hôn Thu) — không để vàng đục xỉn màu.
3. **Đốm lấp lánh `1×1` kim cương (Tiết chế & Ngẫu nhiên thật!)**:
   - **Áp thẳng lên lưới chấm cuối (`COLS × ROWS`) SAU bước downsample 2×2** để từng chấm kim cương sắc đúng `1×1` dot (không bao giờ nhòe, không vẽ dấu `+` chữ thập to như con trỏ!).
   - **Mỗi chu kỳ nháy đổi sang 1 tọa độ `(r, c)` ngẫu nhiên hoàn toàn mới** → không bao giờ bị nháy lặp đi lặp lại tại điểm chết, và **không bao giờ rơi dọc từ trên xuống như mưa**!
   - **Quy tắc tiết chế mật độ (`150` điểm cho 9:16, `195` điểm cho 16:9)**:
     - ~83% đốm lấp lánh gom gọn ngay trong cột phản chiếu mặt trời; chỉ ~17% rải rất thưa ở vùng hồ còn lại.
     - Giảm mạnh cường độ ở Thu (`0.56`) và Đông (`0.16`) để mặt hồ/mặt băng luôn thoáng, **tuyệt đối không làm lốm đốm dày đặc che mất hoa bay, lá thu rơi hay tuyết đông**!

---

## 4. Quy luật Chồng lớp Sát viền — 0% Hộp chữ nhật (`Exact-Alpha Hero Compositing`)

- **CẤM tuyệt đối** dùng phép loại trừ hình hộp chữ nhật (như `|col - cx| <= 10`) để chừa chỗ cho đèn lồng hay con vịt trên mặt nước — mắt người sẽ lập tức nhìn thấy 1 cái khung chữ nhật rỗng di chuyển theo vật thể!
- **Thứ tự vẽ chuẩn bắt buộc**:
  1. Render **100% mặt nước** (sóng FBM 5:1, đảo sóng trắng phản chiếu nắng, băng kết tinh từng pixel, đốm `1×1` kim cương) phủ kín toàn bộ mặt hồ trước.
  2. Vẽ con vịt (+ sóng chữ V + bóng lật), cá nhảy (+ vòng sóng phối cảnh), và lồng đèn (+ dây treo + quai) vào **buffer RGBA riêng ở độ phân giải 2×** (`fg_rgb_hi, fg_a_hi`).
  3. Downsample premultiplied 2×2 về lưới dot và **alpha-composite sát đúng đường viền cong** đè lên mặt nước đã hoàn thiện (đồng thời che khuất `water_glint_energy` đúng theo mặt nạ alpha `1 - fa3`).

---

## 5. Quy luật Chuyển mùa Thời gian thực (Time-Lapse Season, Real-Time Physics)

- **Tách tốc độ thời gian**:
  - Mọi chuyển động vật lý (đèn đung đưa, lá rung, sóng vỗ, vịt bơi, tuyết rơi) chạy ở **tốc độ 1× thư thái bình thường**.
  - **Chỉ duy nhất môi trường 4 mùa** biến chuyển mượt kiểu time-lapse xuyên suốt vòng lặp.
- **CẤM fade mờ đều toàn khung hình (`A*(1-w) + B*w`) khi giao mùa!** Phải đổi từng điểm ảnh theo bản đồ ngưỡng lượng tử theo ô dot:
  - **Xuân → Hạ (`sun_wave`)**: làn sóng ánh nắng hè lan từng chấm từ phía mặt trời sang phải qua bầu trời, rặng rừng, mặt hồ và cỏ bờ.
  - **Hạ → Thu (`cold_wave`)**: làn gió thu vàng cam quét từng chấm từ phải sang trái; lá trên từng nhành đổi vàng và rụng riêng theo từng chiếc lá; lá vàng tích tụ trên bờ sỏi và trôi trên mặt hồ.
  - **Thu → Đông Giáng sinh**:
    - **Mặt hồ đóng băng từng pixel (`dot_freeze_map`)**: kết tinh từ mép bờ lạnh & bóng râm bên phải lan dần vào giữa hồ nắng ấm, có **viền tinh thể băng lấp lánh (`frost_front = 4*f*(1-f)`)** ngay tại ranh giới đóng băng!
    - **Tuyết bờ hồ phủ từng mảng (`snow_thresh_hi`)**: phủ từng chấm FBM lên sỏi và vùi dần từng chiếc lá thu ngay khi tuyết chạm tới đúng tọa độ chiếc lá đó.
    - **Ruy băng & Đèn Giáng sinh (`xmas_p`)**: ruy băng đỏ trắng bò từng đoạn từ gốc thân bạch dương lên chạc cây (`0.0→0.56`) → xoắn dần ra cành treo đèn (`0.52→0.84`) + thả đuôi ruy băng phấp phới → quét làn sơn **Đỏ thẫm & Vàng** từ nóc xuống đáy lồng đèn (`0.80→0.98`) kèm viền lấp lánh vàng.
  - **Đông → Xuân**: băng tan từng pixel từ giữa nắng lan ra bờ lộ nước ngọc lam, tuyết tan từng mảng lộ cỏ hoa mới, ruy băng thu lại mượt về mốc `00:00`.

---

## 6. Quy luật Thứ tự Tầng Thời tiết (Weather Always On Top!)

- **CẤM vẽ hoa xuân bay, lá thu rơi, tuyết đông rơi lên canvas nền trước bước render mặt hồ/mặt băng**! Nếu vẽ sớm, lớp băng `dot_ice_rgb` ở bước sau sẽ **xóa sạch 100% tuyết rơi đi qua vùng mặt hồ**, còn bước downsample 2×2 sẽ làm nhòe lá và cánh hoa.
- **Luôn vẽ lớp thời tiết trực tiếp ở tầng cuối cùng trên lưới dot (`COLS × ROWS`)**, SAU nước/băng và SAU lồng đèn/vịt, để từng cánh hoa hồng, từng chiếc lá thu 2-dot (có micro-shadow 1 dot bên dưới) và từng bông tuyết 3 tầng tốc độ + gió tuyết mặt băng hiển thị rõ nét trên toàn bộ khung hình.
