# 开源发布与仓库规范

> 本仓库是 Hunter（`@hunter00zb`）名下所有 GitHub 仓库的统一规范与自动化检查来源。
> **规范的目的是被机器执行，不是被人记住。**

---

## 一、这个仓库做什么

| 目录 | 作用 |
|---|---|
| `docs/` | 规范正文（5 篇） |
| `workflow-templates/` | GitHub Actions 检查模板，**新建仓库时可直接一键添加** |
| `scripts/inspect.py` | 全仓库巡检脚本（只读），一条命令扫出所有不合规项 |
| `profile/README.md` | 本账号 GitHub 首页展示 |

**特殊机制**：GitHub 会把本仓库 `workflow-templates/` 下的工作流列为该账号所有仓库的推荐模板——新建或已有仓库进入 *Actions → New workflow* 即可看到「Docs Spec Check」。

---

## 二、三道闸：规范如何真正生效

规范靠"记得"必然失效（真实案例：仓库重建时覆盖了已补的章节，无人察觉）。因此约束分三层：

| 层 | 机制 | 挡住什么 |
|---|---|---|
| ① 模板 | `workflow-templates/` + Template Repository | 新建仓库天生带骨架，不会漏 |
| ② CI 检查 | 每次 `push` / `pull_request` 自动校验 | 不合规 = 检查变红，绕不过去 |
| ③ 定期巡检 | 周期性全仓库扫描 | 覆盖、force push、换人改动后仍能发现 |

---

## 三、规范清单

| # | 文档 | 管什么 |
|---|---|---|
| 01 | [仓库创建规范](docs/01-仓库创建规范.md) | 命名、描述、Topics、LICENSE、README 结构、`.gitignore`、分支与发布 |
| 02 | [README 版本迭代规范](docs/02-README版本迭代规范.md) | `## 版本迭代说明 / Changelog` 的固定写法与位置 |
| 03 | [开源发布与脱敏规范](docs/03-开源发布与脱敏规范.md) | 什么该传、什么不该传、脱敏清单与自检 |
| 04 | [版本与提交规范](docs/04-版本与提交规范.md) | 语义化版本、commit message、tag 与 Release |

---

## 四、如何启用检查

**新仓库**：《Actions → New workflow → Docs Spec Check → Configure》。模板已内置全部检查逻辑，无需额外文件。

**已有仓库**：把 `workflow-templates/docs-spec.yml` 复制到该仓库的 `.github/workflows/docs-spec.yml`。

**期望结果**：每次 push 后，Actions 中出现 `docs-spec` 检查；不合规则失败并指出具体问题。

---

## 五、巡检：一条命令查全部仓库

```bash
python3 scripts/inspect.py                  # 巡检名下所有仓库
python3 scripts/inspect.py repo-a repo-b    # 只查指定仓库
```

依赖 `gh` CLI 已登录。脚本只读，不改任何仓库。输出汇总表 + 待处理明细（文件:行）。

检查项：README 版本章节位置、敏感信息、不该上传的文件、**历史是否被重建**（后者是规范章节被覆盖的根因）。

---

## 六、可选加固：分支保护

CI 变红不会阻止 push，只会留下记录。若需硬性拦截：

> *Settings → Branches → Add branch protection rule*
> - Branch name pattern: `main`
> - 勾选 *Require status checks to pass before merging*，选择 `docs-spec`

注意：个人单人开发场景下，建议保持**不加 Require pull request**，否则每次改动都要走 PR。

---

## 版本迭代说明 / Changelog

| 版本 | 日期 | 变更内容 |
|------|------|---------|
| v1.0.0 | 2026-11-30 | 建立规范仓库：四篇规范正文、Docs Spec Check 工作流模板、账号首页展示 |

> 本表自 v1.0.0 起记录，后续每次迭代在此追加一行。

---

## License

本仓库文档采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh)，工作流与脚本采用 MIT。

---

## 作者

**Hunter.Zong**

- GitHub: [@hunter00zb](https://github.com/hunter00zb)
