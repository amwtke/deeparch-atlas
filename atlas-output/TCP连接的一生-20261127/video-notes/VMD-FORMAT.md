# vmd 格式速查（这一部用到的部分）

完整规格在 `R/skills/deeparch-video-script/SKILL.md`（1376 行）。不用通读，这一页够用；拿不准时再去查那份的 563~893 行。和任务书冲突时以任务书为准。

## 文件骨架

```
# 第 3 集 How 阶段 — <白话集标题>

[intro-line] <一句话预告，复用标题里的技术词>

## 1 开场

[visual: spotlight]
现在我们来拆解 How 阶段
TCP 连接在内核里是怎么实现的？

[narration]
口播第一段。

口播第二段（段与段之间空一行，每段不超过 150 字）。

---

## 2 下一个场景
...
```

规则：

- 每个场景以 `## <序号> <场景名>` 开头，必须有 `[visual: ...]` 和 `[narration]`；场景之间用单独一行 `---` 分隔。最后一个场景后面也写 `---`。
- 场景序号从 1 连续编。
- 口播里不写 markdown（`**`、反引号、`#`）。
- 一个场景的口播可以有几段，每段不超过 150 字。讲不完就拆成两个场景。

## 场景类型

### spotlight：报幕，两三行大字

```
[visual: spotlight]
第一行大字
第二行大字

[narration]
...
```

只报幕，不讲原理。不放 sidebar，口播里不提硬条件编号。

### title：封面或扉页

```
[visual: title]
标题第一行
标题第二行

[narration]
...
```

### text：要点文字（可带 sidebar 和 example）

```
[visual: text title=这一屏的标题]
左边 2~7 行要点
每行不超过 22 个汉字

[sidebar]
右侧第一个框
右侧第二个框
右侧第三个框

[example]
例子第一段，写成完整的口语句子。

例子第二段。

[narration]
口播只讲概念；[example] 里的文字会自动接在口播后面被读出来，不要在口播里重复。
```

- `[sidebar]` 每框不超过 16 个汉字，3~5 框。不写 sidebar 时渲染器会自己从画面里抓英文词凑框，很难看，所以 text / ascii 场景都要写。
- `[example]` 可选。写了就会被读出来、计入口播。

### ascii：框图、表格、双栏对比

```
[visual: ascii title=两条路径对比]
┌──────────────┬──────────────────────────┐
│ 程序在读     │ 包直接进接收队列         │
├──────────────┼──────────────────────────┤
│ 程序占着记录 │ 包先放进待办队列         │
└──────────────┴──────────────────────────┘

[sidebar]
要点一
要点二

[narration]
...
```

- 按「列模型」写：只用半角空格补齐，一个汉字算 2 列，英文和框线算 1 列。主控会用脚本换成按像素对齐的版本，你不用管像素。
- 每行不超过 70 列，每图不超过 22 行。超了就拆成两个场景。
- 不用 `→`、`①` 这类字符（会变方块），用 `->` 和阿拉伯数字。流程用 `┌─┐` 框加 `▼`。

### layers：自上而下的几层

```
[visual: layers title=一次 write 往下走的几层]
第一层：一句话
第二层：一句话
第三层：一句话

[narration]
...
```

每行一层，3~8 层，每行不超过 34 个汉字。

### html_slide：整张图

```
[visual: html_slide image="pics/03-overview.png" title=图的标题]

[step: auto]
scroll auto

[narration]
先说图怎么读，再一块一块讲。
```

- 图片路径一律写 `pics/<名>.png`（合订稿里的 `stages/0X-…/pics/<名>.svg` 对应 `pics/<名>.png`，同名）。
- 同一张图可以连续用两个场景，分别讲上半和下半。
- 很高的图主控会另外处理成分屏滚动，你照常写 `[step: auto]` + `scroll auto`。

### code_explain：源码或终端输出，分段高亮

```
[visual: code_explain lang=c title="函数做什么（Linux 7.0 net/ipv4/tcp_ipv4.c）"]
<逐字抄来的连续代码，8~22 行>
===HIGHLIGHT===
lines=1-3
右侧说明第一行
右侧说明第二行
===HIGHLIGHT===
lines=7-9
右侧说明

[narration]
...
```

- `lines=` 从 1 开始数，指的是上面这段代码里的行号。一段代码切 2~5 个高亮块，每块右侧说明 1~4 行、每行不超过 18 个汉字。
- 标题里有空格或括号时整个标题用半角双引号包起来。
- 每行不超过 78 列（tab 算 4 列）。源码里的 tab 原样保留，主控会统一换成空格。行太长时可以在逗号或运算符后折成两行，不许改字符。
- `lang=` 写 c、bash、python、rust、diff 之一。

### 不用的类型

不用 facetime（没有人物照片，渲染器会自己搜图配错人）、diff、data、news_title、recap、analogy、adv_animation、timeline、statemap。时间线和状态变化一律画成 ascii 表。

## 总结卡

每集倒数第二个场景是总结卡。先写 JSON，再生成 PNG：

```
cd R && venv/bin/python scripts/summary_card.py "D/pics/epN-summary-card.json" -o "D/pics/epN-summary-card.png"
```

JSON 的字段照这个样子（pillars 4 个，items 6 个，gains 3 个；每个 `t` 不超过 10 个汉字，`d` 不超过 18 个汉字；icon 只用 db、link、stack、box、chart、check、gear、route、compass、eye、shield、bulb）：

```json
{
  "title": "这一集的名字",
  "subtitle": "TCP 连接的一生 · What",
  "tagline": "一句话说这一集的结论。",
  "pillars": [{"icon": "db", "t": "短词", "d": "一句短说明"}],
  "items": [{"icon": "chart", "t": "短词", "d": "带一个实测数的短句。"}],
  "gains_title": "带得走的",
  "gains": [{"icon": "eye", "t": "一句做法", "d": "短说明"}],
  "takeaway": "一句结论，**两个星号之间**的字会加重。"
}
```

场景写法：

```
[visual: html_slide image="pics/epN-summary-card.png" title=这一集的小结]

[step: auto]
scroll auto

[narration]
...
```

生成后用 Read 看一眼 PNG：没有文字溢出、没有方块字。
