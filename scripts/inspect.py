#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hunter 名下 GitHub 仓库规范巡检（只读）

用法：
    python3 scripts/inspect.py                 # 巡检所有仓库
    python3 scripts/inspect.py repo1 repo2     # 只巡检指定仓库

依赖：gh CLI 已登录（gh auth login）
检查项（对应规范 01–03）：
  A 版本章节    README 含「## 版本迭代说明 / Changelog」且紧邻 License 之前
  B 必备文件    LICENSE / .gitignore 存在
  C 元数据      描述非空、Topics ≥ 3、默认分支为 main
  D 脱敏        个人信息 / 地理位置 / 硬件与网络标识 / 凭据
  E 文件必要性  过程稿、日志、备份、大件二进制
  F 历史      是否被整体重建（规范章节被覆盖的根因）
"""
import base64, json, re, subprocess, sys, urllib.request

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
        "Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
        "User-Agent": "spec-inspect"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode())


def check_repo(owner, repo):
    info = api(f"/repos/{owner}/{repo}")
    tree = api(f"/repos/{owner}/{repo}/git/trees/{info['default_branch']}?recursive=1")
    blobs = [n for n in tree.get("tree", []) if n["type"] == "blob"]
    paths = [n["path"] for n in blobs]
    issues = []

    # A 版本章节
    a_ok, a_msg = False, "无 README.md"
    try:
        rd = base64.b64decode(api(f"/repos/{owner}/{repo}/contents/README.md")["content"]).decode("utf-8", "ignore")
        heads = [m.group(0).strip() for m in re.finditer(r"^##\s+.*$", rd, re.M)]
        if H not in heads:
            a_msg = "缺少章节"
        else:
            i = heads.index(H)
            lic = next((k for k, h in enumerate(heads) if ("License" in h or "许可证" in h)), None)
            if lic is None:
                a_msg = "缺少 License 章节"
            elif i != lic - 1:
                a_msg = f"位置错（其后为「{heads[i+1]}」）"
            else:
                a_ok, a_msg = True, f"第 {rd[:rd.index(H)].count(chr(10))+1} 行"
    except Exception:
        pass
    if not a_ok:
        issues.append(f"版本章节：{a_msg}")

    # B 必备文件
    has_lic = any(p.upper().split("/")[-1].startswith("LICENSE") for p in paths)
    has_gi = any(p.lower() == ".gitignore" for p in paths)
    b_ok = has_lic and has_gi
    if not has_lic:
        issues.append("必备文件：缺 LICENSE")
    if not has_gi:
        issues.append("必备文件：缺 .gitignore")

    # C 元数据
    desc = (info.get("description") or "").strip()
    topics = api(f"/repos/{owner}/{repo}/topics").get("names", [])
    c_ok = bool(desc) and len(topics) >= 3 and info["default_branch"] == "main"
    if not desc:
        issues.append("元数据：描述为空")
    if len(topics) < 3:
        issues.append(f"元数据：Topics 仅 {len(topics)} 个（建议 ≥3）")
    if info["default_branch"] != "main":
        issues.append(f"元数据：默认分支为 {info['default_branch']}")

    # D 脱敏
    finds = []
    for n in blobs[:100]:
        if not any(n["path"].lower().endswith(e) for e in TEXT_EXT) or n.get("size", 0) > 400_000:
            continue
        try:
            s = base64.b64decode(api(f"/repos/{owner}/{repo}/git/blobs/{n['sha']}")["content"]).decode("utf-8", "ignore")
        except Exception:
            continue
        for label, pat in PAT:
            for m in pat.finditer(s):
                v = m.group(0)
                if label == "IP" and v in ALLOW_IP:
                    continue
                finds.append(f"{label} {n['path']}:{s[:m.start()].count(chr(10))+1}")
    if finds:
        issues.append(f"脱敏：{len(finds)} 处")

    # E 文件必要性
    risk = [p for p in paths if any(p.lower().endswith(e) for e in RISK_EXT)
            or RISK_NAME.search(p) or p.startswith("node_modules/")]
    big = [n for n in blobs if n.get("size", 0) > 1_000_000]
    e_ok = not risk and not big
    if risk:
        issues.append(f"文件必要性：{len(risk)} 个可疑文件")
    if big:
        issues.append(f"文件必要性：{len(big)} 个大文件(>1MB)")

    # F 历史
    commits = api(f"/repos/{owner}/{repo}/commits?per_page=2")
    f_ok = len(commits) > 1
    if not f_ok:
        issues.append("历史：仅 1 个提交，疑似仓库被整体重建")

    return dict(repo=repo, a=(a_ok, a_msg), b=b_ok, c=c_ok, d=not finds, e=e_ok, f=f_ok,
                issues=issues, finds=finds, risk=risk, big=big, topics=len(topics))


def main():
    repos = sys.argv[1:] or [r["name"] for r in api(f"/users/{ME}/repos?per_page=100&sort=updated")]
    rows = []
    for r in repos:
        try:
            d = check_repo(ME, r)
        except Exception as e:
            print(f"  ! {r}: {type(e).__name__} {e}")
            continue
        rows.append(d)
        print(f"  {'✅' if not d['issues'] else '❌'} {r}")

    m = lambda b: "✅" if b else "❌"
    print("\n| 仓库 | 版本章节 | 必备文件 | 元数据 | 脱敏 | 文件必要性 | 历史 |")
    print("|---|---|---|---|---|---|---|")
    for d in rows:
        print(f"| {d['repo']} | {m(d['a'][0])} | {m(d['b'])} | {m(d['c'])} | {m(d['d'])} | {m(d['e'])} | {m(d['f'])} |")

    bad = [d for d in rows if d["issues"]]
    print()
    if not bad:
        print(f"全部合规 ✅（{len(rows)} 个仓库）")
        return
    print(f"### 待处理（{len(bad)} 个仓库）")
    for d in bad:
        print(f"\n- **{d['repo']}**")
        for i in d["issues"]:
            print(f"  - {i}")
        for x in d["finds"][:10]:
            print(f"  - 敏感：{x}")
        for x in d["risk"][:10]:
            print(f"  - 不该上传：{x}")
        for n in d["big"][:5]:
            print(f"  - 大文件：{n['path']} ({n['size']//1024}KB)")


if __name__ == "__main__":
    main()
