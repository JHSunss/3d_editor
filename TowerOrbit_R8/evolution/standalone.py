"""Build a portable copy of the frozen HTML without links to unpublished local experiments."""
from pathlib import Path
import json
import re

HERE = Path(__file__).resolve().parent


def standalone():
    page = (HERE / "index.html").read_text(encoding="utf-8")
    history = re.search(r"^const historyRows=(.+);$", page, re.M)
    if not history:
        raise ValueError("Missing round descriptions")
    rows = json.loads(history[1])
    if len(rows) != 8:
        raise ValueError("Expected eight rounds")
    for row in rows:
        for tag in ("study", "note", "data"):
            del row[tag]
    page = page[:history.start(1)] + json.dumps(rows, separators=(",", ":"), ensure_ascii=False) + page[history.end(1):]
    page = re.sub(r'^<div class="refs">.*?</div>\n', '', page, flags=re.M)
    page = re.sub(r'^\s*for\(const key of \["study","note","csv"\]\).*?;\n', '', page, flags=re.M)
    page = re.sub(r'<a href="\.\./TowerOrbit_R8/index.html".*?</a>', '', page)
    page = page.replace("点击任一轮查看对照实验与原始记录", "点击任一轮查看试验依据与局限")
    page = page.replace("以上链接指向工作区中的本地实验文件，单独转发本页时可以直接读上方摘要。",
                        "本页可离线阅读。航线规则和合成试验复算方法见同一仓库的说明。")
    if '../' in page or '$(key).href' in page or 'class="refs"' in page:
        raise ValueError("Unexpected external reference")
    return page.encode("utf-8")


if __name__ == "__main__":
    (HERE / "TowerOrbit_R1-R8.html").write_bytes(standalone())
