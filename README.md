# filmic-dot-matrix (`v2.0`)

Bộ package Python tái sử dụng + cẩm nang quy luật đầy đủ (Tạo hình, Màu sắc, Ánh sáng Vật lý, Chuyển động 0% jelly-warp, Quang học Dot-Matrix và Âm thanh Môi trường Thuần túy) để dựng **mọi video relaxing loop phong cách Circular Dot-Matrix / ASCII-Pixel** ở cả 2 định dạng:

- **9:16 Reels / TikTok (`1080 × 1920`, 30 fps)**: lưới `135 × 162` chấm tròn quang học + thanh status + khung code cuộn mượt.
- **16:9 YouTube Full-Bleed (`1920 × 1080`, 30 fps)**: lưới `240 × 135` chấm tròn chuẩn tỉ lệ 1:1 full màn hình (không code, không chữ HUD).

---

## Kiến trúc Package

```text
filmic-dot-matrix/
├── pyproject.toml                   # Cài đặt trực tiếp bằng `pip install -e .`
├── RULES.md                         # Bản đồ & 10 quy tắc vàng tóm tắt nhanh
├── CLAUDE.md                        # Chỉ dẫn bắt buộc cho AI Agent (Antigravity / Claude Code)
├── PROMPT_TEMPLATE.md               # Mẫu prompt Layer-1 (35mm Portra 400, 4 mùa khớp pixel, Ghibli)
├── docs/
│   ├── 01_VISUAL_AND_COLOR_RULES.md # Tạo hình, bố cục, tỉ lệ, màu sắc, ánh sáng & phản chiếu vật lý
│   ├── 02_MOTION_AND_PHYSICS_RULES.md # 0% cv2.remap, con lắc cứng 1 trục, mặt nước FBM 5:1, chuyển mùa từng pixel, 0 hộp vuông
│   ├── 03_OPTICS_AND_LAYOUT_RULES.md  # Quang học chấm tròn (pixelSize=8, 24% halation, glint_bloom), layout 9:16 & mở rộng 16:9
│   └── 04_NATURE_AUDIO_AND_QC_GATES.md# Âm thanh môi trường tự nhiên thuần + 3 cổng QC + danh sách đen lỗi cấm lặp lại
├── filmic_dot_matrix/               # Thư viện Python tái sử dụng
│   ├── optics.py                    # DotMatrixRenderer, tone_grade_grid, composite_hero_rgba
│   ├── water.py                     # WaterEngine (FBM 5:1, sóng nắng trắng vỡ mảnh, 1x1 kim cương tiết chế, băng kết tinh từng pixel)
│   ├── physics.py                   # RigidPendulum, BirchCanopyEngine, ShoreGrassEngine, PerPixelTransitions
│   ├── weather.py                   # ForegroundWeatherEngine (hoa bay, lá thu rơi, tuyết 3 tầng + spindrift trên dot-grid)
│   ├── layout.py                    # CodePanelRenderer (9:16) & extend_panorama_non_mirrored (16:9 YouTube)
│   ├── audio.py                     # NatureAudioEngine (gió, nước hồ rì rào, lá xào xạc, chim hót — 0 nhạc synth, 0 tiếng cạch cạch)
│   └── video.py                     # VideoExporter (FFmpeg H.264/AAC), remux_audio (-c:v copy), save_qc_sheet
└── examples/
    ├── starter_scene_template.py    # Mẫu khởi tạo nhanh ~140 dòng cho bất kỳ cảnh relaxing loop mới nào (9:16 & 16:9!)
    ├── four_seasons_9x16.py         # Full reference: 4 mùa hồ bạch dương & đèn Giáng sinh (9:16 + code)
    ├── four_seasons_16x9_youtube.py # Full reference: bản ngang 16:9 YouTube full hình
    ├── four_seasons_audio.py        # Full reference: âm thanh môi trường tự nhiên 4 mùa 24s
    ├── cozy_christmas_base.jpg      # Ảnh nền mẫu v1
    └── cozy_christmas_dots.png      # Ảnh chấm tròn mẫu v1
```

---

## Cài đặt

```bash
git clone https://github.com/bao091296/filmic-dot-matrix.git
cd filmic-dot-matrix
pip3 install -e .
```

*(Yêu cầu hệ thống có `ffmpeg` để xuất `.mp4` H.264 + AAC.)*

---

## Bắt đầu nhanh cho một video Relaxing Loop mới

### 1. Chạy thử ngay với template mẫu (cả 9:16 lẫn 16:9 YouTube!)

```bash
# Kiểm tra keyframe 2x2 trước (~2 giây — Mandatory QC Gate!)
python3 examples/starter_scene_template.py \
  --plate examples/cozy_christmas_base.jpg \
  --mode 9x16 \
  --keyframes \
  --out out/qc_9x16.png

# Render bản dọc 9:16 có code + âm thanh môi trường tự nhiên
python3 examples/starter_scene_template.py \
  --plate examples/cozy_christmas_base.jpg \
  --mode 9x16 \
  --duration 12 \
  --out out/my_loop_9x16.mp4

# Render bản ngang 16:9 full hình đăng YouTube (không code, không HUD)
python3 examples/starter_scene_template.py \
  --plate examples/cozy_christmas_base.jpg \
  --mode 16x9 \
  --duration 12 \
  --out out/my_loop_youtube.mp4
```

### 2. Dùng trực tiếp các module trong code Python của bạn

```python
from filmic_dot_matrix import (
    DotMatrixRenderer,
    WaterEngine,
    ForegroundWeatherEngine,
    CodePanelRenderer,
    NatureAudioEngine,
    VideoExporter,
    tone_grade_grid,
    composite_hero_rgba,
)

# 1. Chọn chế độ 9:16 (135x162) hoặc 16:9 YouTube (240x135)
renderer = DotMatrixRenderer(cols=240, rows=135, pixel_size=8, halation=0.24)

# 2. Tạo track âm thanh môi trường tự nhiên tuần hoàn
audio = NatureAudioEngine(duration=24.0)
audio.add_lake_water()
audio.add_breeze_and_leaves()
audio.add_birdsong(2.5, species="warbler", pan=0.3)
audio.export_wav("out/nature.wav")

# 3. Xuất video 30fps H.264 + AAC (hoặc remux lại âm thanh trong 2 giây)
VideoExporter(1920, 1080, fps=30).export(render_frame, n_frames=720, out_path="out/loop.mp4", audio_path="out/nature.wav")
```

### 3. Ảnh tĩnh nhanh (CLI v1 vẫn giữ nguyên tương thích ngược)

```bash
python3 render_filmic_dots.py \
  --src examples/cozy_christmas_base.jpg \
  --out out/cozy_christmas_dots.png \
  --title "cozy.christmas · dec 24" \
  --subtitle "winter   sparkles 164   snow 38" \
  --file-label "cozy_christmas.js"
```
