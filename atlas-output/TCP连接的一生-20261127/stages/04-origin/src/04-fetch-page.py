#!/usr/bin/env python3
"""把一个网页(或一段本地取到的文本)存成纯文本存档，第 1 行是网址。

用法：
  python3 04-fetch-page.py <网址> <存档名>
      抓网页、纯文本或 PDF，转成文本存下来。
  <命令> | python3 04-fetch-page.py --stdin <网址> <存档名>
      把标准输入原样存成存档(例如 git show 的输出、旧源码文件的一段)。<网址> 写这段内容公开可查的地址。
选项：
  --force          覆盖已有的同名存档
  --orig <网址>    抓的是镜像或 web.archive.org 时，把原始网址记在第 2 行

存档名的格式：<零件字母>-<两位序号>-<小写英文短名>，例如 E-07-prequeue-removal。
存档写到本脚本旁边的 pages/<存档名>.txt。文件头 4 行：网址 / 原始网址(可空) / 抓取日期 / ----，正文从第 5 行开始。
状态码不是 200、或者取到的文字不到 300 个字符时不写文件，退出码 1。
"""
import datetime
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

PAGES = Path(__file__).resolve().parent / "pages"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
BLOCK = {"p", "div", "li", "ul", "ol", "tr", "table", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote",
         "section", "article", "header", "footer", "dt", "dd", "dl", "hr", "title", "td", "th", "form"}


class ToText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.pre = [], 0, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag == "pre":
            self.pre += 1
            self.out.append("\n")
        elif tag == "br" or tag in BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif tag == "pre":
            self.pre = max(0, self.pre - 1)
            self.out.append("\n")
        elif tag in BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self.skip:
            return
        self.out.append(data if self.pre else re.sub(r"\s+", " ", data))


def html_to_text(html):
    p = ToText()
    p.feed(html)
    lines = [ln.rstrip() for ln in "".join(p.out).split("\n")]
    out, blank = [], 0
    for ln in lines:
        if ln.strip() == "":
            blank += 1
            if blank > 1:
                continue
        else:
            blank = 0
        out.append(ln)
    return "\n".join(out).strip() + "\n"


def decode(data, ctype):
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I)
    for enc in ([m.group(1)] if m else []) + ["utf-8", "latin-1"]:
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


def main():
    args = sys.argv[1:]
    force = "--force" in args
    stdin = "--stdin" in args
    orig = ""
    if "--orig" in args:
        orig = args[args.index("--orig") + 1]
        del args[args.index("--orig"):args.index("--orig") + 2]
    args = [a for a in args if a not in ("--force", "--stdin")]
    if len(args) != 2:
        print(__doc__)
        sys.exit(2)
    url, name = args
    if not re.fullmatch(r"[A-Z]-\d\d\d?-[a-z0-9._-]+", name):
        print("存档名格式不对，应为 <字母>-<两位序号>-<小写英文短名>，例如 E-07-prequeue-removal")
        sys.exit(2)
    PAGES.mkdir(exist_ok=True)
    out = PAGES / (name + ".txt")
    if out.exists() and not force:
        print(f"已存在：{out}（要覆盖加 --force）")
        sys.exit(2)
    if stdin:
        text, status, kind, nbytes = sys.stdin.read(), 200, "标准输入", 0
    else:
        status, ctype, data = fetch(url)
        nbytes = len(data)
        if "pdf" in ctype.lower() or data[:5] == b"%PDF-":
            kind = "PDF"
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(data)
                f.flush()
                text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True,
                                      text=True, errors="replace").stdout
        else:
            raw = decode(data, ctype)
            if "html" in ctype.lower() or re.search(r"<(html|body|head|div|p|pre)\b", raw[:4000], re.I):
                kind, text = "网页", html_to_text(raw)
            else:
                kind, text = "纯文本", raw
    if status != 200 or len(text.strip()) < 300:
        print(f"没有存：状态码 {status}，取到 {len(text.strip())} 个字符。开头：{text.strip()[:200]!r}")
        sys.exit(1)
    for mark in ("Making sure you're not a bot", "Just a moment...", "Enable JavaScript and cookies to continue",
                 "Verifying you are human", "It appears that the following error occurred"):
        if mark in text[:3000]:
            print(f"没有存：取到的不是原文，是网站的拦截页或出错页（{mark!r}）。换一个镜像或 web.archive.org 再试。")
            sys.exit(1)
    head = [url, ("原始网址：" + orig) if orig else "", "抓取日期：" + datetime.date.today().isoformat(), "----"]
    out.write_text("\n".join(head) + "\n" + text, encoding="utf-8")
    n = text.count("\n")
    first = [ln.strip() for ln in text.split("\n") if ln.strip()][:3]
    print(f"已存 {out.name}（{kind}，状态码 {status}，{nbytes} 字节，正文 {n} 行）")
    for ln in first:
        print("  | " + ln[:110])


if __name__ == "__main__":
    main()
