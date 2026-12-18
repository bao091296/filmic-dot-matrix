# filmic-dot-matrix

Bộ quy tắc tạo hình (**Filmic Dot-Matrix Rules**) và bộ lọc render chấm tròn quang học (`1080×1920`, 9:16) cho ảnh & video vòng lặp hoài niệm.

> **Cốt lõi:** Tách biệt hoàn toàn **Tầng 1 (Tranh hội hoạ điện ảnh Ghibli/Shinkai có phối cảnh 3D & ánh sáng vật lý chuẩn)** và **Tầng 2 (Bộ lọc chấm tròn `135×162`, `pixelSize = 8`, tán sáng khe hở mềm & điểm lấp lánh 1–2 dot)** — không tự nặn bối cảnh phức tạp bằng hình khối toán học rời rạc.

## Kết quả mẫu (Layer 1 → Layer 2)

| Tầng 1: Nền hội hoạ điện ảnh | Tầng 2: Filmic Dot-Matrix (`135×162`, `r=4.0px`) |
| :---: | :---: |
| ![Base painting](examples/cozy_christmas_base.jpg) | ![Dot-matrix output](examples/cozy_christmas_dots.png) |

## Tài liệu trong repo

- [`RULES.md`](RULES.md) — Bộ quy tắc tạo hình, phối cảnh 3D, ánh sáng vật lý, bảng màu filmic và thông số quang học dot-matrix đầy đủ.
- [`CLAUDE.md`](CLAUDE.md) — Chỉ dẫn ngắn gọn để các AI Agent tự động tuân thủ đúng quy trình 2 tầng và cổng duyệt ảnh tĩnh (*Still-First Gate*).
- [`PROMPT_TEMPLATE.md`](PROMPT_TEMPLATE.md) — Mẫu prompt chuẩn để dựng bức nền hội hoạ Tầng 1.
- [`render_filmic_dots.py`](render_filmic_dots.py) — Script Python chuyển bất kỳ bức nền hội hoạ nào sang khung dọc `1080×1920` với lưới `135×162` chấm tròn, tán sáng khe hở mềm, HUD tối giản và khung code syntax-highlighted.

## Cài đặt & Chạy nhanh

```bash
pip3 install -r requirements.txt

python3 render_filmic_dots.py \
  --src examples/cozy_christmas_base.jpg \
  --out out/cozy_christmas_dots.png \
  --title "cozy.christmas · dec 24" \
  --subtitle "winter   sparkles 164   snow 38   bauble +6.4°" \
  --file-label "cozy_christmas.js" \
  --time "t 04.80s" \
  --bias-y 0.70
```

### Tuỳ chọn hữu ích

- `--pixel-size 8`: Kích thước ô chấm tròn (mặc định `8` → `135×162` chấm, `radius = 4.0px`).
- `--halation 0.24`: Độ tán sáng mềm ở các khe nhỏ giữa chấm tròn (giá trị `0.20–0.28` tạo chất phim êm mắt; `0.0` sẽ ra nền đen gắt).
- `--bloom 0.44`: Độ toả sáng quang học cục bộ trên nguồn sáng thật.
- `--bias-y 0.50`: Độ lệch cắt dọc khi chuyển ảnh 3:4 sang khung art 5:6 (`0.70` giữ thêm khoảng sàn phía dưới cho chữ HUD).
- `--shadow-box x,y,rx,ry,strength`: Tuỳ chọn hạ sáng nhẹ cho vùng lông/vải sáng nằm phía khuất sáng (vd: `0.445,0.725,0.048,0.075,0.22`).
- `--exclude-sparkle x,y,rx,ry`: Loại trừ vùng chủ thể khỏi bộ tăng điểm sáng lấp lánh/bloom.
- `--code-file path/to/snippet.js`: Hiển thị đoạn code thật của dự án ở khung phía dưới.
