# -*- coding: utf-8 -*-
"""在 GitHub Actions 上抓取 Stuff You Should Know 2026 年科普精选 69 集。
诊断信息写进 audio/_status.txt 并随每次提交推送，失败也能远程查看。
"""
import os, re, sys, shutil, subprocess, time, traceback, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

FEED = ("https://www.omnycontent.com/d/playlist/"
        "e73c998e-6e60-432f-8610-ae210140c5b1/"
        "a91018a4-ea4f-4130-bf55-ae270180c327/"
        "44710ecc-10bb-48d1-93c7-ae270180c33e/podcast.rss")
YEAR = "2026"
OUT = "audio"
STAT = os.path.join(OUT, "_status.txt")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

SEL = [
    ('how chaos theory changed the universe', '混沌理论：天气为什么算不准'),
    ('how global warming works', '温室效应到底怎么运作'),
    ('how xrays work', 'X 光怎么看见骨头'),
    ('elastics where god and science smooch', '弹性的物理'),
    ('can nuclear fusion reactors save the world', '核聚变能不能救世界'),
    ('how occams razor works', '奥卡姆剃刀：最简单的解释'),
    ('how big bang theory works with neil degrasse tyson', '大爆炸，嘉宾是尼尔·泰森'),
    ('how the scientific method works', '科学方法是怎么来的'),
    ('legs legs legs the periodic table', '元素周期表'),
    ('how lasers work', '激光'),
    ('keeping time', '人类怎么计时'),
    ('asteroooooid defense', '小行星撞地球怎么防'),
    ('kola the worlds deepest hole', '地球最深的那个洞'),
    ('short stuff weather balloons', '气象气球飞上去干嘛'),
    ('short stuff how much does a cloud weigh', '一朵云有多重'),
    ('caterpillars natures magicians', '毛毛虫怎么变蝴蝶'),
    ('butterflies caterpillars with wings', '蝴蝶'),
    ('how snails work', '蜗牛'),
    ('the fascinating history of dandelions', '蒲公英'),
    ('whats permaculture all about', '永续农业'),
    ('honey natures wonder sugar', '蜂蜜为什么不会坏'),
    ('squirrels ahoy', '松鼠'),
    ('short stuff brownheaded cowbird', '巢寄生的牛鹂'),
    ('short stuff why do kangaroos hop', '袋鼠为什么要跳'),
    ('eels alive', '鳗鱼的一生'),
    ('selects plant migration', '植物也会迁徙'),
    ('selects mangroves natures best tree', '红树林'),
    ('short stuff sardines', '沙丁鱼'),
    ('the world needs more manatees', '海牛'),
    ('selects gobble gobble turkeys', '火鸡'),
    ('selects wasps not as cute as bees', '黄蜂其实很重要'),
    ('save the whales', '为什么要救鲸鱼'),
    ('how to drink a trees blood', '枫糖是怎么从树里来的'),
    ('beans and rice feeds the world', '豆子加米饭养活世界'),
    ('can regenerative farming save the planet', '再生农业'),
    ('wetlands wetlands wetlands', '湿地为什么重要'),
    ('composting natures most interesting process', '堆肥'),
    ('short stuff cherry blossoms', '樱花'),
    ('short stuff rain barrels', '接雨水'),
    ('selects the truth behind cagefree and freerange', '散养鸡蛋的真相'),
    ('how sneezing works', '打喷嚏'),
    ('short stuff wisdom teeth', '智齿为什么没用还疼'),
    ('short stuff knuckle cracking', '掰手指会不会得关节炎'),
    ('badumbum goes your heart', '心跳的声音'),
    ('protein yes but how much', '蛋白质吃多少才够'),
    ('short stuff fear of needles', '为什么怕打针'),
    ('selects how narcolepsy works', '发作性睡病'),
    ('selects how fever dreams work', '发烧为什么会做怪梦'),
    ('selects the skinny on lyme disease', '莱姆病与蜱虫'),
    ('selects how dopamine works', '多巴胺'),
    ('how cognitive biases work', '认知偏差'),
    ('how crowds work', '人群为什么会失控'),
    ('how boredom works', '无聊有什么用'),
    ('our big fat dream episode', '人为什么会做梦'),
    ('short stuff color psychology', '颜色心理学'),
    ('short stuff why does it feel good to be scared', '为什么害怕会爽'),
    ('data centers cant live with em cant live without em', '数据中心'),
    ('the magnificent golden gate bridge', '金门大桥怎么建的'),
    ('short stuff jeddah tower', '世界第一高楼'),
    ('some silly inventions that became wildly popular', '改变世界的蠢发明'),
    ('rope yeah rope', '绳子'),
    ('sign language interpreters coolest job', '手语翻译'),
    ('short stuff currency symbols', '货币符号 $ ¥ € 的来历'),
    ('mermaids not a real thing', '美人鱼为什么不存在'),
    ('dragons as real as mermaids', '龙是怎么被想出来的'),
    ('will we find evidence of aliens by their engineering projects', '找外星人要看工程痕迹'),
    ('whats the deal with blue people', '蓝皮肤的人：一种真实遗传病'),
    ('what is collective hysteria', '集体癔症'),
    ('the story of the nuclear boy scout', '那个在自家后院造核反应堆的少年'),
]

PREFIX = ("the stuff you should know doin science playlist:",
          "sysk gets weird playlist:", "sysk doin science playlist:")


def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    try:
        with open(STAT, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def norm(t):
    s = t.lower().replace("\u2019", "").replace("'", "")
    for p in PREFIX:
        if p in s:
            s = s.split(p, 1)[1]
            break
    s = "".join(c for c in s if c.isalnum() or c == " ")
    return re.sub(r"\s+", " ", s).strip()


def safe(name):
    low = name.lower().replace("\u2019", "")
    for p in PREFIX:
        if p in low:
            name = name[len(p):].lstrip(" :")
            break
    name = re.sub(r'[\\/:*?"<>|]', "", name).replace("\n", " ")
    return re.sub(r"\s+", " ", name).strip()[:80]


def git(*args):
    return subprocess.run(["git"] + list(args), capture_output=True, text=True)


def commit_push(msg):
    git("add", "-A", OUT)
    c = git("commit", "-m", msg)
    if c.returncode != 0 and "nothing to commit" not in (c.stdout + c.stderr):
        log("commit 异常: %s" % (c.stderr.strip()[:160]))
    p = git("push")
    if p.returncode != 0:
        log("push 失败: %s" % (p.stderr.strip()[:200]))
        return False
    return True


def collect():
    req = urllib.request.Request(FEED, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r:
        code = r.status
        raw = r.read()
    log("feed HTTP %s, %d 字节" % (code, len(raw)))
    ch = ET.fromstring(raw).find("channel")
    order = {k: i for i, (k, _) in enumerate(SEL, 1)}
    cn = dict(SEL)
    rows = []
    for it in ch.findall("item"):
        pd = (it.findtext("pubDate") or "").strip()
        if YEAR not in pd:
            continue
        en = it.find("enclosure")
        if en is None:
            continue
        k = norm((it.findtext("title") or "").strip())
        if k not in order:
            continue
        try:
            dt = parsedate_to_datetime(pd).strftime("%Y-%m-%d")
        except Exception:
            continue
        rows.append(dict(idx=order[k], t=(it.findtext("title") or "").strip(),
                         cn=cn[k], dt=dt, url=en.get("url"),
                         size=int(en.get("length") or 0)))
    rows.sort(key=lambda r: r["idx"])
    for r in rows:
        r["file"] = "%02d-%s-%s.mp3" % (r["idx"], r["dt"], safe(r["t"]))
    return rows


def try_curl(r, dst):
    exe = shutil.which("curl") or "/usr/bin/curl"
    try:
        p = subprocess.run([exe, "-sS", "-L", "--fail", "--retry", "2", "--retry-delay", "2",
                            "--max-time", "900", "-A", UA, "-o", dst,
                            "-w", "%{http_code}", r["url"]],
                           capture_output=True, text=True, timeout=1000)
        code = (p.stdout or "").strip().split("\n")[-1][:8]
        return p.returncode == 0, "curl rc=%d http=%s %s" % (
            p.returncode, code, (p.stderr or "").strip().replace("\n", " ")[:120])
    except Exception as ex:
        return False, "curl 异常 %s" % str(ex)[:120]


def try_urllib(r, dst):
    try:
        req = urllib.request.Request(r["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=600) as resp, open(dst, "wb") as f:
            shutil.copyfileobj(resp, f, 1 << 18)
        return True, "urllib ok"
    except Exception as ex:
        return False, "urllib 异常 %s" % str(ex)[:120]


def real_url(u):
    """剥掉 podtrac / pscrb 的广告跳转前缀，直取 traffic.omny.fm 的真实地址。"""
    if "traffic.omny.fm/" in u:
        tail = u.split("traffic.omny.fm/", 1)[1]
        return "https://traffic.omny.fm/" + tail, True
    return u, False


def fetch(r):
    dst = os.path.join(OUT, r["file"] + ".part")
    notes = []
    direct, stripped = real_url(r["url"])
    targets = [(direct, stripped)]
    if stripped:
        targets.append((r["url"], False))
    for u, is_direct in targets:
        r["url"] = u
        for name, fn in (("curl", try_curl), ("urllib", try_urllib)):
            if os.path.exists(dst):
                os.remove(dst)
            ok, note = fn(r, dst)
            notes.append(("直连 " if is_direct else "原链 ") + note)
            if ok and os.path.exists(dst) and os.path.getsize(dst) > 1_000_000:
                sz = os.path.getsize(dst)
                if r["size"] and sz < r["size"] * 0.5:
                    notes.append("疑似不完整 %d/%d" % (sz, r["size"]))
                    os.remove(dst)
                    continue
                os.replace(dst, os.path.join(OUT, r["file"]))
                return True, "%.1fMB" % (sz / 1e6), notes
    if os.path.exists(dst):
        os.remove(dst)
    return False, "", notes


def main():
    os.makedirs(OUT, exist_ok=True)
    git("config", "user.name", "audio-bot")
    git("config", "user.email", "audio-bot@users.noreply.github.com")
    git("config", "--local", "http.postBuffer", "2147483648")
    log("=== 启动 python %s" % sys.version.split()[0])
    du = shutil.disk_usage("/")
    log("磁盘剩余 %.1fGB" % (du.free / 1e9))

    try:
        rows = collect()
    except Exception:
        log("collect 失败:\n%s" % traceback.format_exc()[:900])
        commit_push("diag: collect failed")
        return

    total = sum(r["size"] for r in rows)
    log("匹配 %d / %d 集，合计 %.2f GB" % (len(rows), len(SEL), total / 1e9))
    if len(rows) < len(SEL) * 0.9:
        log("匹配数不足 90%，中止（不删除已有文件）")
        commit_push("diag: match %d/%d" % (len(rows), len(SEL)))
        return

    keep = set(r["file"] for r in rows)
    ok = 0
    fails = []
    cleaned = False
    for n, r in enumerate(rows, 1):
        have = os.path.join(OUT, r["file"])
        if os.path.exists(have) and os.path.getsize(have) > 1_000_000:
            ok += 1
            log("%02d/%d SKIP 已存在 %.1fMB" % (n, len(rows), os.path.getsize(have) / 1e6))
            continue
        good, note, notes = fetch(r)
        if good:
            ok += 1
            if not cleaned:
                cleaned = True
                for f in os.listdir(OUT):
                    if f.endswith(".mp3") and f not in keep:
                        os.remove(os.path.join(OUT, f))
            log("%02d/%d OK  %s  %s" % (n, len(rows), note, r["file"]))
        else:
            fails.append(r["file"])
            log("%02d/%d FAIL %s  :: %s" % (n, len(rows), r["file"], " | ".join(notes)))
        if n % 4 == 0:
            commit_push("audio: %d/%d" % (ok, n))

    with open(os.path.join(OUT, "list.txt"), "w", encoding="utf-8-sig") as f:
        f.write("Stuff You Should Know 2026 · 科普精选（适合 10 岁）\n\n")
        for r in rows:
            f.write("%02d  %s  %s  （%s）\n" % (r["idx"], r["dt"], r["cn"], r["t"]))
    with open(os.path.join(OUT, "files.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(r["file"] for r in rows if r["file"] not in fails))
    log("完成：成功 %d / %d，失败 %d" % (ok, len(rows), len(fails)))
    if fails:
        log("失败清单: %s" % ", ".join(fails[:10]))
    commit_push("audio: 完成 %d/%d" % (ok, len(rows)))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("顶层异常:\n%s" % traceback.format_exc()[:1200])
        commit_push("diag: crash")
        raise
