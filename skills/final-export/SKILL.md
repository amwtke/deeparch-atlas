---
name: atlas-final-export
description: atlas 套件的最终导出子 skill。在 Synthesis 完成后询问导出格式，融合各 stage 文档为综合 Markdown，默认同时生成单文件网页版，可选补充视频脚本提示，最后按宿主能力呈现文件。仅由 atlas 入口 SKILL.md 调度时使用,不应被独立调用。
---

# atlas / final-export

## 阶段目标

把所有阶段的产物**融合成最终综合长文**,根据用户选择生成对应导出格式,呈现给用户。

---

## 执行流程

### 第一步:询问导出格式

当前宿主有结构化单选能力时使用它;否则在对话中列出以下三个选项并等待用户文本回复:

```
所有阶段已完成。你想怎么导出最终产物?

[综合 MD + 网页版](默认,推荐)
[综合 MD + 网页版 + 视频脚本提示(后续可调用 deeparch-video-script skill,若已安装)]
[只要综合 MD,不要网页版]
```

网页版是默认就有的:各话题的草稿从第一稿起就带网页版(见入口 SKILL.md「网页版默认生成」),综合文档也一样。只有用户明确说不要时才不生成。

问格式时顺带把两种网页样式说出来让用户定:暖白底亮橙色(默认)/ 暗色科技风。这次运行里用户已经选过样式的,直接沿用,不再问。

记录用户选择(格式 + 网页样式)到 PROGRESS.md(调用 progress-tracker)。

### 第二步:融合各 stage 文档 → 综合 MD

读取 `stages/` 目录下所有存在的 stage.md 文件,按编号顺序融合成 `<短名>-atlas.md`。

**融合不是简单拼接**——需要做以下处理:

#### 2.-1 各 stage 内部 section 删除(必备!融合不是简单 cat)

各 stage 文件内部有两类 section,**融合到 atlas.md 时必须删除**:

##### A. 各 stage 顶部「## 约束清单速查(C1~Cn)」section 删除

每个 Why 之后的 stage(How / Origin / Deep / Comparison / Synthesis)顶部都有一份 C1~Cn 速查表(各 stage 文档自包含纪律)。融合后 5 次重复同样内容,**对读者价值为负**。

**正确做法**:
- atlas.md 顶部(导读地图之后)**统一列一次** C1~Cn 速查表(从任意一个有完整速查的 stage 提取,通常是 03-how)
- 各 stage 顶部的速查 section **删除**(`## 约束清单速查` 到下一个 `## ` 之间所有内容)
- 各 stage 内部的 `[C1](#c1)` 链接仍然指向 atlas.md 顶部的统一速查表(GFM 锚点 #c1 在新位置仍生效)

**实现(awk)**:
```awk
BEGIN { skip = 0 }
/^## 约束清单速查/ { skip = 1; next }
skip && /^## / { skip = 0; print; next }
skip { next }
{ print }
```

##### B. 各 stage 末尾「## 修订记录」section 删除

每个 stage 都有「修订记录」表格,记录该 stage 内部的 patch 历史(用户追问 / 新视角 / 不懂反馈各触发了什么修订)。**这是 stage 内部的审计痕迹,对独立阅读 stage 文档有价值,但融合到 atlas.md 后对综合长文读者价值为负**(读者看综合长文不关心内部迭代过程)。

**正确做法**:
- 各 stage 文件(`stages/0X-stage/0X-stage.md`)**保留**修订记录(stage 内部审计)
- atlas.md 融合时 **删除**(从 `## 修订记录` 到文件末尾)

**实现(awk)**:
```awk
/^## 修订记录/ { exit }
{ print }
```

##### 综合实现(一个 awk 同时处理 A + B):

```awk
BEGIN { skip_constraint = 0; in_revision = 0 }
in_revision { next }
/^## 修订记录/ { in_revision = 1; next }
/^## 约束清单速查/ { skip_constraint = 1; next }
skip_constraint && /^## / { skip_constraint = 0; print; next }
skip_constraint { next }
{ print }
```

#### 2.0 路径重写(必备!)

**所有 stage 内部用相对路径引用图 / 代码**(如 `pics/03-overview.svg` / `src/05-demo.c`),融合到顶层 `<短名>-atlas.md` 后,**这些相对路径全部失效**(因为 atlas.md 跟 stages/ 同级)。

**融合时必须做路径重写**:

```python
# 各 stage 内部的相对引用,改成相对 atlas.md 的路径
'pics/03-overview.svg' → 'stages/03-how/pics/03-overview.svg'
'pics/04-timeline.svg' → 'stages/04-origin/pics/04-timeline.svg'
'src/05-demo.c' → 'stages/05-deep/src/05-demo.c'
# ...
```

具体规则(对每个 stage `0X-stage-name/`):

- markdown 链接 / 图片 `](pics/0X-...)` → `](stages/0X-stage-name/pics/0X-...)`
- markdown 链接 / 图片 `](src/0X-...)` → `](stages/0X-stage-name/src/0X-...)`
- 行内 code 引用 `` `pics/0X-...` `` → `` `stages/0X-stage-name/pics/0X-...` ``
- 行内 code 引用 `` `src/0X-...` `` → `` `stages/0X-stage-name/src/0X-...` ``

**例外**:**修订记录里的历史描述**(`| 2026-XX-XX | ... 创建了 \`pics/03-...\` ...`)**不要改** —— 那是 stage 内部修订记录的延续,描述过去事件,改了反而破坏历史含义。

**HTML 同步修**:HTML 里 SVG 内嵌没问题,但**非 SVG 链接**(如 `.html` 富排版版 / 代码文件链接)是 `<a href="pics/...">`,也需要相应的路径重写。

#### 2.1 顶部加《导读地图》

```markdown
# <主题> | atlas 综合文档

## 导读地图

本文是关于 <主题> 的综合长文,围绕**第一性原理**展开,陪伴用户一个阶段一个阶段把这个技术搞透。

**灵魂问题**(从 Discovery 收集):
> "<...>"

**覆盖阶段**:
- ✅ What(它是什么)
- ✅ Why(为什么必须存在,含约束清单 C1~Cn)
- ✅ How(大致怎么工作)
- ✅ Origin(它怎么来的)
- ✅ / ❌ Deep(机制级精确剖析)
- ✅ / ❌ Comparison(横向对照)
- ✅ Synthesis(设计哲学与方法论沉淀)

**全长**:约 XXXX 行,深读约 XX 分钟,跳读约 XX 分钟。

**阅读路径建议**:
- 想快速建立心智 → 直接看 [What](#) + [Why](#)
- 想看清设计为什么这样 → 看 [Why](#) + [Deep](#) + [Synthesis](#)
- 想横向对比 → 直接看 [Comparison](#)
- 想拿走方法论 → 直接看 [Synthesis 5.5](#)

**目录**:
- [What](#what)
- [Why](#why)
- ...
```

#### 2.2 每篇之间加 80~150 字过渡段

做心智模式切换引导。例如 What → Why 的过渡:

```markdown
---

> 上面我们用一张地图建立了对 <主题> 的骨架认知——它是什么、它的"邻居"是谁。
> 但只看地图无法理解它的存在意义。下一篇我们要回到原点:**没有 <主题> 的世界
> 会怎样?它面对的不可再分约束是什么?** 接下来你会从游客模式切换到共情模式——
> 跟着工程师当年的痛苦一起,理解这个技术为什么必须存在。

---
```

每个篇章之间都有这种过渡段,做风格切换:
- What → Why:讲解员 → 论证者(共情模式)
- Why → How:论证者 → 实操员(实践模式)
- How → Origin:实操员 → 讲故事的人(沉浸模式)
- Origin → Deep:讲故事的人 → 工程师(工程师模式)
- Deep → Comparison:工程师 → 评论家(比较模式)
- Comparison → Synthesis:评论家 → 哲学家(反思模式)

#### 2.3 末尾加《延伸阅读 + Q&A 钩子》

```markdown
## 延伸阅读

如果你想继续探索:
- `<Atlas 调用> <相邻主题 1>`:<理由>
- `<Atlas 调用> <相邻主题 2>`:<理由>
- `<Atlas 调用> <相邻主题 3>`:<理由>

(从 Comparison / Synthesis 阶段的内容里提取相邻主题)

## Q&A 钩子(开放问题)

读完之后,你可以继续追问:
1. <开放问题 1>
2. <开放问题 2>
3. <开放问题 3>
```

生成时把 `<Atlas 调用>` 替换成当前宿主的实际形式:Codex 用 `$atlas`,Claude Code 用 `/atlas`;如果文档面向双平台,就并列写出两种调用。

#### 2.4 保存到 `<短名>-atlas.md`

### 第三步:根据用户选择,生成附加产物

#### 网页版(默认生成,除非用户明确说不要)

对融合好的综合 MD 跑套件自带的转换脚本,生成 `<短名>-atlas.html` 并打开:

```bash
python3 <atlas 套件根目录>/scripts/md2html.py atlas-output/<短名>-<yyyymmdd>/<短名>-atlas.md --open
# 用户选了暗色科技风时加 --theme dark
```

- 单文件,图全部内嵌;综合 MD 里有多个一级标题(每篇一个)时,左侧目录按篇列出,篇内展开到二级标题
- 脚本结尾打印自检结果;出现「要看一眼」的行,先处理(多半是路径重写漏了某张图)再给用户
- 自己检查版面用无头浏览器截图,不要去操作用户正在用的浏览器窗口
- 需要公用脚本给不了的定制版面(每篇开头的篇卡片、过渡段单独的样式等)时,可以在运行目录下另写一个生成脚本(参考 `atlas-output/Git核心原理-20261121/export/build_atlas.py`),但先用公用脚本出一版给用户看

#### 用户明确选择"只要综合 MD,不要网页版"

不生成 `<短名>-atlas.html`,直接进入第四步。各话题目录里已有的网页版保留,不删除。

#### 选择带"视频脚本提示"

不生成视频脚本本身(那是 deeparch-video-script skill 的职责),但在最终输出时**明确提示双平台调用方式**:

```
综合 MD 已生成。要把它转成视频脚本,若已安装对应 skill,接下来用:
- Codex:`$deeparch-video-script <主题>`
- Claude Code:`/deeparch-video-script <主题>`

它会基于本文生成 .vmd 格式的视频脚本,可直接输入 deeparch-video pipeline 生成 MP4。
```

#### 两种网页样式

| 样式 | 参数 | 长什么样 |
|---|---|---|
| 暖白底亮橙色(默认) | `--theme warm` | 底色 `#FAF9F5`,点缀色 `#E8632B`,衬线标题,左侧目录;深色的图作为深色图卡嵌入 |
| 暗色科技风 | `--theme dark` | 底色 `#0a0c10`,JetBrains Mono(代码) + Noto Sans SC(中文),左侧目录 |

页面上不放任何标志和品牌名。

### 第四步:调用 progress-tracker 标记完成

最终状态机:

```
- [x] 9. 导出格式询问
- [x] 10. 融合输出
```

### 第五步:用宿主原生能力呈现文件

输出顺序(主输出在前):

设 `WORKDIR = atlas-output/<短名>-<yyyymmdd>/`(从 PROGRESS.md 元数据「工作目录」字段读出)。

```text
1. <WORKDIR>/<短名>-atlas.md            # 主输出
2. <WORKDIR>/<短名>-atlas.html          # 默认有;用户明确不要网页版时没有
3. <WORKDIR>/stages/01-what/01-what.md
4. <WORKDIR>/stages/02-why/02-why.md
5. ... 其他实际存在的 stages
6. <WORKDIR>/PROGRESS.md
```

- Codex:在最终答复中把真实绝对路径写成可点击的 Markdown 文件链接。
- Claude Code:优先使用当前环境可用的文件呈现能力;不可用时同样给出 Markdown 路径。
- 只列实际存在的文件,不要虚构跳过阶段的路径。

### 第六步:按授权状态做终末封存 / 发布

遵守入口 SKILL.md 的「可选产物封存协议」:

- 未获自动快照授权 → 跳过所有 git 操作
- 已获本地快照授权 → 最后 commit 一次,且只暂存当前主题目录
- 另获本次远程发布授权 → push 当前分支到其已配置 upstream;没有 upstream 时先报告,不要擅自选 `origin main`

```bash
cd <repo root>
git add atlas-output/<短名>-<yyyymmdd>/    # 把综合 MD / HTML / 最终 PROGRESS.md 封存
git commit -m "atlas(<短名>): pipeline complete — final export

格式:<MD+HTML / MD+HTML+视频 / MD only>
覆盖阶段:<列出走过的阶段>
灵魂问题:已闭环回答 / 未完整回答(说明)"

git push
```

- push 失败(网络 / 权限 / 冲突)时,在对话中告知用户具体错误信息 + 给出排查建议,**不要 force-push**
- push 成功后,在第七步的对话摘要里简短说明发布位置

### 第七步:在对话中给最终摘要

```
🎉 atlas 流程完成。

主产物:<短名>-atlas.md(共 XXXX 行)
覆盖阶段:[列出走过的阶段]
灵魂问题:"<...>"——[已 / 未] 完整回答

附加产物:
- <短名>-atlas.html(网页版,默认生成,已在浏览器里打开;用户明确不要时没有)
- stages/*/*.md(可单独读)
- PROGRESS.md(审计痕迹)

(仅在实际执行后显示:产物已本地封存 / 已发布到 <remote URL>)

下一步建议:
[根据用户的导出选择给出建议]
- (若选了视频脚本提示)Codex 用 `$deeparch-video-script <主题>`,Claude Code 用 `/deeparch-video-script <主题>`
- 通用建议:Codex 用 `$atlas <相邻主题>`,Claude Code 用 `/atlas <相邻主题>` 继续探索
```

---

## 注意事项

- **融合不是拼接**——必须加导读地图、过渡段、延伸阅读
- **过渡段是 atlas 的核心特色**——风格切换作为阅读节奏,不要省略
- **网页版默认生成**——不是可选项;用公用脚本 `scripts/md2html.py`,不要每次重写转换器
- **HTML 生成失败时**——优雅降级,告知用户"HTML 生成失败,但 MD 已完成",不影响主输出
- **文件呈现主输出在前**——用户最先看到综合 MD,而不是 stages 文件

---

## 反模式

1. **融合时简单拼接 stages 文件** —— 失去 atlas 综合长文的价值
2. **省略过渡段** —— 失去风格切换作为阅读节奏的核心特色
3. **HTML 生成失败时整体失败** —— 应该优雅降级
4. **不调用 progress-tracker 标记完成** —— PROGRESS.md 状态不一致
5. **文件呈现顺序错乱或硬编码宿主工具** —— 用户应先看到主输出,并使用当前宿主实际具备的能力
6. **融合后不重写各 stage 内部相对路径** —— 各 stage 内部的 `pics/...` / `src/...` 是相对各 stage 目录的;融合到顶层 atlas.md 后这些相对路径全部失效,图渲染不出来,代码引用断。**融合时必须自动重写为 `stages/0X-stage-name/pics/...` / `stages/0X-stage-name/src/...`**(修订记录里的历史描述保留原样,那是过去事件不影响阅读)。详见上文「2.0 路径重写」
7. **融合时简单 cat 各 stage 而不删 section** —— 各 stage 顶部的「约束清单速查」(各 stage 文档自包含纪律所要求)+ 末尾的「修订记录」(stage 内部审计)在综合长文里**变成 5 次约束重复 + 7 次修订记录冗余**,严重伤害阅读体验。**融合时必须用 awk 删除两类 section**;atlas.md 顶部统一列一次约束速查;修订记录在各 stage 子目录的 .md 里保留。详见上文「2.-1 各 stage 内部 section 删除」
8. **HTML 生成时把图片(`<figure>`)内嵌在 `<p>` 里** —— `<figure>` 是 block element,**HTML 标准禁止嵌套在 `<p>` 内**;浏览器看到 `<p><figure>...</figure></p>` 会**自动闭合 `<p>`**,但 SVG 内容跨多行 + 自动闭合的边界让 SVG 解析在某些标签处提前终止,后续 SVG `<text>` 内容被当成 HTML body 文本节点输出(用户视觉上是图只渲染半张,后面 SVG 文字"漏"成段落)。**修复**:markdown→HTML 转换器需要把"整行只是 `![alt](src)`"识别为 block-level 元素,直接生成 `<figure>...</figure>`(不包 `<p>`);同时 `is_block_start` 函数要把 image-only 行加入 block start 判断让段落不会跨过它。这是最容易踩的 markdown→HTML 转换坑之一。公用脚本 `scripts/md2html.py` 已经这样处理,并在结尾自检这一项;另写生成脚本时要照做
