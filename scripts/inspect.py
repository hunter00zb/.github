#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hunter 名下 GitHub 仓库规范巡检（只读）

用法：
    python3 scripts/inspect.py                 # 巡检所有仓库
    python3 scripts/inspect.py repo1 repo2     # 只巡检指定仓库

依赖：gh CLI 已登录（gh auth login）
检查项：① README 版本章节位置 ② 敏感信息 ③ 不该上传的文件 ④ 历史是否被改写
"""
import base64, json, re, subprocess, sys, urllib.parse, urllib.request

H = "## 版本迭代说明 / Changelog"
API = "https://api.github.com"
TOKEN = subprocess.check_output(["gh", "auth", "token"], text=True).strip()
ME = json.loads(subprocess.check_output(["gh", "api", "user"], text=True))["login"]

TEXT_EXT = {".md", ".py", ".js", ".ts", ".json", ".yml", ".yaml", ".sh", ".toml", ".txt",
            ".html", ".css", ".swift", ".cfg", ".ini", ".plist", ".xml", ".gradle", ".properties"}
RISK_EXT = {".log", ".bak", ".tmp", ".env", ".pem", ".key", ".p12", ".pfx", ".sqlite", ".db",
            ".zip", ".rar", ".7z", ".dmg", ".exe", ".iso"}
RISK_NAME = re.compile(r"(总结报告|过程稿|草稿|backup|个人笔记|临时|\.old$)", re.I)
ALLOW_IP = {"127.0.0.1", "0.0.0.0", "255.255.255.255", "1.0.0.1", "8.8.8.8"}
PAT = [
    ("路径含用户名", re.compile(r"/Users/(?!your\b|<)[A-Za-z0-9._-]+")),
    ("IP", re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")),
    ("MAC", re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("邮箱", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(?:com|cn|net|org|edu|gov|io|co|me|info|xyz|top|tech|dev|app)\b", re.I)),
    ("疑似密钥", re.compile(r"\b(?:sk-|ghp_|gho_|ghs_|xox[baprs]-|AKIA)[A-Za-z0-9_/-]{16,}\b")),
]


def api(path):
    req = urllib.request.Request(API + path, headers={
        "Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json", "User-Agent": "spec-inspect"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode())


def check_readme(owner, repo):
    try:
        d = api(f"/repos/{owner}/{repo}/contents/README.md")
        t = base64.b64decode(d["content"]).decode("utf-8", "ignore")
    except Exception:
        return False, "无 README.md"
    heads = [m.group(0).strip() for m in re.finditer(r"^##\s+.*$", t, re.M)]
    if H not in heads:
        return False, "缺少章节"
    i = heads.index(H)
    lic = next((k for k, h in enumerate(heads) if ("License" in h or "许可证" in h)), None)
    if lic is None:
        return False, "缺少 License 章节"
    if i != lic - 1:
        return False, f"位置错（其后为「{heads[i+1]}」）"
    return True, "第 %d 行" % (t[:t.index(H)].count("\n") + 1)


def check_repo(owner, repo):
    info = api(f"/repos/{owner}/{repo}")
    tree = api(f"/repos/{owner}/{repo}/git/trees/{info['default_branch']}?recursive=1")
    blobs = [n for n in tree.get("tree", []) if n["type"] == "blob"]

    ok_v, v_msg = check_readme(owner, repo)

    risk = [n["path"] for n in blobs
            if any(n["path"].lower().endswith(e) for e in RISK_EXT)
            or RISK_NAME.search(n["path"]) or n["path"].startswith("node_modules/")]
    big = [n for n in blobs if n.get("size", 0) > 1_000_000]
    file_msg = "✅" if not risk and not big else f"⚠️ {len(risk)}类+{len(big)}大文件"

    finds = []
    for n in blobs[:100]:
        if not any(n["path"].lower().endswith(e) for e in TEXT_EXT) or n.get("size", 0) > 400_000:
            continue
        try:
            b = api(f"/repos/{owner}/{repo}/git/blobs/{n['sha']}")
            s = base64.b64decode(b["content"]).decode("utf-8", "ignore")
        except Exception:
            continue
        for label, pat in PAT:
            for m in pat.finditer(s):
                v = m.group(0)
                if label == "IP" and v in ALLOW_IP:
                    continue
                finds.append(f"{label} {n['path']}:{s[:m.start()].count(chr(10))+1}")
    leak_msg = "✅" if not finds else f"⚠️ {len(finds)} 处"

    commits = api(f"/repos/{owner}/{repo}/commits?per_page=2")
    hist = "正常"
    if len(commits) == 1 and info.get("pushed_at", "") > commits[0]["commit"]["author"]["date"][:10]:
        hist = "⚠️ 疑似重建"

    return dict(repo=repo, ver=ok_v, ver_msg=v_msg, file=file_msg, leak=leak_msg,
                hist=hist, risk=risk, finds=finds, big=big)


def main():
    if len(sys.argv) > 1:
        repos = sys.argv[1:]
    else:
        repos = [r["name"] for r in api(f"/users/{ME}/repos?per_page=100&sort=updated")]

    rows, details = [], []
    for r in repos:
        try:
            d = check_repo(ME, r)
        except Exception as e:
            print(f"  ! {r}: {type(e).__name__} {e}")
            continue
        rows.append(d)
        details.append(d)
        print(f"  {'✅' if d['ver'] else '❌'} {r}")

    print("\n| 仓库 | 版本章节 | 脱敏 | 文件必要性 | 历史 |")
    print("|---|---|---|---|---|")
    for d in rows:
        print(f"| {d['repo']} | {'✅' if d['ver'] else '❌ '+d['ver_msg']} | "
              f"{d['leak']} | {d['file']} | {d['hist']} |")

    bad = [d for d in details if not d["ver"] or d["leak"] != "✅" or d["file"] != "✅" or d["hist"] != "正常"]
    if bad:
        print("\n### 待处理明细")
        for d in bad:
            print(f"\n- **{d['repo']}**")
            if not d["ver"]:
                print(f"  - 版本章节：{d['ver_msg']}")
            for f in d["finds"][:10]:
                print(f"  - 敏感：{f}")
            for p in d["risk"][:10]:
                print(f"  - 不该上传：{p}")
            for n in d["big"][:5]:
                print(f"  - 大文件：{n['path']} ({n['size']//1024}KB)")
            if d["hist"] != "正常":
                print("  - 历史：疑似仓库被重建，规范章节可能已被覆盖")
    else:
        print("\n全部合规 ✅")


if __name__ == "__main__":
    main()
