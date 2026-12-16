# tft_control

Công cụ thử nghiệm: đọc màn hình TFT trên macOS, hỏi model TFT-Qwen3-0.6B, lọc lệnh sai luật rồi đổi thành thao tác chuột. Chỉ dành cho **Thử Thách Của Gà Máy** (PvE, chơi một mình).

> Tự động hoá trận online có thể vi phạm điều khoản của Riot và khiến tài khoản bị phạt. Bạn tự chịu rủi ro khi dùng.

## Trạng thái

| Phần | Trạng thái |
|---|---|
| Đọc vòng, cấp, vàng, mạng, shop, hàng chờ | Đúng trên cửa sổ thật ở vòng 1-2 |
| Chế độ không click | Chạy được trên trận thật |
| Vòng lặp và bộ lọc lệnh | Chạy được trong trận giả lập |
| Tự click (`--live`) | **Chưa hoàn thành được vòng nào trong game** |

## Cài đặt

Cần macOS, Xcode Command Line Tools, Python 3.12 và [uv](https://docs.astral.sh/uv/). Ở thư mục gốc của repo:

```bash
git lfs pull --include="gguf/*"
cd tft_control
swiftc -O helper.swift -o helper
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Ứng dụng chạy lệnh (ví dụ Terminal) cần quyền Screen Recording; chế độ `--live` cần thêm Accessibility.

## Dùng

Để TFT tiếng Việt ở dạng cửa sổ 1280x720, vào lượt chuẩn bị của trận Gà Máy.

```bash
.venv/bin/python agent.py               # đọc màn hình và in quyết định, không click
.venv/bin/python agent.py --live -n 1   # điều khiển chuột trong 1 vòng (thử nghiệm)
```

Thêm `--new` khi bắt đầu trận mới. Dừng khẩn cấp: di chuột, chuyển sang app khác, hoặc Ctrl+C.

## Các file

| File | Việc |
|---|---|
| `agent.py` | Vòng lặp, trí nhớ đội hình, luật dự phòng |
| `planner.py` | Lọc lệnh sai luật, đổi JSON thành click và kéo |
| `reader.py` | Đọc chữ và trạng thái từ ảnh cửa sổ |
| `helper.swift` | Tìm cửa sổ, nhận chữ (Vision), điều khiển chuột |
| `layout.json` | Toạ độ đo trên patch 19.1 |

## Giới hạn đã biết

- Ở lần thử `--live`, tool im lặng khoảng 1 phút sau khi chụp màn hình; chưa rõ nguyên nhân.
- Chưa xử lý màn chọn lõi và các màn lạ.
- Game không hiện tên tướng trên sân, nên tướng rơi ra từ cầu thưởng được ghi là "Chưa rõ".
- Tên trang bị tiếng Việt mới xác nhận "Gậy Quá Khổ"; công thức đồ lấy theo các mùa trước.
- Đội hình đang cố định là Renegade Qiyana (biến `COMP` trong `agent.py`).
