# -*- coding: utf-8 -*-
"""在 GitHub Actions 上抓取 Stuff You Should Know 2026 年科普精选 69 集。
本地验证：python run.py --dry（只解析、不下载）
"""
import os, re, sys, time, shutil, subprocess, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor

FEED = ("https://www.omnycontent.com/d/playlist/"
        "e73c998e-6e60-432f-8610-ae210140c5b1/"
        "a91018a4-ea4f-4130-bf55-ae270180c327/"
        "44710ecc-10bb-48d1-93c7-ae270180c33e/podcast.rss")
YEAR = "2026"
TMP = "_dl"
OUT = "audio"
BATCH = 8
UA = "Mozilla/5.0 (compatible; podcast-fetch/1.0)"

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


def collect():
    req = urllib.request.Request(FEED, headers={"User-Agent": UA})
    raw = urllib.request.urlopen(req, timeout=300).read()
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


def dl(r, tries=4):
    dst = os.path.join(TMP, r["file"])
    for k in range(tries):
        try:
            req = urllib.request.Request(r["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=600) as resp, open(dst, "wb") as f:
                while True:
                    b = resp.read(1 << 18)
                    if not b:
                        break
                    f.write(b)
            sz = os.path.getsize(dst)
            if sz > 1_000_000 and (r["size"] == 0 or abs(sz - r["size"]) < r["size"] * 0.2):
                print("OK   %s %.1fMB" % (r["file"], sz / 1e6), flush=True)
                return True
            os.remove(dst)
        except Exception as ex:
            if os.path.exists(dst):
                os.remove(dst)
            if k == tries - 1:
                print("FAIL %s :: %s" % (r["file"], str(ex)[:100]), flush=True)
        time.sleep(3 + k * 4)
    return False


def git(*args):
    subprocess.run(["git"] + list(args), check=True)


def main():
    dry = "--dry" in sys.argv
    rows = collect()
    total = sum(r["size"] for r in rows) / 1e9
    print("选中 %d / %d 集，合计 %.2f GB" % (len(rows), len(SEL), total), flush=True)
    for r in rows:
        print("  %s" % r["file"], flush=True)
    if dry:
        return
    if len(rows) < len(SEL) * 0.9:
        raise SystemExit("匹配不足 90%（%d/%d），中止" % (len(rows), len(SEL)))

    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP, exist_ok=True)
    ok = 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for good in ex.map(dl, rows):
            ok += 1 if good else 0
    print("下载成功 %d/%d" % (ok, len(rows)), flush=True)
    if ok < len(rows) * 0.85:
        raise SystemExit("成功数不足 85%（%d/%d），不改动 audio/" % (ok, len(rows)))

    git("config", "user.name", "audio-bot")
    git("config", "user.email", "audio-bot@users.noreply.github.com")
    git("config", "--local", "http.postBuffer", "2147483648")

    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "list.txt"), "w", encoding="utf-8-sig") as f:
        f.write("Stuff You Should Know 2026 · 科普精选（适合 10 岁）\n\n")
        for r in rows:
            f.write("%02d  %s  %s  （%s）\n" % (r["idx"], r["dt"], r["cn"], r["t"]))
    with open(os.path.join(OUT, "files.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(r["file"] for r in rows))

    done = 0
    for start in range(0, len(rows), BATCH):
        for r in rows[start:start + BATCH]:
            src = os.path.join(TMP, r["file"])
            if os.path.exists(src):
                shutil.move(src, os.path.join(OUT, r["file"]))
                done += 1
        git("add", "-A", OUT)
        try:
            git("commit", "-m", "audio: batch %02d-%02d (%d files)" % (start + 1, start + BATCH, done))
        except subprocess.CalledProcessError:
            pass
        for attempt in range(3):
            try:
                git("push")
                break
            except subprocess.CalledProcessError as ex:
                print("push 失败，重试 %d: %s" % (attempt + 1, ex), flush=True)
                time.sleep(15)
                subprocess.run(["git", "pull", "--rebase", "--no-edit"], check=False)
        print("已推送 %d 个文件" % done, flush=True)

    shutil.rmtree(TMP, ignore_errors=True)
    print("全部完成：%d 个文件" % done, flush=True)


if __name__ == "__main__":
    main()
