"""Doc man hinh tran TFT tu anh cua so (ca thanh tieu de)."""
import re, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageChops

HERE = Path(__file__).parent
TITLE = 32 / 752  # thanh tieu de tren cua so 1280x752
# Ten trang bi trong game tieng Viet -> ten model hoc. Chi "Gậy Quá Khổ" da thay tan mat, con lai theo ban dich TFT quen dung.
ITEM_VI = {"Gậy Quá Khổ": "Needlessly Large Rod", "Kiếm B.F.": "B.F. Sword", "Cung Gỗ": "Recurve Bow", "Nước Mắt Nữ Thần": "Tear Of The Goddess",
           "Giáp Lưới": "Chain Vest", "Áo Choàng Bạc": "Negatron Cloak", "Đai Khổng Lồ": "Giant's Belt", "Găng Đấu Tập": "Sparring Gloves"}
# vung chu, pixel trong cua so 1280x752
TEXT = {"stage": (473, 34, 26, 20), "level": (159, 620, 44, 19), "xp": (247, 621, 25, 17), "fight": (1005, 681, 86, 22), "goldA": (592, 620, 46, 22), "livesA": (1198, 178, 22, 18)}
NUMS = {"gold": (592, 620, 46, 22), "lives": (1198, 178, 22, 18)}
for i, x in enumerate((299, 434, 569, 703, 838)):
    TEXT[f"shop{i}"] = (x, 729, 80, 18); NUMS[f"cost{i}"] = (x + 112, 729, 15, 18); TEXT[f"costA{i}"] = (x + 112, 729, 15, 18); TEXT[f"costB{i}"] = (x + 60, 729, 68, 18)
BENCH_X = (275, 355, 435, 512, 590, 668, 745, 823, 902)
ITEM_Y = (221, 257, 293, 329, 365, 401, 437, 473, 509, 545)


def ocr(path, regions):
    if not regions: return {}
    tsv = "".join(f"{k}\t{x/1280}\t{y/752}\t{w/1280}\t{h/752}\n" for k, (x, y, w, h) in regions.items())
    p = subprocess.run([str(HERE / "helper"), "ocr", str(path)], input=tsv, capture_output=True, text=True, timeout=90)
    if p.returncode: raise RuntimeError(p.stderr.strip())
    return dict((l.split("\t") + [""])[:2] for l in p.stdout.splitlines())


def white_only(im):
    """Giu chu trang, xoa bieu tuong dong vang (mau nau) de doc so."""
    h, s, v = im.convert("HSV").split()
    return ImageChops.darker(s.point(lambda x: 255 if x < 70 else 0), v.point(lambda x: x if x > 120 else 0))


def digits(t):
    m = re.findall(r"\d+", t.replace("l", "1").replace("I", "1"))
    return int(m[-1]) if m else None  # so cuoi cung; phia truoc co the la bieu tuong doc nham


def read(path):
    im = Image.open(path).convert("RGB"); W, H = im.size
    txt = ocr(path, TEXT)
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        white_only(im).save(f.name); num = ocr(f.name, NUMS)
    stage = re.search(r"(\d)\s*-\s*(\d+)", txt.get("stage", "")); xp = re.search(r"(\d+)\s*/\s*(\d+)", txt.get("xp", ""))
    shop = []
    for i in range(5):
        n = txt.get(f"shop{i}", "").strip(" •.,'")
        votes = [c for c in (digits(txt.get(f"costA{i}", "")), digits(num.get(f"cost{i}", "")), digits(txt.get(f"costB{i}", ""))) if c and c <= 7]
        c = max(votes, key=votes.count) if votes else None
        shop.append((n, c) if n else None)
    px = lambda x, y: im.getpixel((min(W - 1, int(x * W / 1280)), min(H - 1, int(y * H / 752))))
    def bar(x):  # thanh mau xanh la phia tren dau tuong o hang cho
        hit = sum(1 for dx in range(-14, 20, 2) for y in range(496, 522) if (lambda p: p[1] > 150 and p[1] > p[0] * 1.5 and p[1] > p[2] * 1.5)(px(x + dx, y)))
        return hit >= 8
    def filled(y):
        return sum(sum(px(19 + dx, y + dy)) for dx in (-7, 0, 7) for dy in (-7, 0, 7)) / 27 > 35
    def agree(a, b):  # hai cach doc phai khop; mot cach truot thi dung cach kia
        a, b = digits(a), digits(b)
        return None if a is not None and b is not None and a != b else (a if a is not None else b)
    return {"stage": f"{stage[1]}-{stage[2]}" if stage else None, "level": digits(txt.get("level", "")), "xp": (int(xp[1]), int(xp[2])) if xp else None,
            "gold": agree(txt.get("goldA", ""), num.get("gold", "")), "lives": agree(txt.get("livesA", ""), num.get("lives", "")), "shop": shop,
            "bench": [bar(x) for x in BENCH_X], "item_slots": [filled(y) for y in ITEM_Y],
            "ready": "chi" in txt.get("fight", "").lower() and "u" in txt.get("fight", "").lower(), "raw": {**txt, **num}}


def item_name(path, slot):
    """Doc ten trang bi trong o chu hien ra khi re chuot len khay do."""
    t = ocr(path, {"n": (98, ITEM_Y[slot] - 17, 230, 20)}).get("n", "").strip()
    import difflib
    m = difflib.get_close_matches(t, ITEM_VI, 1, 0.6)
    return ITEM_VI[m[0]] if m else (t or "?")


if __name__ == "__main__":
    import sys, pprint
    pprint.pp(read(sys.argv[1]))
