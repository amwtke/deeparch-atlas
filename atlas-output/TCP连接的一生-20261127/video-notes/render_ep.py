"""带这一部片子自己的补丁渲染一集（不改视频仓库里的文件）。原样调用流水线的 pipeline.py，只在运行时改四处：

1. 读音：把同目录的 pronunciations-extra.json 并进流水线默认的多音字替换表（只影响配音文字，字幕仍显示原字）。
   zh 是整词替换；zh_regex 是带上下文的替换（比如 BIC 连同旁边的空格一起换，不碰 CUBIC）。两种都必须等长。
2. 字幕：流水线把英文句点当句末，「4.4 倍」「2.6.24」会被拆成两条字幕。这里让夹在字母数字之间的点不算句末。
3. 代码场景：流水线会吃掉第一行的前导空格。fix_code.py 把第一行的前导空格换成 U+2800，这里渲染时把它当空格画。
4. 配音缓存的键里本来就有替换之后的文字。pronunciations-extra.salt 只用来让缓存的指纹保持固定，不要改它。

第 2、3 处会改变画面，而画面缓存的键看不到这些补丁，所以要配一个单独的缓存目录（render-queue.sh 里设了 DEEPARCH_CACHE_DIR）。
渲染画面用的子进程会重新导入主程序文件，所以补丁写在本文件最外层，并且由本文件直接调用 pipeline.main()，
这样主程序文件就是本文件，每个子进程都会打上补丁；只有启动流水线那一步限定在主进程。
（第二轮渲染时用的是 runpy 把 pipeline.py 当主程序跑，子进程重新导入的是 pipeline.py，第 2、3 处补丁在子进程里没生效。）

用法: render_ep.py <vmd> [pipeline.py 的其它参数...]    自检: render_ep.py --selfcheck
视频仓库的位置取环境变量 DEEPARCH_VIDEO，默认 ~/workshop/deeparch-video；要用它的 venv 里的 python 运行。
"""
import hashlib, json, os, re, sys
from pathlib import Path

here = Path(__file__).resolve().parent
scripts = Path(os.environ.get("DEEPARCH_VIDEO", Path.home() / "workshop" / "deeparch-video")) / "scripts"
if str(scripts) not in sys.path: sys.path.insert(0, str(scripts))
_main = __name__ == "__main__"
if _main:
    args = [str(Path(a).resolve()) if a.endswith(".vmd") else a for a in sys.argv[1:]]
    os.chdir(scripts)

import narration_pipeline as npl
import render_cache

# 1. 读音
raw = (here / "pronunciations-extra.json").read_bytes()
conf = json.loads(raw); extra = conf["zh"]
assert all(len(k) == len(v) for k, v in extra.items()), "替换值必须和原词等长"
table = dict(npl._load_pronunciations()); table["zh"] = {**table.get("zh", {}), **extra}
rules = [(re.compile(a), b) for a, b in conf.get("zh_regex", [])]
class FilmRegex(npl.NarrationProcessor):
    langs = ("zh",)
    def process(self, text, lang):
        for rx, rep in rules:
            def f(m, rep=rep):
                assert len(m.group(0)) == len(rep), f"替换值必须和原词等长: {m.group(0)!r} -> {rep!r}"
                return rep
            text = rx.sub(f, text)
        return text
chain = npl.build_default_chain(table)
chain.insert(3, FilmRegex())        # 放在词表替换之后、补句读之前
npl._CHAIN = chain

# 4. 缓存指纹固定。FRAME_SALT 只进画面缓存的键：第 2、3 处补丁有变动时改它，旧画面就全部作废，配音缓存不受影响
FRAME_SALT = b"frame-patch-3"
salt_file = here / "pronunciations-extra.salt"
salt = salt_file.read_bytes() if salt_file.exists() else raw
_orig_fp = render_cache._fingerprint
def _fp(globs):
    v = _orig_fp(globs)
    if any("pronunciations" in g for g in globs): v = hashlib.sha256(v.encode() + salt).hexdigest()
    if "renderer.py" in globs: v = hashlib.sha256(v.encode() + FRAME_SALT).hexdigest()
    return v
render_cache._fingerprint = _fp

# 2. 字幕不在小数点、版本号、文件名里的点上断开
import renderer
_orig_split = renderer.split_subtitle_sentences
_DOT = ""
def _split(text):
    if not text: return _orig_split(text)
    return [s.replace(_DOT, ".") for s in _orig_split(re.sub(r"(?<=[A-Za-z0-9])\.(?=[A-Za-z0-9])", _DOT, text))]
renderer.split_subtitle_sentences = _split

# 3. 代码第一行的缩进。场景插件是流水线按文件单独加载的（不在 sys.modules 里），所以在它加载完以后改它自己的全局变量
_orig_reg = renderer._get_scene_registry
_patched = {"split": 0, "space": 0}
def _reg():
    first = renderer._scene_registry is None
    r = _orig_reg()
    if first:
        for fn in r.values():
            g = fn.__globals__
            if g.get("split_subtitle_sentences") is _orig_split: g["split_subtitle_sentences"] = _split; _patched["split"] += 1
            tr = g.get("_CODE_SPACE_TRANSLATION")
            if isinstance(tr, dict) and 0x2800 not in tr: g["_CODE_SPACE_TRANSLATION"] = {**tr, 0x2800: " "}; _patched["space"] += 1
    return r
renderer._get_scene_registry = _reg

for _m in list(sys.modules.values()):          # 已经按名字导入了原断句函数的模块，一并换掉
    if _m is not None and getattr(_m, "split_subtitle_sentences", None) is _orig_split:
        _m.split_subtitle_sentences = _split

if _main:
    probe = "内核重发了 4 次，拷了 10 MiB，fd 还给内核。socket 里的 sock，用 epoll 等。BIC 换成 CUBIC。"
    print("读音补充表:", len(extra), "项，带上下文的", len(rules), "项；自检:", probe, "->", npl.clean_narration(probe), flush=True)
    print("字幕断句自检:", _split("全机 TCP 内存是全机上限的 4.4 倍。到 2.6.24 才改，见 net/core/sock.c。"), flush=True)
    if "--selfcheck" in args:
        reg = renderer._get_scene_registry(); g = reg["code_explain" if "code_explain" in reg else "code"].__globals__
        print("场景插件:", len(reg), "个；打上补丁:", _patched, "；代码首行自检:", repr(g["_normalize_code_whitespace"]("\u2800\u2800x")))
        print("缓存指纹:", render_cache._fingerprint(tuple(render_cache._TTS_FP_GLOBS))[:16], "缓存目录:", os.environ.get("DEEPARCH_CACHE_DIR", "(默认)")); sys.exit(0)
    sys.argv = [str(scripts / "pipeline.py")] + args
    import pipeline
    pipeline.main()          # 不能用 runpy 把 pipeline.py 当主程序跑：那样子进程重新导入的是 pipeline.py，本文件的补丁打不上
