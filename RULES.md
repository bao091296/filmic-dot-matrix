# Filmic Dot-Matrix Visual Rules (`RULES.md`)

Bộ quy tắc chuẩn hoá cho phong cách ảnh & video dọc **9:16 (1080×1920)** kết hợp **hội hoạ điện ảnh hoài niệm** (Studio Ghibli / Makoto Shinkai) với **bộ lọc chấm tròn phát sáng (Circular Dot-Matrix)** và **khung code chạy bên dưới** (lấy cảm hứng từ phong cách `@dwcminh.ascii`).

---

## 1. Nguyên tắc kiến trúc 2 tầng (Bắt buộc)

**KHÔNG bao giờ dùng công thức toán học (SDF/Canvas/Three.js primitive) để tự nặn toàn bộ bối cảnh phức tạp** (cây cối, con vật, nội thất). Kết quả sẽ luôn bị dẹt, đối xứng cứng và mang cảm giác clip-art/sách tô màu.

Luôn tách quy trình thành **2 tầng độc lập**:

1. **Tầng 1 — Nghệ thuật gốc (Cinematic Painterly Base)**
   - Dựng nền tranh chất lượng hội hoạ điện ảnh (gouache/watercolor kiểu Ghibli/Shinkai), có phối cảnh 3D thật, chất liệu hữu cơ, không viền đen hoạt hình, bảng màu filmic hoài niệm.
2. **Tầng 2 — Dot-Matrix quang học & Chuyển động bằng code**
   - Cho bức nền gốc đi qua bộ lọc chấm tròn (`render_filmic_dots.py`), cộng thêm lớp tán sáng khe hở mềm (*optical halation*), điểm sáng lấp lánh 1–2 dot và (ở pha video) mô phỏng vật lý mượt 30fps.

---

## 2. Quy tắc Quy trình: Luôn chốt 1 ảnh tĩnh trước (Still-First Gate)

- **Tuyệt đối không render video đầy đủ** khi người dùng chưa duyệt xong **1 ảnh tĩnh duy nhất**.
- Khi duyệt ảnh tĩnh, phải kiểm tra đủ 5 trục:
  1. Bố cục & phối cảnh 3D (tiền cảnh – trung cảnh – hậu cảnh)
  2. Tương quan kích thước & mặt phẳng đứng giữa các chủ thể tương tác
  3. Logic nguồn sáng vật lý trên từng mặt vật thể
  4. Bảng màu filmic hoài niệm & độ tách nền của chủ thể chính
  5. Quang học dot-matrix (mật độ dot, độ mềm khe hở, độ tinh tế của điểm lấp lánh)

---

## 3. Quy tắc Bố cục & Chiều sâu 3D (Composition & Depth)

- **Cấm đặt camera chính diện phẳng lì (2D Elevation / Dollhouse Stage)**: Không xếp tường, cửa sổ, đồ vật dàn hàng ngang song song mặt phẳng ảnh.
- **Bắt buộc có phối cảnh 1-point hoặc 2-point perspective**: Sàn gỗ, tường, thảm, cửa sổ hoặc lối đi phải có góc chéo dẫn mắt vào chiều sâu.
- **Tiền cảnh ôm khung tự nhiên (Natural Framing)**: Dùng tán cây, cành lá, cột gỗ hoặc mép nội thất phủ nhẹ ở rìa khung (giống tán liễu và thân cây cổ thụ ôm mép ảnh mẫu) để tạo cảm giác người xem đang thực sự đứng trong không gian đó.
- **Cùng mặt phẳng tương tác (Spatial Grounding)**: Nếu nhân vật chạm/tương tác với vật thể (vd: mèo vẩy quả châu trên cây thông), gốc vật thể và nhân vật **phải đứng chung 1 mặt sàn trung cảnh**, tuyệt đối không để cây ở tiền cảnh còn nhân vật ở hậu cảnh nhưng vẫn chạm được nhau.
- **Tính bất đối xứng hữu cơ (Organic Asymmetry)**:
  - Cây cối phải có tán bất đối xứng, cành chỉa tự nhiên không đều nhau; dây đèn quấn lượn mềm, không kéo thẳng băng.
  - Đồi núi ở hậu cảnh không được lặp sóng sin đều tăm tắp hay cao bằng nhau.
  - Vật trang trí (như quả châu) phải có nhiều kích thước đồng bộ rải tự nhiên, không treo trơ trọi 1 quả khổng lồ lệch 1 bên.
- **Khoảng thở cho HUD**: Giữ vùng 70–80px sát đáy khung art thoáng nhẹ để chữ HUD không đè lên chi tiết quan trọng (như đuôi nhân vật).

---

## 4. Quy tắc Ánh sáng Vật lý (Strict Physical Lighting)

Mọi vùng sáng trên khung hình **bắt buộc phải giải thích được nguồn sáng thực tế trong cảnh**:

1. **Xác định rõ từng nguồn sáng có thật** (vd: lửa lò sưởi bên trái, ánh trăng/cửa sổ tuyết phía sau, nến, đèn dây cục bộ).
2. **Cấm ánh sáng trần/môi trường giả**: Phần tán cây hay vật thể không hướng về nguồn sáng phải chìm vào bóng tối sâu tự nhiên, chỉ sáng cục bộ quanh bóng đèn nhỏ nếu có.
3. **Mặt quay lưng lại nguồn sáng phải tối hơn mặt hứng sáng**:
   - Ví dụ: lửa ở bên trái → lưng trái, đuôi, tai trái của mèo bắt sáng ấm vàng cam; **ngực và bụng quay sang phải phải hạ bóng tối/lạnh tự nhiên**, kể cả khi lông ngực màu kem/trắng (tuyệt đối không để lông trắng phát sáng như bóng đèn!).
   - Loại trừ vùng lông sáng/chủ thể không tự phát sáng khỏi mặt nạ `sparkle` và `bloom`.
4. **Phản xạ trên vật liệu bóng (Specularity) phải khớp góc nguồn sáng**:
   - Quả châu thuỷ tinh giữa lò sưởi (trái dưới) và cửa sổ trăng (trên trái) → điểm sáng ấm ở hướng **7–8h**, điểm sáng lạnh ở hướng **10–11h**, tối sâu ở hướng **2–5h** (không được bịa điểm sáng ở góc 2h khi không có đèn nào bên phải!).
5. **Vật thể ngược sáng (Backlit Silhouette)**: Núi nằm dưới mặt trăng phải là khối bóng tối sâu ngược sáng, chỉ có viền sáng mảnh ánh bạc dọc sống núi ngay phía dưới vầng trăng — không hắt sáng vô lý từ dưới lên.

---

## 5. Quy tắc Màu sắc & Tạo hình Nhân vật (Color & Character)

- **Bảng màu Filmic hoài niệm (Nostalgic Filmic Palette)**:
  - Độ bão hoà trung bình kiểm soát quanh **`0.46 – 0.54`** (đo từ ảnh ref: `mean sat = 0.488`, `P90 = 0.757`).
  - Dùng màu trầm ấm, có chiều sâu điện ảnh (gỗ sồi trầm, xanh thông rêu, xanh đêm sương, đỏ ruby cổ, ánh lửa mật ong, highlight kem giấy).
  - **Cấm màu RGB kẹo ngọt bão hoà quá đà** (xanh dương điện tử, xanh lá nhựa, đỏ neon) và **cấm màu xỉn đục kiểu CMYK** do phủ lớp sương trắng (`haze`) dày.
  - **Lifted Shadows & Rolled Highlights**: Vùng tối giữ sắc độ êm (`P05 ≈ 0.046`, không đen chết bệt mảng), vùng sáng nén mềm (`P99 ≈ 0.87 – 0.94`, không cháy trắng bệt).
- **Tương phản chủ thể – nền bằng màu sắc, KHÔNG dùng viền đen**:
  - Tuyệt đối không vẽ viền đen hoạt hình (*black comic/anime outline*) quanh nhân vật.
  - Nếu chủ thể màu nóng (mèo cam), chọn nền tiếp giáp tông lạnh sâu (thảm xanh indigo-navy, tường gỗ trầm/xanh slate) để chủ thể tự bật khối sạch sẽ.
- **Đường nét nhân vật mềm tự nhiên**: Hình khối hữu cơ liền mạch, không gắn khớp tròn/que cứng, không gãy khúc ở đuôi hay chi.

---

## 6. Công thức Quang học Dot-Matrix chuẩn (`1080×1920`)

Đo trực tiếp bằng phân tích phổ FFT & histogram từ ảnh mẫu `@dwcminh.ascii`:

| Thông số | Giá trị chuẩn | Ghi chú |
|---|---|---|
| Khung tổng thể | `1080 × 1920` (9:16) | 30 fps |
| Khung nghệ thuật (trên) | `1080 × 1296` (~67.5%) | `135 × 162` chấm tròn |
| Thanh trạng thái (giữa) | `1080 × 46` | `<tên_file>.js · running · 30 fps` |
| Khung code (dưới) | `1080 × 578` (~30%) | Syntax highlight + fade mềm đáy |
| Kích thước ô (`pixelSize`) | `8 px` | Khớp mật độ `134×161` đo từ ref |
| Bán kính chấm (`radius`) | `4.0 px` (`pixelSize / 2`) | Hình tròn đặc 100%, khử răng cưa 4× SSAA |
| Nền khe hở (Secret Halation) | `0.24 × soft_blur(scene) + #030405` | **Chìa khoá thẩm mỹ**: khe nhỏ giữa các chấm tròn giữ ~24% ánh sáng tán xạ mềm thay vì đen kịt, tạo cảm giác mịn như phim chiếu rạp |
| Điểm lấp lánh (*Sparkle*) | Đỉnh sáng nhỏ `1–2 dot` màu kem-trắng | Chỉ kích hoạt trên nguồn sáng thật (đèn dây, lõi lửa, tuyết, specular vật bóng), loại trừ vùng lông/da |
| Bloom quang học | Đa tầng nhẹ (`σ = 3.5, 11, 24`, trọng số `0.44`) | Chỉ áp trên pixel luma `> 0.68`, tuyệt đối không gây vầng đèn LED thô |

### Nguyên lý vẽ chấm cốt lõi (Canvas 2D / Python tương đương)

```js
const pixelSize = 8;
const radius = pixelSize / 2;

function drawPixel(col, row, color) {
  ctx.beginPath();
  ctx.fillStyle = color;
  ctx.arc(
    (col + 0.5) * pixelSize,
    (row + 0.5) * pixelSize,
    radius, 0, Math.PI * 2
  );
  ctx.fill();
}
```

---

## 7. Quy tắc cho pha Chuyển động (Khi đã chốt ảnh tĩnh)

- **Chuyển động ở trong khung hình (In-Frame Harmonic Motion)**: Ưu tiên dao động điều hoà êm dịu ngay trong khung (quả châu đung đưa + tự xoay quanh trục, xích đu, lá/cành rung rinh, lửa bập bùng, tuyết rơi chậm), tránh vật thể chính chạy tuột ra khỏi khung hình làm đứt mạch thư giãn.
- **Tương tác vật lý thật (ODE Coupling)**: Nếu nhân vật chạm vật thể, giải phương trình con lắc tắt dần (`d²θ/dt² = -(g/L)sin(θ) - c·dθ/dt`) và xung lực xoay đúng khung hình tiếp xúc — không để 2 chuyển động rời rạc.
- **Mượt 30fps**: Không dùng sprite 6 khung giật cục kiểu PowerPoint; không dùng ngọn lửa hình nón lắc lư đối xứng.
- **Cao trào nhẹ nhàng + Vòng lặp liền mạch (Seamless Loop)**: Có 1 điểm nhấn cảm xúc ngắn (vd: tảng tuyết trượt từ mái nhà ngoài cửa sổ làm mèo giật thót) rồi dịu lại hoàn toàn khớp khung đầu/cuối.

---

## 8. Những lỗi tuyệt đối không lặp lại (Pitfalls Checklist)

- [ ] Tự nặn toàn bộ cảnh bằng hình học toán học cơ bản (SDF/tam giác/hình nón) → nhìn như clip-art.
- [ ] Phủ lớp lưới tối/squircle đè lên dot làm tối om toàn cảnh.
- [ ] Khe giữa các chấm tròn để đen tuyền `#000` làm ảnh bị thô cứng như hạt cườm dán lên bìa đen.
- [ ] Bỏ qua phối cảnh 3D, vẽ mặt cắt 2D phẳng.
- [ ] Để lông ngực trắng của nhân vật sáng hơn phía hứng lửa.
- [ ] Để nhân vật có viền đen hoạt hình lạc tông với nền hội hoạ.
- [ ] Quên chốt ảnh tĩnh trước khi render cả video.
