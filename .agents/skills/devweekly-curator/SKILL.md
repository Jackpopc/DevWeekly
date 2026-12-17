---
name: devweekly-curator
description: >-
  Curate, filter, summarize, and publish weekly issues for DevWeekly 2.0.
  Use when collecting weekly AI Agent/Skill/DevTool candidates, searching X/tech
  blogs for high-signal insights, generating a reviewable candidate checklist,
  or turning user-approved items into a formatted weekly issue and updating README.md.
---

# DevWeekly 2.0 周刊采编与把关工作流

本 Skill 固化了 **DevWeekly 2.0** 的周刊采编标准与执行流程：由 Agent 完成高信噪比采集、去重与初筛，由维护者（用户）做最终勾选把关，再由 Agent 成稿并更新目录。

---

## 一、 核心选品标准（品味与比重）

1. **🤖 AI Agent & Skill 生态（主力，每期 4–5 项）**
   - 优先收录：`SKILL.md` / Agent Skills、MCP Server、Agent 编排/记忆/上下文工具。
   - 淘汰标准：纯套壳 Demo、无文档或长期不维护的玩具项目。
2. **🛠️ AI 开发与效率工具（主力，每期 4–5 项）**
   - 优先收录：AI Coding 助手、CLI 工具、IDE 插件、Eval/Prompt 调试工具、本地推理与提效神器。
   - 核心原则：**开发者看完就能装、就能用**。
3. **🧠 模型与硬核前沿（精选，每期 1–2 项）**
   - 宁缺毋滥，只选本周真正有突破或高工程价值的开源模型、推理加速或底层项目。
4. **💡 洞见与好文精选（重点，每期 2–4 篇）**
   - **拒绝枯燥纯教程**！重点收录 **X（Twitter）上 Anthropic / OpenAI / 开源作者的思考长文、幕后趣闻、反常识洞察**，以及高质量工程复盘。
   - 每篇必须提炼：**一句话看点 + 核心摘要（2–3 句）+ 关键观点（3–5 条）**。
5. **⚡ 本周速览（轻量，每期 2–3 条）**
   - 一句话播报本周重大版本发布或行业规范动态。

---

## 二、 标准执行三步法

### Step 1：采集本周候选池
1. 运行采集脚本拉取 GitHub、Hacker News、精选 RSS 及本仓库 Issue 投稿：
   ```bash
   python3 scripts/collect_weekly.py
   ```
   脚本会自动与 `weekly/`、`docs/` 历史链接去重，并输出至 `drafts/YYYY-MM-DD-candidates.md`。
2. **补充 X（Twitter）高赞思考与行业速览**：
   - 使用联网搜索检索过去 7 天内 `Anthropic`、`OpenAI`、知名 AI 工程师/独立开发者在 X 或官方博客发布的思考、幕后故事与有趣分享。
   - 将高价值条目补充进 `drafts/YYYY-MM-DD-candidates.md` 的「🐦 X 大佬动态补充位」或「💡 洞见与好文精选」。

### Step 2：呈现精简候选清单，交由用户把关
- 不要把几十条原始结果直接丢给用户。先按五大板块初筛出 **20–25 条最佳候选**，每条附上一句中文推荐理由，请用户勾选或指定要保留的编号。

### Step 3：成稿与发布准备
用户确认保留条目后：
1. 运行开刊脚本生成正式期数文件并自动注册到 `README.md`：
   ```bash
   python3 scripts/new_issue.py --issue <v2期数> --date <YYYY-MM-DD> --keywords "<关键词>"
   ```
2. 按 `templates/weekly-template.md` 格式填充每项内容（确保每个项目的 Star 数、语言、定位准确，每篇文章都有核心摘要和 3–5 条关键观点）。
3. 核对所有链接有效性，向用户汇报成稿路径；仅在用户明确要求时执行 `git commit` / `git push`。
