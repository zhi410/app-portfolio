#!/usr/bin/env python3
"""更新作品集裡每個 App 的商店資料與測試數。

資料存在 docs/data/apps.json，內容寫進網站與 README 的標記之間：<!--v:KEY-->內容<!--/v-->（不要手改標記裡的文字）。
- 商店資料（每小時由 GitHub Actions 執行；網站另外會在打開時即時查一次）：App Store 公開查詢（iTunes Lookup），更新上架狀態、版本、最後更新日與「幾款上架」。
    python3 tools/update_stats.py [--dry-run]
- 測試數（各專案發版時執行，不連網）：
    python3 tools/update_stats.py --tests couplebudget 61 [--server 34] [--stats '{"migrations": 8, "tables": 11, "edge": 6}']
  --stats 的數字用標記 <!--v:migrations-couplebudget-->、tables-、edge- 放進網站或 README
新增 App：在 apps.json 加一筆 bundle，並在頁面放上對應標記。
查不到或連線失敗時保留原本資料，不會把已上架的 App 改回審核中。
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "docs/data/apps.json")
FILES = ["docs/index.html", "README.md"]
MARK = re.compile(r"<!--v:([a-z-]+)-->(.*?)<!--/v-->", re.S)
TPE = datetime.timezone(datetime.timedelta(hours=8))
ZH = "零一兩三四五六七八九十"
EN = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def zh(n): return ZH[n] if n <= 10 else str(n)
def en(n): return EN[n] if n <= 10 else str(n)


def day(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TPE).strftime("%Y-%m-%d")


def lookup(bundle):
    """已上架回 dict、還沒上架回 None、查詢失敗拋例外。"""
    url = f"https://itunes.apple.com/lookup?bundleId={bundle}&country=tw&t={int(time.time())}"  # t：Apple 會把同一個網址的結果暫存十幾個小時，每次換一個才查得到最新版
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=30) as r:
                res = json.load(r)["results"]
            break
        except Exception:
            if i == 2:
                raise
            time.sleep(5 * (i + 1))
    a = next((x for x in res if x.get("bundleId") == bundle), None)
    if a is None:
        return None
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)*", a["version"]):
        raise ValueError("版號格式異常")
    return {"id": int(a["trackId"]), "version": a["version"], "released": day(a["releaseDate"]),
            "updated": day(a["currentVersionReleaseDate"])}


def refresh(apps):
    failed = 0
    for k, a in apps.items():
        try:
            s = lookup(a["bundle"])
        except Exception as e:
            failed += 1
            print(f"⚠️ {k}：查詢失敗，保留原本資料（{e}）")
            continue
        if s:
            if not a.get("id"):
                print(f"🎉 {k}：上架了")
            a.update(s)
            print(f"{k}：{s['version']}（{s['updated']} 更新）")
        else:
            print(f"{k}：" + ("⚠️ 商店查不到，保留原本資料" if a.get("id") else "還沒上架"))
    return failed


def tests_total(a):
    t = a.get("tests") or {}
    return t.get("flutter", 0) + t.get("server", 0)


def tests_label(n):
    return f"{n // 10 * 10:,}+" if n >= 1000 else str(n)


def values(apps):
    live = sum(1 for a in apps.values() if a.get("id"))
    n, wait = len(apps), len(apps) - live
    v = {
        "lead-zh": f"{zh(n)}款 App（" + (f"{zh(live)}款上架、{zh(wait)}款審核中）" if wait else "全部上架）"),
        "lead-en": f"{en(n)} apps (" + (f"{en(live)} released, {en(wait)} in App Store review)" if wait else "all released)"),
        "count-md": f"{zh(n)}個 Flutter App。" + (f"{zh(live)}個已上架 App Store，{zh(wait)}個審核中。" if wait else "全部已上架 App Store。"),
    }
    for k, a in apps.items():
        if a.get("id"):
            y, m, d = a["updated"].split("-")
            ry, rm, _ = a["released"].split("-")
            url = f"https://apps.apple.com/tw/app/id{a['id']}"
            v[f"badge-{k}"] = (f'<span class="zh">{ry} 年 {int(rm)} 月上架 App Store</span>'
                               f'<span class="en">On the App Store since {MONTH[int(rm) - 1]} {ry}</span>')
            v[f"cta-{k}"] = f'<a class="btn pri" href="{url}" target="_blank" rel="noopener">App Store ↗</a>'
            v[f"ver-{k}"] = (f'<p class="ver" data-app="{a["id"]}"><span class="zh">App Store 目前版本 {a["version"]}・{y}/{m}/{d} 更新</span>'
                             f'<span class="en">App Store version {a["version"]} · updated {MONTH[int(m) - 1]} {int(d)}, {y}</span></p>')
            v[f"status-{k}"] = "App Store 上架"
            v[f"statuslong-{k}"] = "已上架 App Store"
            v[f"link-{k}"] = f"[{url}]({url})"
            v[f"version-{k}"] = a["version"]
        else:
            v[f"badge-{k}"] = '<span class="zh">App Store 審核中</span><span class="en">In App Store review</span>'
            v[f"cta-{k}"] = '<span class="btn off">App Store · <span class="zh">審核中</span><span class="en">in review</span></span>'
            v[f"ver-{k}"] = ""
            v[f"status-{k}"] = v[f"statuslong-{k}"] = "App Store 審核中"
            v[f"link-{k}"] = "審核中"
        t = a.get("tests")
        if t:
            v[f"tests-{k}"] = tests_label(tests_total(a))
            v[f"tests-app-{k}"] = tests_label(t["flutter"])
            v[f"tests-server-{k}"] = str(t.get("server", 0))
        for name, n in (a.get("stats") or {}).items():
            v[f"{name}-{k}"] = str(n)
    return v


def render(apps, write=True):
    v, changed = values(apps), []
    for rel in FILES + [f"{k}/README.md" for k in apps]:
        p = os.path.join(ROOT, rel)
        s = open(p, encoding="utf-8").read()
        unknown = [m.group(1) for m in MARK.finditer(s) if m.group(1) not in v]
        if unknown:
            print(f"⚠️ {rel}：不認得的標記 {unknown}，保留原文")
        new = MARK.sub(lambda m: f"<!--v:{m.group(1)}-->{v.get(m.group(1), m.group(2))}<!--/v-->", s)
        if new != s:
            changed.append(rel)
            if write:
                open(p, "w", encoding="utf-8").write(new)
    print("有變動：" + ("、".join(changed) or "沒有"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--tests", nargs=2, metavar=("APP", "N"))
    ap.add_argument("--server", type=int, help="伺服器（Deno）測試數；不帶就沿用")
    ap.add_argument("--stats", type=json.loads, help="專案數字（JSON）：migrations、tables、edge")
    args = ap.parse_args()
    apps = json.load(open(DATA, encoding="utf-8"))
    failed = 0
    if args.tests:
        k, n = args.tests[0], int(args.tests[1])
        if k not in apps or n <= 0:
            sys.exit(f"不認得的 App 或測試數不對：{k} {n}")
        t = apps[k].setdefault("tests", {})
        t["flutter"] = n
        if args.server is not None:
            t["server"] = args.server
        if args.stats:
            apps[k]["stats"] = {x: int(y) for x, y in args.stats.items()}
    else:
        failed = refresh(apps)
    if not args.dry_run:
        json.dump(apps, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        open(DATA, "a").write("\n")
    render(apps, write=not args.dry_run)
    sys.exit(1 if failed == len(apps) else 0)


if __name__ == "__main__":
    main()
