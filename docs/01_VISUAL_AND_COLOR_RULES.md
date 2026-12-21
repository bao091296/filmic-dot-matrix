# 01 — Quy luật Tạo hình, Bố cục, Màu sắc & Ánh sáng Vật lý

> Mọi quy luật trong tài liệu này được đúc kết từ thực chiến và đối chiếu trực tiếp với chất liệu phim 35mm (`@dwcminh.ascii`) qua toàn bộ quá trình kiểm duyệt hình ảnh.

---

## 1. Kiến trúc 2 tầng bắt buộc (CẤM vẽ toàn bộ cảnh bằng toán học sơ khai)

- **Tuyệt đối KHÔNG dùng SDF / hình tam giác / hình nón / hình bầu dục toán học** để tự nặn toàn bộ bối cảnh phức tạp (cây cối, núi đồi, nhà cửa, con vật). Kết quả sẽ luôn dẹt như cắt dán/sách tô màu trẻ con.
- Luôn tách làm **2 tầng độc lập**:
  1. **Tầng 1 — Nền ảnh thực 35mm (Kodak Portra 400) hoặc Tranh hội họa điện ảnh**:
     - Cho các cảnh **thiên nhiên yên bình / 4 mùa / hồ nước**: ưu tiên **ảnh phim 35mm thật (Kodak Portra 400)** với ánh sáng tự nhiên rực rỡ, sắc nét, chiều sâu khí quyển thật — tránh phong cách hoạt hình trẻ con (nhà gỗ hình hộp, cây thông tam giác, núi răng cưa đều nhau).
     - Cho các cảnh **nội thất ấm cúng**: dùng tranh gouache/watercolor hội họa điện ảnh không viền đen, phối cảnh 1-point/2-point rõ ràng.
  2. **Tầng 2 — Bộ lọc chấm tròn quang học (`filmic_dot_matrix.optics`) + Chuyển động vật lý bằng code**:
     - Downsample 2×2 sạch về lưới chấm tròn chuẩn, thêm nước/cành cây/thời tiết/vật thể sống hoàn toàn bằng vật lý chuẩn (0% biến dạng ảnh gốc).

---

## 2. Quy luật Chọn Ý tưởng & Chủ thể Phù hợp với Dot-Matrix

- **Thiên nhiên tối giản, chuyển động vật lý tuần hoàn** là "mỏ vàng" cho phong cách này:
  - Tốt nhất: tán cây rủ (bạch dương, liễu, anh đào), vật treo dao động điều hòa (đèn lồng, xích đu, chuông gió), mặt nước phản chiếu nắng lấp lánh, bờ cỏ đung đưa, vật thể nhỏ ở xa (vịt bơi có vệt nước, cá nhảy khẽ), lá/hoa/tuyết rơi.
  - **Cảnh báo với nhân vật/động vật cận cảnh 3D phức tạp** (vd: mèo tương tác phức tạp ở cận cảnh): chuyển động khung hình trên 1 ảnh tĩnh 2D dễ bị giả/cứng khớp; nếu vẫn muốn nhân vật thì phải là chủ thể nhỏ ở trung-viễn cảnh (chỉ cần đúng hình dáng, màu sắc tự nhiên và có bóng phản chiếu đàng hoàng — ví dụ chú vịt trời có đầu xanh ngọc, cổ trắng, ức nâu, mỏ vàng chứ KHÔNG vẽ mảng đen thui!).

---

## 3. Quy luật Bố cục, Tỉ lệ & Chiều sâu 3D

1. **Khung tiền cảnh ôm mép tự nhiên (Natural Framing)**:
   - Đặt thân cây lớn hoặc cành lá buông rủ tự nhiên ở mép phải/trên (tỉ lệ ~12–16% mép khung) để tạo cảm giác người xem đang đứng ngay dưới tán cây nhìn ra hồ/không gian mở.
2. **Tương quan tỉ lệ vật thể bắt buộc hợp lý (Scale Realism)**:
   - Mọi vật thể trên cùng một cảnh phải thống nhất tỉ lệ với thân cây tiền cảnh và đường chân trời.
   - *Bài học thực tế*: Bỏ các nhân vật nhỏ đứng trên mặt băng (như người trượt băng) nếu tỉ lệ của chúng xung đột với độ lớn thân cây tiền cảnh hoặc gây ảo giác vật treo khổng lồ.
3. **Mặt phẳng tiếp xúc & logic không gian**:
   - Hai vật thể tương tác với nhau phải đứng trên cùng một mặt phẳng chiều sâu.
   - Đồi núi / rặng rừng ở đường chân trời phải uốn lượn bất đối xứng tự nhiên, **CẤM lặp sóng sin đều tăm tắp hay đối xứng gương giữa khung hình**.
4. **Tính bất đối xứng hữu cơ (Organic Asymmetry)**:
   - Cây phải có 4–5 cành gỗ chính cong queo hữu cơ, tán lá chỉa ngẫu nhiên, độ dài nhành rủ thay đổi tự nhiên — không bao giờ xếp đều như răng lược.
   - Nếu là cảnh có dây trang trí/ruy băng, phải uốn bám thật quanh thân và cành gỗ, không kéo 1 đường thẳng đơ.
5. **Tách nền sạch thân cây / vật thể tiền cảnh**:
   - Không dùng ngưỡng độ sáng (luminance key) thô sơ để tách thân cây vỏ trắng (như bạch dương) khỏi nền trời/nước vì vỏ trắng sẽ bị loang xanh lơ. Phải đo chính xác đa giác thân cây (`trunk_fg_a`) và phủ sạch mép biên.

---

## 4. Quy luật Màu sắc (Color Discipline)

- **Tươi sáng, trong trẻo, giàu sức sống làm Hook thị giác**:
  - Màu sắc phải sáng sủa, có độ trong và độ bão hòa sống động (`sat ≈ 1.28–1.34` trên lưới dot) để ngay từ thumbnail hay 1 giây đầu người xem đã bị hút mắt.
  - **CẤM bảng màu đục xỉn kiểu CMYK** (do phủ quá nhiều lớp sương mờ đục) và **CẤM tối om toàn khung hình** khiến không cảm nhận được mood.
- **Tương phản chủ thể – nền bằng SẮC ĐỘ & NHIỆT MÀU, KHÔNG dùng viền đen**:
  - Tuyệt đối không vẽ viền đen hoạt hình (*black comic outline*).
  - Chủ thể màu nóng (đèn đỏ Giáng sinh, lá vàng thu, mèo cam) phải đặt trên nền tông lạnh hoặc trầm tương phản (mặt băng xanh glacier, nước xanh ngọc lam, tường/thảm xanh navy).
- **Nhất quán màu theo 4 mùa**:
  - **Xuân**: trời xanh pastel trong, lá xanh non + hoa hồng/trắng, mặt hồ ngọc lam tươi sáng, bờ cỏ non nở hoa dại.
  - **Hè**: nắng vàng rực rỡ rõ nguồn sáng, lá xanh ngọc đậm có viền ngược nắng vàng, mặt hồ xanh jewel-teal sâu với vệt nắng trắng tinh chói mắt.
  - **Thu**: hoàng hôn vàng cam hổ phách ấm, lá chuyển vàng/cam rụng dần phủ kín bờ sỏi và nổi lững lờ trên hồ.
  - **Đông Giáng sinh**: bầu trời xanh băng trong trẻo, cành trụi phủ sương giá, ruy băng đỏ-trắng quấn thân và cành, đèn lồng chuyển đỏ thẫm + viền vàng phát sáng ấm, mặt hồ đóng băng xanh glacier, bờ sỏi phủ tuyết trắng.

---

## 5. Quy luật Ánh sáng & Phản chiếu Vật lý (Strict Physical Optics)

Mọi đốm sáng, vệt phản chiếu và vùng tối **bắt buộc phải giải thích được bằng nguồn sáng có thật trong khung hình**:

1. **Có bóng phản chiếu dưới nước ⇔ Phải có nguồn sáng thực tương ứng trên trời**:
   - Nếu mặt hồ có dải nắng trắng rực ở trục `x = sun_x`, thì ngay phía trên trục đó **phải có đĩa mặt trời thật + hào quang + khoảng hở tán lá** để ánh nắng chiếu lọt xuống (kèm viền sáng ngược nắng trên lá cây gần mặt trời và tia nắng chéo nhẹ).
2. **Logic góc máy của bóng phản chiếu vật thể tiền cảnh**:
   - Đèn lồng treo ở **tiền cảnh gần camera** (`y_bottom ≈ 0.65`, đường chân trời `y ≈ 0.486`, mép bờ gần `y ≈ 0.85`): bóng phản chiếu ấm của ánh đèn trên mặt nước/mặt băng **KHÔNG được dính sát ngay dưới đáy đèn** (sẽ tạo cảm giác đèn to khổng lồ nằm giữa hồ), mà phải hạ thấp xuống gần vùng mặt băng/nước sát bờ (`y ≈ 0.77–0.85`), chừa 1 khoảng băng lạnh sạch (`y ≈ 0.66–0.76`) ngay dưới đáy đèn.
3. **Kỷ luật vùng tối (Shadow Discipline)**:
   - Mặt vật thể quay lưng lại nguồn sáng luôn phải tối hơn mặt hứng sáng (kể cả lông trắng/tuyết ở vùng khuất sáng).
   - Loại trừ vùng không tự phát sáng khỏi bộ tăng `sparkle` và `bloom`.
