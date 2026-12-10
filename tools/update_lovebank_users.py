#!/usr/bin/env python3
"""每天更新 README 裡 LoveBank 的累計註冊使用者人數與「截至」日期。

只改寫「X,XXX+ 使用者（截至 YYYY/MM/DD）」這種帶日期標記的數字，歷史數據（例如「兩天內新增 6,000+ 使用者」）不會動。
人數來源與網站相同：Supabase 公開 RPC public_stats()（anon key 本來就公開在 docs/index.html，這裡直接從那裡讀）。
用法：python3 tools/update_lovebank_users.py [--dry-run]
"""
import datetime
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FILES = ["README.md", "lovebank/README.md"]
PATTERN = re.compile(r"[\d,]+\+ (位)?使用者（截至 \d{4}/\d{2}/\d{2}）")


def fetch():
    html = open(os.path.join(ROOT, "docs/index.html"), encoding="utf-8").read()
    url = re.search(r"fetch\('(https://[^']+/rpc/public_stats)'", html).group(1)
    key = re.search(r"'apikey':'([^']+)'", html).group(1)
    req = urllib.request.Request(url, data=b"{}", method="POST",
                                 headers={"apikey": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def label(n: int) -> str:
    return f"{n // 100 * 100:,}+"


def main() -> int:
    d = fetch()
    n = int(d.get("registered_users") or 0)
    if n < 1000:
        print("人數異常，不更新：", n)
        return 1
    ts = datetime.datetime.fromisoformat(str(d["updated_at"]).replace("Z", "+00:00"))
    day = ts.astimezone(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y/%m/%d")
    changed = 0
    for rel in FILES:
        p = os.path.join(ROOT, rel)
        s = open(p, encoding="utf-8").read()
        new = PATTERN.sub(lambda m: f"{label(n)} {m.group(1) or ''}使用者（截至 {day}）", s)
        if new != s:
            changed += 1
            if "--dry-run" not in sys.argv:
                open(p, "w", encoding="utf-8").write(new)
        print(rel, "更新" if new != s else "不變", len(PATTERN.findall(s)), "處")
    print(f"累計 {n} 人 → {label(n)}，截至 {day}；{changed} 個檔案有變動")
    return 0


if __name__ == "__main__":
    sys.exit(main())
