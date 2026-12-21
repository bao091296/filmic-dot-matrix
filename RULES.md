# Filmic Dot-Matrix Master Rules (`RULES.md` — v2.0)

Bộ quy tắc đầy đủ cho ảnh và video **Relaxing Loop phong cách Circular Dot-Matrix / ASCII-Pixel** — hỗ trợ cả **bản dọc 9:16 có khung code (`1080×1920`)** lẫn **bản ngang 16:9 YouTube full hình (`1920×1080`)**.

---

## Bản đồ Tài liệu Quy luật Chi tiết

Đọc đầy đủ 4 tài liệu trong thư mục `docs/` trước khi bắt đầu bất kỳ dự án video mới nào:

1. **[`docs/01_VISUAL_AND_COLOR_RULES.md`](docs/01_VISUAL_AND_COLOR_RULES.md)** — Kiến trúc 2 tầng (35mm Kodak Portra 400 / hội họa điện ảnh), bố cục chiều sâu, tương quan tỉ lệ, màu sắc tươi sáng làm hook, ánh sáng & bóng phản chiếu vật lý theo góc máy.
2. **[`docs/02_MOTION_AND_PHYSICS_RULES.md`](docs/02_MOTION_AND_PHYSICS_RULES.md)** — Quy luật chuyển động: **0% `cv2.remap`**, vẽ lại tươi cành/lá/cỏ mọi frame, con lắc cứng 1 trục chuẩn dấu góc Y-down, mặt nước FBM 5:1 + đảo sóng trắng tinh + `1×1` kim cương tiết chế, alpha sát viền 0 hộp vuông, chuyển mùa từng điểm ảnh, thời tiết ở tầng tiền cảnh cuối cùng.
3. **[`docs/03_OPTICS_AND_LAYOUT_RULES.md`](docs/03_OPTICS_AND_LAYOUT_RULES.md)** — Quang học chấm tròn (`pixelSize = 8`, `radius = 4.0px`, `24%` gap halation, `glint_bloom` riêng cho phản chiếu nước), chuẩn layout 9:16 có code & kỹ thuật mở rộng toàn cảnh 16:9 YouTube không đối xứng gương.
4. **[`docs/04_NATURE_AUDIO_AND_QC_GATES.md`](docs/04_NATURE_AUDIO_AND_QC_GATES.md)** — Quy luật âm thanh môi trường thuần túy (0 nhạc nền synth, 0 tiếng cạch cạch), 3 cổng kiểm duyệt bắt buộc (Still-First → Keyframes 2×2 → Full MP4 Inspection) và danh sách đen các lỗi cấm lặp lại.

---

## 10 Quy tắc Vàng Tóm tắt Nhanh

1. **2 tầng tách biệt**: Nền ảnh phim 35mm thật (hoặc tranh hội họa không viền đen) làm gốc + xử lý quang học dot-matrix & chuyển động vật lý bằng code (`filmic_dot_matrix`).
2. **Still-First Gate**: Luôn chốt 1 ảnh tĩnh (hoặc bảng keyframe `--keyframes` trong ~2s) trước khi chạy render full 720 frame.
3. **0% `cv2.remap`**: Cấm bóp lồi/lõm ảnh tĩnh; mọi cành gỗ, nhành lá rủ, cỏ bờ phải vẽ mới mỗi frame (mọi nhành lá phải neo trực tiếp vào cành gỗ nhìn thấy được).
4. **Con lắc cứng 1 trục xoay**: Xoay cứng dây + quai + vật treo quanh đúng điểm móc `(hx, hy)`, dùng `cv2.getRotationMatrix2D(center, +math.degrees(theta), 1.0)`.
5. **Mặt nước chuẩn phim 35mm**: Sóng mảng màu FBM 5:1 êm + đảo sóng phản chiếu mặt trời trắng tinh vỡ mảnh + đốm kim cương `1×1` ngẫu nhiên **tiết chế** (gom gọn theo trục nắng, ~150 điểm) — có phản chiếu dưới hồ bắt buộc phải có mặt trời thật tương xứng trên trời.
6. **Exact-Alpha Compositing (0 hộp chữ nhật)**: Render kín 100% mặt nước trước, sau đó alpha-composite vật thể chuyển động (vịt, cá, đèn lồng) sát viền cong lên trên.
7. **Chuyển mùa từng điểm ảnh (Time-Lapse Season, Real-Time 1× Physics)**: Cấm fade mờ toàn khung; dùng sóng ánh sáng/gió, bản đồ đóng băng có viền tinh thể, tuyết phủ từng mảng, vật trang trí lan từng đoạn.
8. **Thời tiết luôn vẽ tầng cuối trên lưới chấm**: Hoa bay, lá thu rơi, tuyết 3 tầng vẽ SAU mặt nước/mặt băng và vật thể tiền cảnh để không bao giờ bị mặt băng xóa mất.
9. **16:9 YouTube không kéo giãn, không ghép gương**: Giữ tỉ lệ 1:1 chấm tròn (`240×135`), mở rộng toàn cảnh bằng `extend_panorama_non_mirrored`, dựng bầu trời/chân trời/mặt băng đồng nhất theo trục mặt trời mới.
10. **Âm thanh môi trường tự nhiên thuần túy**: Chỉ gió nhẹ, nước hồ rì rào, lá xào xạc, chim hót xa có độ vang — không nhạc nền synth, không tiếng click/cạch cạch.
