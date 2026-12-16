"""Doi ke hoach JSON cua model thanh thao tac chuot, bo lenh sai luat.

Chi TAO danh sach thao tac; module nay khong click gi ca.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

ROWS, COLS, BENCH = 4, 7, 9
UNKNOWN = "Chưa rõ"

S, BOW, ROD, TEAR = "B.F. Sword", "Recurve Bow", "Needlessly Large Rod", "Tear Of The Goddess"
VEST, CLOAK, BELT, GLOVE = "Chain Vest", "Negatron Cloak", "Giant's Belt", "Sparring Gloves"
# Cong thuc theo cac mua truoc; can doi chieu lai voi Set 19.
RECIPES = {
    "Infinity Edge": (S, GLOVE), "Deathblade": (S, S), "Bloodthirster": (S, CLOAK), "Giant Slayer": (S, BOW),
    "Hextech Gunblade": (S, ROD), "Spear of Shojin": (S, TEAR), "Edge of Night": (S, VEST), "Sterak's Gage": (S, BELT),
    "Guinsoo's Rageblade": (BOW, ROD), "Titan's Resolve": (BOW, VEST), "Last Whisper": (BOW, GLOVE),
    "Nashor's Tooth": (BOW, BELT), "Red Buff": (BOW, BOW), "Rabadon's Deathcap": (ROD, ROD),
    "Archangel's Staff": (ROD, TEAR), "Crownguard": (ROD, VEST), "Ionic Spark": (ROD, CLOAK),
    "Morellonomicon": (ROD, BELT), "Jeweled Gauntlet": (ROD, GLOVE), "Blue Buff": (TEAR, TEAR),
    "Protector's Vow": (TEAR, VEST), "Adaptive Helm": (TEAR, CLOAK), "Spirit Visage": (TEAR, BELT),
    "Hand Of Justice": (TEAR, GLOVE), "Bramble Vest": (VEST, VEST), "Gargoyle Stoneplate": (VEST, CLOAK),
    "Sunfire Cape": (VEST, BELT), "Steadfast Heart": (VEST, GLOVE), "Dragon's Claw": (CLOAK, CLOAK),
    "Evenshroud": (CLOAK, BELT), "Quicksilver": (CLOAK, GLOVE), "Warmog's Armor": (BELT, BELT),
    "Striker's Flail": (BELT, GLOVE), "Thief's Gloves": (GLOVE, GLOVE),
}
COMPONENTS = {S, BOW, ROD, TEAR, VEST, CLOAK, BELT, GLOVE}


@dataclass
class Unit:
    name: str
    star: int = 1
    items: list = field(default_factory=list)


@dataclass
class State:
    level: int
    gold: int
    board: dict  # (row, col) -> Unit, row 0 la hang truoc
    bench: list  # BENCH o, moi o la Unit hoac None
    shop: list   # 5 o, moi o la (ten, gia) hoac None
    items: list  # do dang cho, dung thu tu o

    def merge(self):
        """Game gop 3 tuong giong nhau ngay khi mua: giu con tren san (neu co), khong thi con dau hang cho."""
        while True:
            g = {}
            for u in [*self.board.values(), *filter(None, self.bench)]:
                if u.name != UNKNOWN and u.star < 3: g.setdefault((u.name, u.star), []).append(u)
            us = next((v for v in g.values() if len(v) >= 3), None)
            if not us: return
            us[0].star += 1; us[0].items = [i for u in us[:3] for i in u.items][:3]
            for k in [k for k, u in self.board.items() if any(u is x for x in us[1:3])]: del self.board[k]
            for i, u in enumerate(self.bench):
                if any(u is x for x in us[1:3]): self.bench[i] = None


class Planner:
    def __init__(self, layout=None):
        self.lay = layout or json.loads((Path(__file__).parent / "layout.json").read_text("utf-8"))
        self.carry = None  # khoa carry giua cac vong

    def hex(self, rc):
        return self.lay["board"][rc[0]][rc[1]]

    def plan(self, st, d):
        """Tra ve (actions, rejected). Trang thai st duoc cap nhat theo tung thao tac."""
        acts, bad = [], []
        L = self.lay
        click = lambda why, at: acts.append({"type": "click", "at": at, "why": why})
        drag = lambda why, a, b: acts.append({"type": "drag", "from": a, "to": b, "why": why})
        names = lambda k: [x for x in (d.get(k) or []) if isinstance(x, str)]
        on_bench = lambda n: next((i for i, u in enumerate(st.bench) if u and u.name == n), None)
        on_board = lambda n: next((rc for rc, u in st.board.items() if u.name == n), None)
        free = lambda: next((i for i, u in enumerate(st.bench) if u is None), None)

        for n in names("sell"):
            i = on_bench(n)
            if i is None: bad.append(f"bán {n}: không ở hàng chờ")
            elif n in names("in") or n in (self.carry, d.get("carry")): bad.append(f"bán {n}: tướng đang cần dùng")
            elif st.bench[i].items: bad.append(f"bán {n}: đang cầm đồ")
            else:
                drag(f"bán {n}", L["bench"][i], L["sell_zone"]); st.bench[i] = None

        for n in names("buy"):
            k = next((i for i, s in enumerate(st.shop) if s and s[0] == n), None)
            if k is None: bad.append(f"mua {n}: không có trong shop")
            elif st.shop[k][1] > st.gold: bad.append(f"mua {n}: thiếu vàng")
            elif free() is None and sum(u.name == n and u.star == 1 for u in [*st.board.values(), *st.bench]) < 2: bad.append(f"mua {n}: hàng chờ đầy")
            else:
                click(f"mua {n}", L["shop"][k]); st.gold -= st.shop[k][1]; st.shop[k] = None
                if free() is None: st.bench.append(Unit(n)); st.merge(); st.bench.pop()  # con thu 3 gop sao ngay
                else: st.bench[free()] = Unit(n); st.merge()

        if d.get("action") == "level":
            if st.gold >= 4: click("mua XP", L["buy_xp"]); st.gold -= 4
            else: bad.append("mua XP: thiếu vàng")

        front = set(names("front"))
        ins = []
        for n in dict.fromkeys(names("in")):
            if on_board(n) is not None: bad.append(f"vào sân {n}: đã ở trên sàn")
            elif on_bench(n) is None: bad.append(f"vào sân {n}: không ở hàng chờ")
            else: ins.append(n)
        outs = []
        for n in dict.fromkeys(names("out")):
            if on_board(n) is None: bad.append(f"ra sân {n}: không ở trên sàn")
            elif n in (self.carry, d.get("carry")): bad.append(f"ra sân {n}: là carry")
            else: outs.append(n)
        for n in ins:
            i = on_bench(n)
            if outs:  # keo de len tuong khac = doi cho trong mot cu keo
                o = outs.pop(0); rc = on_board(o)
                drag(f"đổi {n} ↔ {o}", L["bench"][i], self.hex(rc))
                st.board[rc], st.bench[i] = st.bench[i], st.board[rc]
            elif len(st.board) < st.level:
                rows = (0, 1, 2, 3) if n in front else (3, 2, 1, 0)
                rc = next((r, c) for r in rows for c in (3, 2, 4, 1, 5, 0, 6) if (r, c) not in st.board)
                drag(f"đưa {n} vào sân", L["bench"][i], self.hex(rc))
                st.board[rc], st.bench[i] = st.bench[i], None
            else: bad.append(f"vào sân {n}: đã đủ {st.level} quân")
        for o in outs:
            bad.append(f"ra sân {o}: không có tướng thay, giữ lại cho đủ quân")

        want = d.get("carry")
        if self.carry and on_board(self.carry) is not None:
            if want != self.carry: bad.append(f"carry {want}: đang khoá {self.carry}")
        elif want and on_board(want) is not None: self.carry = want
        elif want: bad.append(f"carry {want}: không ở trên sàn")

        builds = d.get("items") if isinstance(d.get("items"), dict) else {}
        for n, its in builds.items():
            rc = on_board(n)
            if rc is None: bad.append(f"đồ cho {n}: không ở trên sàn"); continue
            u = st.board[rc]; have = list(u.items)
            for it in its if isinstance(its, list) else []:
                if it in have: have.remove(it); continue
                need = [it] if it in st.items else list(RECIPES.get(it, ()))
                pool = list(st.items)
                try:
                    if not need: raise ValueError
                    for c in need: pool.remove(c)
                except ValueError: bad.append(f"ghép {it} cho {n}: thiếu mảnh"); continue
                if len(u.items) >= 3: bad.append(f"ghép {it} cho {n}: đã đủ 3 món"); continue
                # mot manh le se tu ghep voi manh le khac dang co tren tuong
                if any(x in COMPONENTS for x in u.items): bad.append(f"ghép {it} cho {n}: tướng đang có mảnh lẻ"); continue
                for c in need:
                    j = st.items.index(c)
                    if j >= len(L["item_bench"]): bad.append(f"ghép {it}: ô đồ {j} ngoài layout"); break
                    drag(f"{c} → {n} ({it})", L["item_bench"][j], self.hex(rc)); st.items.pop(j)
                u.items.append(it)

        if d.get("action") == "roll":
            if st.gold >= 2: click("đổi shop 1 lần, rồi đọc lại màn hình", L["reroll"]); st.gold -= 2
            else: bad.append("đổi shop: thiếu vàng")
        return acts, bad


def overlay(acts, path, image=None, w=1280, h=720):
    """Ve cac thao tac len anh chup (hoac nen trong) thanh file SVG."""
    from html import escape
    p = lambda a: (a[0] * w, a[1] * h)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="13">',
         '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#f5b83d"/></marker></defs>',
         f'<rect width="{w}" height="{h}" fill="#182030"/>']
    if image:
        import base64
        kind = "png" if str(image).endswith("png") else "jpeg"
        o.append(f'<image width="{w}" height="{h}" href="data:image/{kind};base64,{base64.b64encode(Path(image).read_bytes()).decode()}"/>')
    for n, a in enumerate(acts, 1):
        x, y = p(a["at"] if a["type"] == "click" else a["from"])
        if a["type"] == "drag":
            x2, y2 = p(a["to"])
            o.append(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="#f5b83d" stroke-width="2" marker-end="url(#a)"/>')
        o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="11" fill="{"#3fa7ff" if a["type"] == "click" else "#f5b83d"}"/><text x="{x:.0f}" y="{y+4:.0f}" text-anchor="middle">{n}</text>')
        o.append(f'<text x="16" y="{16 + n * 18}" fill="#fff">{n}. {escape(a["why"])}</text>')
    Path(path).write_text("\n".join(o + ["</svg>"]), "utf-8")
