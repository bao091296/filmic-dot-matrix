# 03 — Quy luật Quang học Dot-Matrix & Bố cục 9:16 / 16:9 YouTube

---

## 1. Công thức Quang học Chấm tròn chuẩn (`filmic_dot_matrix.optics`)

Áp dụng nhất quán cho cả bản dọc 9:16 và bản ngang 16:9 để giữ đúng 100% tỉ lệ chấm tròn `1:1` (không bao giờ kéo dẹt chấm thành hình elip!):

| Thông số | Bản dọc 9:16 (Reels/TikTok) | Bản ngang 16:9 (YouTube Full-Bleed) |
|---|---|---|
| Kích thước xuất | `1080 × 1920` (30 fps) | `1920 × 1080` (30 fps) |
| Lưới chấm nghệ thuật | `135 × 162` chấm (`1080 × 1296`, ~67.5% trên) | `240 × 135` chấm (`1920 × 1080`, 100% full hình) |
| Canvas làm việc 2× | `270 × 324` | `480 × 270` |
| Kích thước ô (`pixelSize`) | `8 px` | `8 px` |
| Bán kính chấm (`radius`) | `4.0 px` (`pixelSize / 2`, 4× SSAA) | `4.0 px` (`pixelSize / 2`, 4× SSAA) |
| Khung code & Status bar | Có: Status bar `46 px` + Code cuộn `578 px` + HUD tối giản | **KHÔNG** (0 code, 0 status bar, 0 chữ HUD) |
| Tán sáng khe hở (`halation`) | `0.24 × blur(grid, σ=0.85) + #030405` | `0.24 × blur(grid, σ=0.85) + #030405` |
| Bloom tổng thể (`bloom`) | Luma `> 0.78`, đa tầng `σ = 3.0, 9.5, 20.0`, hệ số `0.34` | Giống hệt (`0.34`) |
| Bloom riêng đốm nước (`glint_bloom`) | Chỉ áp trên sóng trắng `core_mask` + đốm `1×1` trục nắng (`σ = 1.6, 5.5`, hệ số `0.44`) | Giống hệt (`0.44`) |
| Soft-clip cuối | `out / (1 + 0.08 * max(out - 0.96, 0))` (giữ điểm trắng tinh `1.0` sáng chói) | Giống hệt |

### Tại sao cần `0.24` gap halation & `glint_bloom` tách riêng?
- Nếu khe giữa các chấm tròn để đen tuyền `#000000`, khung hình bị gắt và khô cứng như hạt nhựa dán lên bảng đen. Giữ `24%` ánh sáng tán xạ mềm cục bộ tạo chất êm mịn như màn chiếu phim 35mm.
- Tách riêng `glint_bloom` (`σ = 1.6` sắc nét + `σ = 5.5` tỏa nhẹ) giúp các đảo sóng trắng và đốm kim cương `1×1` thực sự **lóng lánh như ánh nắng thật** mà KHÔNG làm nhòe ranh giới từng chấm tròn hay làm bạc màu cây cối/lồng đèn.

---

## 2. Chuẩn Bố cục Bản dọc 9:16 (`1080 × 1920` có Code)

- **Vùng Art (`y = 0..1296`)**: chấm tròn phủ kín, giảm nhẹ độ sáng 88px sát đáy (`1.0 → 0.38`) để chữ HUD đọc rõ.
- **HUD tối giản**:
  - Góc trên phải: chấm tròn nhỏ + bộ đếm thời gian `t 00.00s`.
  - Góc dưới trái (chừa khoảng thở ~70px không đè chi tiết chính): 2 dòng gọn (tên cảnh + thông số sống: mùa, số đốm sáng, góc lắc con lắc `±X.X°`).
- **Status bar (`46 px`)**: nền `#101114`, tên file script bên trái (`four_seasons_xmas.js`), chấm màu theo mùa + `running · 30 fps` bên phải.
- **Khung Code (`578 px`)**: hiển thị đoạn code thật có đánh số dòng, tô màu cú pháp dịu mắt, cuộn tròn tuần hoàn khớp đúng `DURATION`, fade mềm 26px đầu và 84px đáy về nền `#090A0C`.

---

## 3. Chuẩn Mở rộng Toàn cảnh Bản ngang 16:9 YouTube (`1920 × 1080` Full hình)

Khi chuyển từ bộ ảnh gốc tỉ lệ dọc (`5:6` / `3:4`) sang màn ảnh rộng `16:9` (`1920 × 1080`, lưới `240 × 135`):

1. **CẤM kéo giãn ngang ảnh gốc** và **CẤM cắt mất trên/dưới làm cụt tán cây hay bờ hồ**.
2. **Giữ đúng tỉ lệ 1:1 cho cụm chủ thể chính**:
   - Ví dụ ảnh gốc `540 × 648` thu về đúng chiều cao `H = 270` (`scale = 5/12`) → rộng đúng `225 px` đặt sát 1/3 phải (`x = 255..480`), giữ nguyên tỉ lệ tự nhiên 1:1 của thân bạch dương và lồng đèn!
3. **Mở rộng toàn cảnh sang phần trống (`x = 0..255`) KHÔNG ĐƯỢC DÙNG GHÉP GƯƠNG (`mirror tile`)**:
   - *Bài học thực tế*: Ghép gương đơn giản tạo ra 2 lỗi chí mạng: (a) đường chân trời tạo "hòn đảo hình bầu dục đối xứng" giả tạo ngay giữa màn hình; (b) vệt nắng mặt băng của ảnh gốc bị nhân đôi thành dải trắng to lệch giữa hồ!
   - **Cách làm chuẩn (`extend_panorama_non_mirrored`)**:
     - Cắt dải giữa đồng đều ánh sáng (`x_plate = 23%..68%`, tránh nguồn sáng cũ & thân cây), ghép các mảnh trượt pha không đối xứng có vùng chồng mượt raised-cosine + biến thiên FBM nhẹ.
     - Vẽ đường rặng rừng chân trời liên tục bằng đa sóng hữu cơ cho cả `480 px` ngang.
     - Vẽ bầu trời, mặt trời (đặt chuẩn ở 1/3 trái `sun_x ≈ 0.195`), mặt hồ nước và **mặt băng xanh glacier** mới đồng nhất trên toàn bộ chiều rộng 16:9 để mọi phản chiếu ánh sáng khớp vật lý 100% dưới mặt trời!
4. **Tỉa thoáng tán cây cho màn ảnh rộng**:
   - Cho cành cây vươn từ mép phải vuốt thon mềm mại vào trung cảnh và **để trống thoáng hoàn toàn góc trời bên trái** cho mặt trời tỏa sáng; không cắm thêm nhánh cây nhỏ lơ lửng ở góc trái trên.
