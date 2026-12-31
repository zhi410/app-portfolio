#!/usr/bin/env python3
"""Discord 通知與日報的頭貼直接讀 docs/img/icon-<app>.png（各 App 的 Edge Functions 寫死這個網址）。

網頁本身用 WebP，所以這些 PNG 看起來像沒人用，但不能刪、不能改名、不能轉檔：2026-12-30 刪掉後，通知頭貼全部不見。
"""
import os
import sys

IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../docs/img")
APPS = ["lovebank", "warmwage", "clearpath", "familybank", "couplebudget", "haohaozu"]


def is_png(path):
    if not os.path.exists(path):
        return False
    with open(path, "rb") as f:
        return f.read(8) == b"\x89PNG\r\n\x1a\n"


bad = [f"icon-{a}.png" for a in APPS if not is_png(os.path.join(IMG, f"icon-{a}.png"))]
if bad:
    sys.exit("❌ Discord 通知頭貼用的圖不見了：" + "、".join(bad) + "（從 git 紀錄還原，不要刪）")
print("通知頭貼圖片都在")
