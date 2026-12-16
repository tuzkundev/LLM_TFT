"""Vong lap tu choi Thu Thach Cua Ga May (PvE).

  .venv/bin/python agent.py                doc man hinh va in quyet dinh, KHONG click
  .venv/bin/python agent.py --live -n 3    dieu khien chuot that trong 3 vong

Dung khan cap: di chuyen chuot, chuyen sang app khac, hoac Ctrl+C.
Tool chi hanh dong khi thay nut "Chien Dau", nut nay chi co o che do PvE.
"""
import argparse, json, math, re, subprocess, sys, time
from pathlib import Path
from planner import COMPONENTS, UNKNOWN, Planner, State, Unit
import reader

HERE = Path(__file__).parent
MEM = HERE / "memory.json"
SYSTEM = "Bạn là huấn luyện viên TFT Set 19 cấp Thách Đấu, điều khiển tool tự chơi. Đọc trạng thái và chỉ trả lời đúng một object JSON theo yêu cầu."
ASK = ('Kế hoạch vòng chuẩn bị: tiết kiệm/lên cấp/roll, mua tướng nào trong shop, bán tướng nào ở hàng chờ, tướng nào vào sân (in), tướng nào ra hàng chờ (out), '
       'ai là carry, ghép đồ gì cho ai (items), ai đứng hàng trước (front). Nghĩ ngắn rồi trả JSON {"action": "save|level|roll", "buy": [], "sell": [], "in": [], "out": [], "carry": "", "items": {}, "front": []}.')
COMP = "Renegade Qiyana (Ekko, Evelynn, Gragas, Graves, K'Sante, Kennen, Qiyana)"  # doi mau trong README cua model
SWEEP = [(0.30, 0.62), (0.40, 0.45), (0.50, 0.60), (0.60, 0.45), (0.70, 0.62)]  # duong di nhat cau thuong


class Stop(Exception): pass


class Game:
    """Cua so TFT that."""
    def __init__(self, live): self.live, self.last, self.shot = live, None, HERE / "last.png"

    def h(self, *a):
        p = subprocess.run([str(HERE / "helper"), *map(str, a)], capture_output=True, text=True, timeout=60)
        if p.returncode: raise Stop(p.stderr.strip() or f"helper loi {p.returncode}")
        return p.stdout.split()

    def look(self):
        n, self.x, self.y, self.w, self.ht = map(int, self.h("window"))
        if abs(self.w / self.ht - 1280 / 752) > 0.005: raise Stop(f"cửa sổ {self.w}x{self.ht}; hãy để TFT ở dạng cửa sổ 1280x720")
        subprocess.run(["screencapture", "-x", "-o", f"-l{n}", str(self.shot)], check=True, timeout=30)
        return reader.read(self.shot)

    def pt(self, q):
        t = self.ht - self.w * 9 / 16
        return round(self.x + q[0] * self.w, 1), round(self.y + t + q[1] * (self.ht - t), 1)

    def act(self, cmd, *pts):
        if not self.live: return
        if self.last and math.dist(tuple(map(float, self.h("pos"))), self.last) > 12: raise Stop("bạn vừa chạm chuột")
        ps = [self.pt(q) for q in pts]
        self.h(cmd, *[v for p in ps for v in p]); self.last = ps[-1]; time.sleep(0.35)

    def item(self, i, at):
        if not self.live: return "?"
        self.act("move", at); time.sleep(0.8); self.look()
        return reader.item_name(self.shot, i)


class Memory:
    """Nho doi hinh, vi game khong hien ten tuong tren san."""
    def __init__(self): self.board, self.bench, self.carry = {}, [None] * 9, None

    @classmethod
    def load(cls):
        m = cls()
        if MEM.exists():
            d = json.loads(MEM.read_text("utf-8")); m.carry = d["carry"]
            m.board = {tuple(map(int, k.split(","))): Unit(**u) for k, u in d["board"].items()}; m.bench = [Unit(**u) if u else None for u in d["bench"]]
        return m

    def save(self):
        MEM.write_text(json.dumps({"carry": self.carry, "board": {f"{r},{c}": vars(u) for (r, c), u in self.board.items()}, "bench": [vars(u) if u else None for u in self.bench]}, ensure_ascii=False, indent=1), "utf-8")

    def reconcile(self, seen):
        out = []
        for i, s in enumerate(seen):
            if s and not self.bench[i]: self.bench[i] = Unit(UNKNOWN); out.append(f"ô {i+1}: có tướng chưa biết tên")
            elif not s and self.bench[i]: out.append(f"ô {i+1}: {self.bench[i].name} không còn ở đó"); self.bench[i] = None
        return out


def prompt(r, m, items):
    f = lambda us: ", ".join(f"{u.name} {u.star}★" + (f" [{', '.join(u.items)}]" if u.items else "") for u in us) or "không"
    hp = {3: 100, 2: 60, 1: 25}.get(r["lives"], 100)  # PvE dung mang thay cho mau
    xp = r["xp"] or (0, 0)
    return "\n".join([ASK, f"Vòng {r['stage']}. Level {r['level']} (XP {xp[0]}/{xp[1]}), vàng {r['gold']}, máu {hp}, ra sân tối đa {r['level']}.",
        *([f"Đội meta: {COMP}."] if COMP else []), f"Trên sàn: {f(m.board.values())}.", f"Hàng chờ: {f(filter(None, m.bench))}.", f"Đồ chờ: {', '.join(i for i in items if i in COMPONENTS) or 'không'}.",
        "Shop: " + (", ".join(f"{s[0]} {s[1]}v" for s in r["shop"] if s) or "trống") + "."])


def make_brain():
    from llama_cpp import Llama
    name = "tft-qwen3-0.6b-q8_0.gguf"
    path = next((p for p in (HERE / "model" / name, HERE.parent / "gguf" / name) if p.exists() and p.stat().st_size > 1_000_000), None)
    if not path: raise Stop(f"không thấy {name}; chạy `git lfs pull` ở thư mục gốc của repo")
    L = Llama(str(path), n_ctx=2048, n_gpu_layers=-1, verbose=False)
    def brain(p):
        t = L.create_chat_completion([{"role": "system", "content": SYSTEM}, {"role": "user", "content": p}], temperature=0, max_tokens=260)["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", t.split("</think>")[-1], re.S)
        try: return json.loads(m.group(0)), t.split("</think>")[0].replace("<think>", "").strip()
        except (AttributeError, ValueError): return {}, "JSON hỏng, bỏ qua lượt này"
    return brain


def valid(r): return r["ready"] and None not in (r["stage"], r["level"], r["gold"]) and all(s is None or s[1] for s in r["shop"])


def wait_ready(g, log, limit=120, not_stage=None):
    t = time.time(); bad = 0
    while time.time() - t < limit:
        r = g.look()
        if valid(r) and r["stage"] != not_stage: return r
        if r["ready"] and not valid(r):
            bad += 1
            if bad >= 4: raise Stop(f"đọc màn hình không chắc chắn: {r['raw']}")
        if not g.live: raise Stop("chưa ở lượt chuẩn bị của chế độ PvE")
        time.sleep(2)
    raise Stop(f"chờ {limit} giây không thấy lượt chuẩn bị; có thể đang ở màn chọn lõi hoặc hết trận. Ảnh: {g.shot}")


def perform(g, acts, log):
    for a in acts:
        log(f"  + {a['why']}")
        g.act("click", a["at"]) if a["type"] == "click" else g.act("drag", a["from"], a["to"])


def fill(st, P):
    """Model hay de trong o; dua tuong cho vao cho du quan."""
    out = []; on = {u.name for u in st.board.values()}
    for i in sorted((i for i, u in enumerate(st.bench) if u), key=lambda i: (st.bench[i].name == UNKNOWN, -st.bench[i].star)):
        u = st.bench[i]
        if len(st.board) >= st.level: break
        if u.name in on and u.name != UNKNOWN: continue
        rc = next((r, c) for r in (1, 0, 2, 3) for c in (3, 2, 4, 1, 5, 0, 6) if (r, c) not in st.board)
        out.append({"type": "drag", "from": P.lay["bench"][i], "to": P.hex(rc), "why": f"lấp chỗ trống: {u.name}"}); st.board[rc], st.bench[i] = u, None; on.add(u.name)
    return out


def top_up(st, P):
    """Luat du phong (khong phai model): thieu quan thi mua cho du, uu tien tuong trong doi meta roi den tuong re."""
    out = []; have = {u.name for u in [*st.board.values(), *filter(None, st.bench)]}
    wish = lambda i: (st.shop[i][0] not in (COMP or ""), st.shop[i][1])
    for i in sorted((i for i, s in enumerate(st.shop) if s), key=wish):
        waiting = len({u.name for u in st.bench if u} - {u.name for u in st.board.values()})
        n, c = st.shop[i]
        if len(st.board) + waiting >= st.level: break
        if n in have or c > st.gold or None not in st.bench: continue
        out.append({"type": "click", "at": P.lay["shop"][i], "why": f"mua {n} cho đủ quân"}); st.gold -= c; st.shop[i] = None; st.bench[st.bench.index(None)] = Unit(n); st.merge(); have.add(n)
    return out


def make_room(st, P, carry):
    """Luat du phong: hang cho con duoi 2 o trong thi ban bot tuong ngoai doi, 1 sao, khong cam do."""
    out = []
    for i in sorted((i for i, u in enumerate(st.bench) if u and u.star == 1 and not u.items and u.name != carry and u.name not in (COMP or "")), key=lambda i: st.bench[i].name != UNKNOWN):
        if st.bench.count(None) >= 2: break
        out.append({"type": "drag", "from": P.lay["bench"][i], "to": P.lay["sell_zone"], "why": f"bán {st.bench[i].name} cho trống hàng chờ"}); st.bench[i] = None
    return out


def turn(g, brain, m, P, r, log):
    if g.live:
        for q in SWEEP: g.act("rclick", q); time.sleep(1.1)
        r = wait_ready(g, log)
    for x in m.reconcile(r["bench"]): log("  ! " + x)
    items = [g.item(i, P.lay["item_bench"][i]) if f else "" for i, f in enumerate(r["item_slots"])]
    while items and not items[-1]: items.pop()
    st = State(r["level"], r["gold"], m.board, m.bench, [], items); acts = make_room(st, P, m.carry)
    if acts:
        perform(g, acts, log)
        if g.live: r = wait_ready(g, log)  # doc lai vang sau khi ban
    for k in range(6):  # toi da 5 lan doi shop moi vong
        d, why = brain(prompt(r, m, items)); log(f"[{r['stage']}] cấp {r['level']}, {r['gold']} vàng | {why}")
        P.carry = m.carry; st = State(r["level"], r["gold"], m.board, m.bench, list(r["shop"]), items)
        if k == 5 and d.get("action") == "roll": d["action"] = "save"
        acts, bad = P.plan(st, d); m.board, m.bench, m.carry = st.board, st.bench, P.carry if P.carry != UNKNOWN else None
        for b in bad: log("  x " + b)
        perform(g, acts, log)
        if not (acts and acts[-1]["why"].startswith("đổi shop")): break
        if not g.live: break
        r = wait_ready(g, log)
    shop = st.shop if not (acts and acts[-1]["why"].startswith("đổi shop")) else []
    st = State(r["level"], st.gold, m.board, m.bench, shop, items); perform(g, top_up(st, P) + fill(st, P), log); m.board, m.bench = st.board, st.bench
    if g.live:
        r2 = wait_ready(g, log)
        for x in m.reconcile(r2["bench"]): log("  ! sau khi thao tác, " + x)
        if r2["gold"] != st.gold: log(f"  ! vàng dự tính {st.gold}, thực tế {r2['gold']}")
        m.save(); log("  + Chiến Đấu"); g.act("click", P.lay["fight"])
    return r["stage"]


def run(g, brain, m, rounds, log=lambda x: print(x, flush=True)):
    P = Planner(); last = None
    for _ in range(rounds):
        last = turn(g, brain, m, P, wait_ready(g, log, not_stage=last), log)
        if not g.live: break
        time.sleep(4)
    log("xong số vòng đã đặt")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--live", action="store_true"); ap.add_argument("-n", type=int, default=3); ap.add_argument("--new", action="store_true", help="trận mới, quên đội hình cũ")
    o = ap.parse_args()
    if o.new: MEM.unlink(missing_ok=True)
    g, m = Game(o.live), Memory.load()
    try:
        brain = make_brain()
        if o.live:
            print("Bấm vào cửa sổ TFT rồi thả chuột ra. Chờ tối đa 2 phút; khi đang chạy, di chuột để dừng.", flush=True)
            for _ in range(240):
                if g.h("front") == ["1"]: break
                time.sleep(0.5)
            else: raise Stop("không thấy bạn bấm vào TFT")
            print("Thấy TFT, bắt đầu sau 3 giây.", flush=True); time.sleep(3)
        run(g, brain, m, o.n)
    except (Stop, KeyboardInterrupt) as e: print("DỪNG:", e or "Ctrl+C"); sys.exit(1)
    finally:
        if o.live: m.save()
