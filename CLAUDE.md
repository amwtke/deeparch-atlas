# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

`atlas` v3 is a **Claude Code + Codex skill suite** (Markdown workflow plus a small validation script; no application build). It implements a Socratic-style technical-teaching workflow: one shared dispatcher/invariants SKILL plus 11 specialized sub-skills, loaded progressively. Claude Code and Codex must keep using the same source files.

Claude Code trigger: `/atlas <topic>` (e.g. `/atlas malloc`, `/atlas io_uring`). Codex uses `$atlas <topic>`. Topic must be **technical** — kernel / JVM / database / distributed systems / middleware. Literary or historical topics belong to a more suitable skill or direct conversation.

## Repo layout

```
SKILL.md                                       ← shared dispatcher + invariants, ALWAYS in context
README.md                                      ← dual-host usage and sub-skill map
agents/openai.yaml                             ← Codex UI metadata
scripts/md2html.py                             ← shared markdown → single-file HTML converter (stage drafts + fused doc)
scripts/validate_skills.py                     ← metadata / adapter validation
.agents/skills/atlas/                          ← thin Codex delegating adapter
.claude/skills/atlas/                          ← Claude Code adapter symlinks
skills/
  ├── discovery/SKILL.md                       (one-question discovery)
  ├── progress-tracker/SKILL.md                (state machine + interrupt-recovery)
  ├── three-options/SKILL.md                   (pure-function user-pacing widget)
  ├── stage-{what,why,how,origin,deep,comparison,synthesis}/SKILL.md
  ├── final-export/SKILL.md                    (fuse stages + MD/HTML export)
  └── references/house-style.md                (shared writing taste + per-stage recommended defaults; not a skill, read before each stage's alignment)
```

For user-level use, symlink this repository to `~/.claude/skills/atlas`. The checked-in `.claude/skills/atlas/` adapter already works when Claude Code is launched in this repository. Preserve the parallel `.agents/skills/atlas/` delegating adapter when editing, and do not add a `skills/` link below it—the link would expose internal pipeline resources as top-level Codex skills.

## How the pipeline works (read before editing any sub-skill)

```
Discovery → What → Why → How → Origin → 🌉watershed → Deep → Comparison → Synthesis → Export
```

After every stage, the user-pacing gatekeeper keeps the conversation on the current topic until the user explicitly advances. Each stage writes its output under `stages/0X-name/0X-name.md` so the run is interrupt-resumable.

### Three load-time invariants

1. **Entry `SKILL.md` owns routing and cross-stage invariants** — never put stage-specific teaching logic in it.
2. **Sub-skills load on demand**, not at startup. At any moment Claude holds the entry + current stage + `three-options` + `progress-tracker`, rather than all 11 sub-skills.
3. **Sub-skills are tightly coupled to the pipeline** by design. They assume `PROGRESS.md` exists, the soul-question is recorded, and the constraint list is queryable. Do **not** redesign them as standalone — that's `/primer` or `/deeparch-md`'s job.

### Question-driven, not stage-driven (UX contract)

The pipeline is **transparent to the user**. They feel a friend asking and answering questions; they should not feel a 7-stage workflow being run on them.

- Claude knows internally which stage it's in, but **must not** say "What 阶段已写入...", "现在进入 Why 阶段", "调用 three-options", "PROGRESS.md 已更新", "加载 stage-Z" in user-facing text. See entry `SKILL.md` 「对话语言纪律」 for the swap table.
- File paths can be shown to the user (they need to find the artifact), but framed as "草稿 / 我刚记下来的", not "stage 产物 / 阶段文件".
- Stage transitions use **natural connective prose**, never a banner. Example: "那顺着这个,下一个我想跟你回到原点问 ——" instead of "现在进入 Why 阶段。"

### User-pacing contract (gatekeeper)

Codified in `skills/three-options/SKILL.md` (file name is historical; the actual semantics is a user-pacing gatekeeper, not a button widget):

- **Claude never advances on its own.** Default behavior is to stay in the current topic.
- **Advancement requires an explicit signal** from a whitelist: "继续 / 走吧 / 下一个 / 这块够了 / 我懂了接着讲". Bare acks ("嗯 / 好 / 明白") do **not** count.
- After teaching a chunk, Claude poses a **probe question** (检验/反问) and waits. If the user only acks 2–3 rounds without new questions, Claude asks "是否可以接着往下走了?" — putting the decision back on the user, not deciding for them.
- During the wait, every user message gets classified: 追问 / 新视角 / 不懂反馈 / 附和 / 明确推进. Each non-advancement reply triggers a **patch to `stages/0X-stage.md`** — surgical edit, not full rewrite — plus a one-line audit entry in `PROGRESS.md`.
- The stage file is a **living artifact**: it accumulates user insight, clarifications, and reframing until the user explicitly says "this is enough."

### Concept introduction discipline

Every term introduced for the first time **must follow the chain**:

```
因为 <constraint / pain point>(reference a Cn from the Why-stage list when available)
   ↓
要解决 <specific sub-problem>
   ↓
所以引入 <the concept / component / number / threshold>
```

Never just drop a term and define it ostensively ("chunk is the minimum bookkeeping unit"). Always derive it from a constraint. The Why-stage `C1~Cn` list is the **constraint library** — every new concept introduction in How / Deep / Comparison / Synthesis should cite at least one `Cn`.

This applies to **numbers and magic constants too**: `M_ARENA_MAX = 8 × cores`, `M_MMAP_THRESHOLD = 128 KB`, `fastbin upper = 64 B` — each must be explained as "因为 X → 要解决 Y → 所以这个数字 ≈ Z" rather than just "this is the default value".

Full spec in entry `SKILL.md` 「概念引入纪律」 (the discipline section, with reverse-example table) + anti-pattern #12 in the same file.

### Diagram preference (SVG inline + HTML optional)

For **complex multi-element relationships** (multi-view diagrams, nested hierarchies, state machines, dataflow, comparison matrices with 3+ axes), **draw a figure** instead of relying on prose. When ASCII can't render it cleanly (typically >50 lines), **use SVG** with markdown image syntax `![](path.svg)` — SVG renders inline in virtually every markdown viewer (VS Code, Typora, GitHub, Obsidian, Marked.app …), so the user sees the figure without clicking a link.

- Figures live in `atlas-output/<short>-<yyyymmdd>/stages/0X-stage/pics/`, **inside** the per-stage directory (each stage is self-contained — markdown, pics, src all in one folder; no top-level `figures/`)
- Filename: `<stage-number>-<topic-slug>.svg` (e.g., `03-physical-vs-logical.svg`)
- **SVG is the default**; HTML is **optional** for richer wrappers (e.g., adding `<div class="takeaways">`/`<div class="insight">` callouts around the SVG). When HTML is generated, also save the standalone SVG — markdown should always link to the SVG, never to the HTML alone (which can't render inline)
- **SVG must include its own dark background** as the first element: `<rect width="..." height="..." fill="#0a0c10"/>`. Without this, light-themed viewers show light text on light background = unreadable
- Style: dark-tech, `font-family="JetBrains Mono, Consolas, monospace"` on the root, viewBox typically `1200×?`. **5 stable semantic color codes** across figures:
  - in-use blue `#1e3a5f` / `#4080c0` / text `#88c0ff`
  - free red `#5f1e1e` / `#c04040` / text `#ff8888`
  - special-position green (top_chunk, entry nodes) `#1e5f3a` / `#40c060` / text `#88ff88`
  - metadata orange (fastbin, flags) `#5f3a1e` / `#c08040` / text `#ffaa55`
  - index purple (bins[], headers) `#3a1e5f` / `#8040c0` / text `#c088ff`
- Reference: `atlas-output/glibc的malloc函数-20260501/stages/03-how/pics/03-physical-vs-logical.svg`

In the markdown stage file: `![<short caption>](pics/<stage-id>-<topic>.svg)` + 1–3 lines of text context. (The stage markdown is at the same level as `pics/`, so just `pics/...` — no `../`.) **Do not embed 50-line ASCII art** and **do not rely on HTML-only links** — both fail to render inline.

Full spec in entry `SKILL.md` 「图示偏好」 + anti-pattern #13.

### Optional artifact snapshot protocol (git)

Stage advancement can be a **commit point**, but git mutation is opt-in:

- Only when the user explicitly authorizes automatic local snapshots in the current conversation, `three-options` may run `git add atlas-output/<short>-<yyyymmdd>/` and commit before loading the next stage.
- `final-export` may make the final local commit only under the same authorization. Remote push requires separate, explicit publication authorization for the current run.
- Never stage unrelated skill/source changes, never assume `origin main`, and never force-push.
- Intermediate local commits are silent unless they fail. Final publication success or failure is included in the closing summary.
- `atlas-output/` is **not** in `.gitignore` — these are the artifacts being snapshotted. Only `.DS_Store` is ignored.
- Full spec in entry `SKILL.md` 「可选产物封存协议」 + `skills/three-options/SKILL.md` 的授权判断 + `skills/final-export/SKILL.md` 的终末封存 / 发布判断.

### Single source of truth: `PROGRESS.md`

Every sub-skill communicates through `PROGRESS.md`, never by direct calls. Schema is fixed (interrupt recovery parses it):

- soul question (Discovery)
- progress checkboxes (0–10)
- constraint list C1, C2, … (built in Why, **referenced by every later stage** — un-referenced stages "go fuzzy")
- per-stage 追问/换角度 audit log
- selected comparison targets, selected export format

Sub-skills must call `progress-tracker` at stage start AND stage end. Skipping breaks resume.

### `three-options` is a pure function

It does **not** know what the next stage is. The caller (each `stage-X`) tells it. Don't embed a route table in `three-options` — that's an explicit anti-pattern (turns the suite into a spider web).

### Stage 开场对齐纪律(渐进式提问,一问一答到收敛 + 追加 reconfirm)

Each stage (except Discovery) **must NOT immediately generate `stages/0X-stage.md`**. Three sub-rules:

1. **Progressive questioning, NOT batch list** — Claude asks **one** highest-level directional question first; based on user's answer, Claude generates the **next** logically downstream question. Repeat until convergence. **Never list 3~5 questions at once** (that drowns the user, presupposes question independence, and loses logical chain).

2. **Convergence is user-decided, not Claude-decided** — when Claude subjectively feels alignment is clear, **do NOT immediately write**. Instead ask one final reconfirm question:
   > "我已经清楚目标了 —— 你还有什么问题要追加吗?如果没有我就去写 stages/0X-stage.md 了。"
   - User says "没有 / 可以写了" → generate
   - User says "还有 X" → take it as new input, continue progressive questioning
   - User says "随便 / 你看着办" → treat as no追加, generate but offer post-hoc patching

3. **No preset question count** — could be 2 questions, could be 7+, depends on topic complexity and user response precision.

Why this matters:
1. **Avoids drift** — generating without alignment risks producing content the user doesn't need
2. **Respects user-led pacing** — the user decides each stage's shape AND when alignment is done, not Claude
3. **Primes user thinking** — progressive questioning makes them engage actively before reading
4. **Same idea as superpowers brainstorming** — align intent before any creative output

Full spec in entry `SKILL.md` 「Stage 开场对齐纪律」 + 「追加 reconfirm」 + each stage skill's execution flow + anti-pattern 19.

### Stage 推进 reconfirm 纪律(推进信号 ≠ 已读完产物)

Even when the user issues an explicit advancement signal from the whitelist (走吧 / 下一个 / 推进 / 继续往下走), **do NOT immediately seal + load the next stage**. The user might just be agreeing "directionally" based on Claude's chat summary, **without having read the full artifact**. Misreading this advances them past unread content.

**Hard rule**: Before sealing the current stage, ask one reconfirm question:

> "你确认要推进了吗?(`stages/0X-stage.md` 全文你看过 / 想先看一下再决定?)"

Naturalize "stage" → "话题 / 这一块" per dialogue discipline. If user says "看过了 / 确认推进", proceed; if "还没看完 / 等等 / 让我先读读", stay in current stage; if vague, treat as "still reading."

Full spec in entry `SKILL.md` 「Stage 推进 reconfirm 纪律」 + `skills/three-options/SKILL.md` step 1 + anti-pattern 16.

### Stage artifact structure (Why 之后所有 stage 通用)

Every `stages/0X-stage.md` for stages **after Why** (How / Origin / Deep / Comparison / Synthesis) follows a fixed skeleton:

```
# 阶段 X: <topic> <verb>
## 约束清单速查 (C1~Cn)              ← top of file, `#### Cn — phrase` headings (NOT inline HTML in tables)
## §0 从 上阶段 走到 本阶段:三件事记住    ← thesis (~3 core constructs derived from upstream Cn)
## §1 一张极简概览图                  ← bird's-eye SVG (1200×400~600), before drilling into details
## §2 ~ §N 细节展开                  ← numbered §X / §X.Y / §X.Y.Z
## §N+1 约束回扣                     ← component → Cn closure table
## §N+2 呼应灵魂问题                  ← X% closed / (100-X)% deferred
## 修订记录                           ← unnumbered, one row per patch
```

Hard rules:

- **Top constraint quick-reference uses `#### Cn — phrase` markdown headings** (GFM auto-generates `id="c1"` anchors). **Never** put `<a id="c1"></a>` inside table cells — most viewers (VS Code default, CommonMark strict) don't parse inline HTML in tables and will render the tags as literal text.
- **每个 stage 文档独立完整列约束速查** —— 不要用 "同 stages/03-how/03-how.md 顶部速查表" 这种 reference 偷懒。`[C1](#c1)` 锚点链接只在本文件内有效;跨文件 reference 不一定跳。每个 stage 文档要自包含。详见 anti-pattern 17.
- **约束数量 n 由主题复杂度动态决定,不预设** —— 简单主题(具体算法)3~4 条;中等(malloc / B+树)5~7 条;复杂(分布式共识 / GC)8~12 条。**严禁硬编码 "7 条"**(那是 malloc 主题的偶然结果)。skill 文件里所有 "约束" 引用用 "C1~Cn" / "n 条" 等动态表达。详见 `skills/stage-why/SKILL.md` 「约束清单的数量」+ anti-pattern 18.
- **§0 "三件事" must be exactly 3** (not 5, not 7). Each construct derived via 「因为 Cx + Cy → 要解决 ZZZ → 所以引入 <construct>」. End with a 2-column comparison table (是什么 / 为什么存在).
- **§1 overview SVG is separate from the detail SVG**:
  - `stages/0X-stage/pics/0X-overview.svg` (~1200×500, bird's-eye, used in §1)
  - `stages/0X-stage/pics/0X-<topic>.svg` (any size, full structure, used inside §2~§N specific subsections)
- **Section numbering** with §X / §X.Y / §X.Y.Z for navigability — outline-friendly in VS Code/Typora; cross-stage references like "§4.3 references 02-why.md §2.4" stay precise.
- Quick-reference and revision-record sections are unnumbered (use `## 约束清单速查` / `## 修订记录`).

Full spec in entry `SKILL.md` 「Stage 产物结构纲领」 + anti-patterns 14, 15.

Reference implementation: `atlas-output/glibc的malloc函数-20260501/stages/03-how/03-how.md` (the first stage file built to this spec — copy its skeleton when starting a new stage file). Note the directory layout: `stages/03-how/03-how.md` + `stages/03-how/pics/*.svg` — each stage self-contained.

## Working-directory contract (runtime, per topic)

When `/atlas <topic>` runs, sub-skills create and read a per-topic workspace **relative to the current working directory**:

```
atlas-output/<short>-<yyyymmdd>/
  ├── PROGRESS.md                       ← state machine
  ├── stages/                           ← each stage = self-contained directory
  │   ├── 01-what/
  │   │   ├── 01-what.md                ← stage markdown (immediate write)
  │   │   ├── 01-what.html              ← HTML version (generated by default, regenerated after every patch)
  │   │   ├── pics/                     ← figures (SVG/HTML/PNG)
  │   │   └── src/                      ← (optional) demo code, mandatory for Deep
  │   ├── 02-why/
  │   │   └── 02-why.md
  │   ├── 03-how/
  │   │   ├── 03-how.md
  │   │   └── pics/03-overview.svg, ...
  │   └── ...
  ├── <short>-atlas.md                  ← final fused doc (only after Synthesis)
  └── <short>-atlas.html                ← HTML version of the fused doc (generated by default)
```

Discipline: each stage folder is **self-contained** (md + pics + src all in one place). The top-level `figures/` folder is deprecated. Stage markdown references images via `pics/<file>` (same-directory relative path), no `../`.

Path conventions:
- `<short>` is the topic slug — **≤20 chars**, derived in entry `SKILL.md`. If the user's topic is already ≤20 chars use it verbatim (`malloc`, `io_uring`, `B+树`, `glibc的malloc函数`); if longer, the entry **asks the user** for a slug rather than guessing.
- `<yyyymmdd>` is the **creation date**. Resume sticks with the original directory; date does not refresh on later runs.
- Resume detection globs `atlas-output/<short>-*` (any date). If multiple matches exist, take the latest.
- Inside the markdown content (titles, transitions, related-topic suggestions), keep the **original** topic name — only filesystem-visible names get the slug.

This is **runtime user data**, not skill source. It may be versioned only when the user explicitly enables the optional snapshot protocol; otherwise leave it as ordinary working-tree output.

## Conventions when editing sub-skills

- **Sub-skills don't call each other directly** — all routing flows back through entry `SKILL.md`'s dispatch table. Cross-calls are an anti-pattern.
- **Each sub-skill's `description:` frontmatter must say "仅由 atlas 入口调度时使用,不应被独立调用"** to prevent accidental triggering as a top-level skill.
- **Keep sub-skills focused** and split large, reusable detail into references when practical. The whole point of v3 is progressive context loading; bloating one file undoes that.
- **Don't ask about export format in Discovery** — the user only knows what they want after they've gone through the stages. Discovery asks exactly one question (the soul question) — the v1 three-question form is dead.
- **Constraint references**: `stage-{how,origin,deep,comparison,synthesis}` must reference constraints by ID (e.g. "this addresses C3 + C5"). Adding a stage without constraint cross-refs is the documented "things go fuzzy" failure mode.

## HTML is generated by default (stage drafts and the fused doc)

Every stage draft and the final fused document get a single-file HTML version **by default** — not only at export, and without waiting for the user to ask:

- First draft of a stage written → run `scripts/md2html.py <stage>.md --label 草稿 --open` (output lands next to the markdown, images embedded, sidebar built from headings) and open it in the user's browser.
- Every patch to the stage markdown → regenerate (no `--open`), and mention in chat that the page was refreshed.
- `final-export` → run it on `<short>-atlas.md` and open it; skipped only when the user explicitly says no HTML.
- Markdown stays the single source of truth: never hand-edit the HTML.
- Themes: `--theme warm` (default: warm white `#FAF9F5` + bright orange `#E8632B`, serif headings) and `--theme dark` (the dark-tech look, `#0a0c10`). The theme chosen in a run is recorded in `PROGRESS.md` and reused.
- `scripts/md2html.py` is stdlib-only. `.claude/skills/atlas/scripts` symlinks to `scripts/` so the Claude Code adapter can reach it; Codex resolves it from the repo root.
- Visual checks of generated pages use a headless browser, never the user's own browser window.

Full spec in entry `SKILL.md` 「网页版默认生成」 + anti-pattern 20.

## HTML style notes

Default is the warm theme above. The dark theme keeps the earlier dark-tech aesthetic — `#0a0c10` background, JetBrains Mono + Noto Sans SC. Reference: the user's `process-address-space.html`. Don't redesign without asking.

## Anti-patterns (explicitly listed in entry `SKILL.md`)

1. Putting teaching logic in entry `SKILL.md`
2. Skipping `progress-tracker` between stages (kills resume)
3. **Advancing without an explicit user signal** (treating "嗯/好/明白" as advancement) — violates gatekeeper contract
4. **Leaking pipeline language into the user-facing dialogue** ("X 阶段 / 加载 stage-Y / 调用 three-options / PROGRESS.md 已更新") — the user should feel a friend, not a workflow
5. **Treating stage files as write-once artifacts** — they should be patched on every meaningful user input (追问 / 新视角 / 不懂反馈), not only when "换角度" is selected
6. **Answering questions in chat without patching the stage file** — the file becomes stale and stops reflecting the user's current understanding
7. Sub-skills calling each other directly (route through entry instead)
8. Designing sub-skills as standalone-callable (over-engineering — they're pipeline-only)
9. Later stages not cross-referencing constraint IDs
10. Handling literary/historical topics (out of scope)
11. Asking about export format in Discovery
