import email.utils
import html
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

FEED = (
    "https://www.omnycontent.com/d/playlist/"
    "289ceca7-bef3-48af-9f74-a4ba0095cab1/"
    "e0fbfba9-7a9d-4ef8-ae28-aa9200be73bf/"
    "0c388a0d-3e12-4c24-9de8-aa9200bf9219/podcast.rss"
)

DATES = [
    "01-09", "01-16", "01-23", "01-30", "02-13",
    "03-06", "03-20", "04-10", "04-17", "05-01",
    "05-08", "05-15", "07-03", "07-10", "07-17",
    "07-31", "08-07", "08-14", "08-21", "08-28",
    "09-11", "09-18", "10-09", "11-06", "11-20", "12-04",
]

UA = "iTunes/12.0 (Macintosh; Intel Mac OS X 10_15_7)"
ALBUM = "The Week Junior Show 2026"
OUT = Path("audio")
DRY = "--dry" in sys.argv


def load_feed():
    req = urllib.request.Request(FEED, headers={"User-Agent": UA})
    raw = urllib.request.urlopen(req, timeout=60).read()
    text = raw.decode("utf-8", "replace")
    by_date = {}
    for item in re.findall(r"<item>(.*?)</item>", text, re.S):
        m_t = re.search(r"<title>(.*?)</title>", item, re.S)
        m_d = re.search(r"<pubDate>(.*?)</pubDate>", item, re.S)
        m_e = re.search(r'<enclosure[^>]*url="([^"]+)"', item)
        if not (m_t and m_d and m_e):
            continue
        dt = email.utils.parsedate_to_datetime(m_d.group(1).strip())
        if dt.year != 2026:
            continue
        m_len = re.search(r'<enclosure[^>]*length="(\d+)"', item)
        by_date[dt.strftime("%m-%d")] = {
            "title": html.unescape(m_t.group(1)).strip(),
            "url": html.unescape(m_e.group(1)),
            "bytes": int(m_len.group(1)) if m_len else 0,
            "date": dt.strftime("%m-%d"),
        }
    return by_date


def download(ep, dst):
    want = ep["bytes"]
    if dst.exists() and want and abs(dst.stat().st_size - want) <= max(150000, want * 0.015):
        print("SKIP " + dst.name, flush=True)
        return True
    for attempt in range(1, 7):
        subprocess.run(
            [
                "curl", "-L", "--fail", "--retry", "3", "--retry-delay", "5",
                "--connect-timeout", "30", "--max-time", "600",
                "-A", UA, "-o", str(dst), ep["url"],
            ]
        )
        got = dst.stat().st_size if dst.exists() else 0
        if want and abs(got - want) <= max(150000, want * 0.015):
            print("OK " + dst.name + f" {got/1e6:.1f}MB try{attempt}", flush=True)
            return True
        print(f"RETRY {dst.name} got={got} want={want} try{attempt}", flush=True)
        time.sleep(5)
    return False


def tag(ep, dst, idx):
    try:
        from mutagen.id3 import ID3, TIT2, TPE1, TALB, TRCK, TDRC

        t = ID3()
        t.add(TIT2(encoding=3, text=ep["title"]))
        t.add(TPE1(encoding=3, text="Fun Kids / The Week Junior"))
        t.add(TALB(encoding=3, text=ALBUM))
        t.add(TRCK(encoding=3, text=str(idx)))
        t.add(TDRC(encoding=3, text="2026-" + ep["date"]))
        t.save(str(dst), v2_version=3)
    except Exception as exc:
        print(f"TAG-FAIL {dst.name}: {exc}", flush=True)


def main():
    by_date = load_feed()
    plan = []
    for i, d in enumerate(DATES, start=1):
        ep = by_date.get(d)
        if not ep:
            print(f"MISSING date {d}", flush=True)
            continue
        ep["code"] = f"W{i:02d}"
        plan.append(ep)

    print(f"matched {len(plan)}/{len(DATES)} episodes, "
          f"{sum(e['bytes'] for e in plan)/1e6:.1f} MB", flush=True)

    if DRY:
        for e in plan:
            print(f"  {e['code']} {e['date']} {e['bytes']/1e6:5.1f}MB {e['title'][:60]}")
        return

    OUT.mkdir(exist_ok=True)
    ok, fail = [], []
    for ep in plan:
        dst = OUT / f"{ep['code']}.mp3"
        if download(ep, dst):
            tag(ep, dst, int(ep["code"][1:]))
            ok.append(ep["code"])
        else:
            fail.append(ep["code"])

    lines = [
        "The Week Junior Show 2026 · 下载完成清单",
        f"成功 {len(ok)} 集 / 失败 {len(fail)} 集",
        "",
        "编号  日期    状态  标题",
        "-" * 72,
    ]
    for ep in plan:
        mark = "OK" if ep["code"] in ok else "XX"
        lines.append(f"{ep['code']}  {ep['date']}  {mark}  {ep['title']}")
    if fail:
        lines += ["", "失败：" + ", ".join(fail)]
    (OUT / "list.txt").write_text("\n".join(lines), encoding="utf-8")
    json.dump({"ok": ok, "fail": fail}, open("done.json", "w", encoding="utf-8"), indent=1)
    print(f"DONE ok={len(ok)} fail={len(fail)}", flush=True)


if __name__ == "__main__":
    main()
