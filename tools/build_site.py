#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
堕天特区Ventangle规则书 静态站点构建脚本 (wcp2web / 5echm 同构数据结构)

功能：
1. 读取 data/toc.json 作为逻辑目录树唯一真源（Single Source of Truth）。
2. 为每个节点按前序 DFS 分配连续 ID (l0..lN / dN / divlist)，
   生成与 5echm.kagangtuya.top 100% 同构的：
   - webhelpcontents.htm  (左侧目录树)
   - webhelpindex.htm     (左侧扁平索引)
   - __generated__/topic-<id>.htm (无独立正文页的文件夹节点的自动目录索引页)
3. 检查 topics/ 下所有被引用的目标页面，若尚未存在则按标准 HTML 模板自动创建占位页
   （已手动编辑的页面绝不覆盖）。
4. 全量扫描 topics/ 下全部 HTML 文档，提取纯文本与一级物理目录分类，
   生成离线全文搜索索引 assets/search-index.js 与 data/search_filters.json。
"""

import html
import json
import os
import re
from urllib.parse import quote

SITE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(SITE_ROOT, "data")
TOPICS_DIR = os.path.join(SITE_ROOT, "topics")
GEN_DIR = os.path.join(SITE_ROOT, "__generated__")
ASSETS_DIR = os.path.join(SITE_ROOT, "assets")

SITE_TITLE = "堕天特区Ventangle规则书"

TAG_STRIP_RE = re.compile(r"<(script|style|noscript)[^>]*>[\s\S]*?</\1>", re.I)
HTML_TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.I | re.S)


def encode_rel_path(rel_path: str) -> str:
    parts = [p for p in rel_path.replace("\\", "/").split("/") if p]
    return "/".join(quote(p, safe="") for p in parts)


def relative_prefix(depth_from_root: int) -> str:
    return "../" * depth_from_root


def build_topic_placeholder(rel_path: str, title: str, breadcrumb: list[str], meta: dict) -> str:
    parts = [p for p in rel_path.replace("\\", "/").split("/") if p]
    # rel_path is inside topics/, so depth from SITE_ROOT is len(parts)
    # e.g. topics/核心规则书/前言.htm -> parts=['核心规则书','前言.htm'] -> depth_from_root=2 (../ to topics/, ../../ to root)
    depth_from_topics = len(parts) - 1
    depth_from_root = len(parts)
    to_topics = relative_prefix(depth_from_topics)
    to_root = relative_prefix(depth_from_root)

    use_statblock = bool(meta.get("statblock"))
    extra_css = (
        f'<link rel="stylesheet" href="{to_topics}stat-block.css">\n'
        if use_statblock
        else ""
    )
    source_hint = meta.get("source", "")
    page_hint = meta.get("pdf_page", "")
    desc = meta.get("summary", "该条目已按《堕天特区Ventangle规则书》目录架构建档，待补充正文内容。")

    source_line = ""
    if source_hint or page_hint:
        p_txt = f"（参考原书页码：P.{page_hint}）" if page_hint else ""
        source_line = f"<p><strong>出处来源：</strong>{html.escape(source_hint)}{html.escape(p_txt)}</p>\n"

    crumb_txt = " › ".join(breadcrumb)

    stat_demo = ""
    if use_statblock:
        stat_demo = """<div class="stat-block">
  <h5>条目名称（数据卡模板）</h5>
  <p class="sub-line">属性分类 / 等级或威胁度</p>
  <table class="stat-abilities">
    <tr><th>肉体</th><th>技术</th><th>精神</th><th>魅力</th><th>耐力</th><th>业力</th></tr>
    <tr><td class="c1">—</td><td class="c2">—</td><td class="c3">—</td><td class="c4">—</td><td class="c1">—</td><td class="c2">—</td></tr>
  </table>
  <h6>特性与能力</h6>
  <p>可在此填写敌对NPC或追猎者模板的<u>基础术语</u>、<u><em>术法/能力</em></u>与<em><u>装备</u></em>数据。</p>
  <h6>动作与攻击</h6>
  <p>待补充具体动作、射程、命中与伤害条目。</p>
</div>
"""

    return f"""<!-- coding: utf-8 -->
<html>
<head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{to_topics}style.css">
{extra_css}<script id="webhelpPrepaint" src="{to_root}assets/webhelp-prepaint.js" data-webhelp-kind="topic"></script>
<link id="webhelpTopicStyles" rel="stylesheet" href="{to_root}assets/webhelp-topic.css">
<link id="webhelpContentEnhanceStyles" rel="stylesheet" href="{to_root}assets/content-enhance.css">
<script id="webhelpContentEnhanceScript" src="{to_root}assets/content-enhance.js" defer></script>
<script src="{to_root}webhelp-content-bridge.js"></script>
</head>
<body>
<h2>{html.escape(title)}</h2>
{source_line}<p>{html.escape(desc)}</p>
{stat_demo}</body>
</html>
"""


def build_generated_index_page(node: dict) -> str:
    def render_ul(children: list[dict]) -> str:
        if not children:
            return ""
        items = []
        for ch in children:
            if ch["href"].startswith("__generated__/"):
                href = ch["href"][len("__generated__/"):]
            else:
                href = "../" + ch["href"]
            sub = render_ul(ch.get("children", []))
            items.append(f'<li><a href="{href}">{html.escape(ch["title"])}</a>{sub}</li>')
        return "<ul>" + "".join(items) + "</ul>"

    title_esc = html.escape(node["title"])
    sub_html = render_ul(node.get("children", []))
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        f"<title>{title_esc}</title>"
        '<script id="webhelpPrepaint" src="../assets/webhelp-prepaint.js" data-webhelp-kind="topic"></script>'
        '<link id="webhelpTopicStyles" rel="stylesheet" href="../assets/webhelp-topic.css">'
        '<link id="webhelpContentEnhanceStyles" rel="stylesheet" href="../assets/content-enhance.css">'
        '<script id="webhelpContentEnhanceScript" src="../assets/content-enhance.js" defer></script>'
        '<script src="../webhelp-content-bridge.js"></script>'
        "</head><body>"
        f"<h1>{title_esc}</h1>"
        "<p>目录页：从规则书目录节点自动生成</p>"
        "<p>该目录节点作为章节分组容器，以下为其下属条目列表：</p>"
        f"<h2>下级页面</h2>{sub_html}"
        "</body></html>\n"
    )


def assign_ids_and_prepare(nodes: list[dict], counter: list[int], divlist: list[int], breadcrumb: list[str], created_topics: list[str]):
    prepared = []
    for raw in nodes:
        nid = counter[0]
        counter[0] += 1
        title = raw["title"]
        topic = raw.get("topic")
        children_raw = raw.get("children") or []
        has_children = len(children_raw) > 0
        icon = raw.get("icon") or ("icons/1.gif" if has_children else "icons/11.gif")

        cur_crumb = breadcrumb + [title]

        if topic:
            rel_topic = topic.replace("\\", "/").lstrip("/")
            href = "topics/" + encode_rel_path(rel_topic)
            local_path = os.path.join(TOPICS_DIR, *rel_topic.split("/"))
            if not os.path.exists(local_path):
                os.makedirs(os.path.dirname(local_path), exist_ok=True)
                content = build_topic_placeholder(rel_topic, title, cur_crumb, raw)
                with open(local_path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(content)
                created_topics.append(rel_topic)
        else:
            href = f"__generated__/topic-{nid}.htm"
            divlist.append(nid)

        children = assign_ids_and_prepare(children_raw, counter, divlist, cur_crumb, created_topics)
        node = {
            "id": nid,
            "title": title,
            "topic": topic,
            "href": href,
            "icon": icon,
            "has_children": has_children,
            "is_generated": topic is None,
            "children": children,
        }
        prepared.append(node)
    return prepared


def render_toc_nodes(nodes: list[dict]) -> str:
    out = []
    for n in nodes:
        nid = n["id"]
        title_esc = html.escape(n["title"])
        href = n["href"]
        icon = n["icon"]
        if n["has_children"]:
            sub_html = render_toc_nodes(n["children"])
            out.append(
                f'<div class="nav-node">'
                f'<a href="#" onclick="return NodeClick({nid});"><img id="imgn{nid}" class="p" src="icons/tplus.gif" alt=""></a>'
                f'<a href="{href}" target="content" onclick="return LinkClick({nid},true,true);" ondblclick="return LinkDblClick({nid});" onmousedown="LinkClick({nid},true,true);">'
                f'<img id="img{nid}" class="p" src="{icon}" alt=""><span id="l{nid}" class="unselected">{title_esc}</span></a>'
                f'<div id="d{nid}" style="display:none; margin-left:16px">{sub_html}</div></div>'
            )
        else:
            out.append(
                f'<div class="nav-node">'
                f'<a href="{href}" target="content" onclick="return LinkClick({nid},false,true);">'
                f'<img class="p" src="{icon}" alt=""><span id="l{nid}" class="unselected">{title_esc}</span></a></div>'
            )
    return "\n".join(out)


def collect_index_links(nodes: list[dict], out: list[str]):
    for n in nodes:
        if not n["is_generated"]:
            out.append(f'<div><a href="{n["href"]}" target="content">{html.escape(n["title"])}</a></div>')
        collect_index_links(n["children"], out)


def write_generated_pages(nodes: list[dict]) -> int:
    # Clean stale generated files first
    if os.path.exists(GEN_DIR):
        for fn in os.listdir(GEN_DIR):
            if fn.startswith("topic-") and fn.endswith(".htm"):
                os.remove(os.path.join(GEN_DIR, fn))
    os.makedirs(GEN_DIR, exist_ok=True)

    count = 0
    def walk(ns):
        nonlocal count
        for n in ns:
            if n["is_generated"]:
                p = os.path.join(GEN_DIR, f'topic-{n["id"]}.htm')
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(build_generated_index_page(n))
                count += 1
            walk(n["children"])
    walk(nodes)
    return count


def write_webhelpcontents(nodes: list[dict], divlist: list[int]):
    tree_html = render_toc_nodes(nodes)
    divlist_str = ",".join(str(x) for x in divlist)
    doc = f"""<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>目录 - {html.escape(SITE_TITLE)}</title>
  <script src="assets/webhelp-prepaint.js" data-webhelp-kind="nav"></script>
  <link rel="stylesheet" href="assets/webhelp-nav.css">
  <script src="assets/webhelp-contents.js"></script>
</head>
<body class="nav-page contents-page">
  <section class="contents-tools" aria-label="目录工具">
    <div class="directory-filter">
      <label class="visually-hidden" for="directoryFilter">过滤当前目录</label>
      <input id="directoryFilter" type="search" placeholder="过滤当前目录……" autocomplete="off">
      <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/></svg>
    </div>
    <div class="tree-actions">
      <button id="expandSelectedButton" type="button" aria-label="展开当前项" title="展开当前项的下一级">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m8 9 4 4 4-4M5 19h14"/></svg>
      </button>
      <button id="collapseAllButton" type="button" aria-label="全部收起" title="收起所有目录项">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m8 15 4-4 4 4M5 5h14"/></svg>
      </button>
      <button id="previousTopicButton" type="button" aria-label="后退" title="后退">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>
      </button>
      <button id="nextTopicButton" type="button" aria-label="前进" title="前进">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>
      </button>
      <span class="filter-count" id="filterCount" aria-live="polite"></span>
    </div>
  </section>

  <div class="navigation-scroll" id="navigationScroll">
    <div class="navigation-loading" id="loading">正在生成目录……</div>
    <nav class="navigation-tree" id="navigationTree" aria-label="内容目录">
      <script>var divlist=[{divlist_str}];SetEnv(0,0);</script>
<div>{tree_html}</div>
    </nav>
  </div>
</body>
</html>
"""
    with open(os.path.join(SITE_ROOT, "webhelpcontents.htm"), "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)


def write_webhelpindex(nodes: list[dict]):
    links = []
    collect_index_links(nodes, links)
    body_links = "\n".join(links)
    doc = f"""<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>索引 - {html.escape(SITE_TITLE)}</title>
  <script src="assets/webhelp-prepaint.js" data-webhelp-kind="nav"></script>
  <link rel="stylesheet" href="assets/webhelp-nav.css">
  <script src="assets/webhelp-index.js" defer></script>
</head>
<body class="nav-page panel-page index-page">
  <main>
    <h1 class="panel-heading">索引</h1>
    <label class="visually-hidden" for="indexFilter">过滤索引</label>
    <input class="panel-input" id="indexFilter" type="search" placeholder="输入标题或路径……" autocomplete="off">
    <p class="panel-description" id="indexStatus" aria-live="polite">正在整理索引……</p>
    <ul class="index-list" id="indexList"></ul>
    <div id="indexSource" hidden>{body_links}</div>
  </main>
</body>
</html>
"""
    with open(os.path.join(SITE_ROOT, "webhelpindex.htm"), "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)


def build_offline_search_index():
    docs = []
    categories = set()

    for dirpath, _, filenames in os.walk(TOPICS_DIR):
        for fn in sorted(filenames):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in (".htm", ".html"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, TOPICS_DIR).replace("\\", "/")
            if rel.lower() == "分隔符.htm":
                continue

            parts = rel.split("/")
            category = parts[0] if len(parts) > 1 else "首页与说明"
            categories.add(category)

            raw = open(full, encoding="utf-8", errors="ignore").read()
            m_title = TITLE_RE.search(raw[:2000])
            title = html.unescape(WS_RE.sub(" ", m_title.group(1)).strip()) if m_title else os.path.splitext(fn)[0]

            body_clean = TAG_STRIP_RE.sub(" ", raw)
            text = html.unescape(WS_RE.sub(" ", HTML_TAG_RE.sub(" ", body_clean)).strip())

            docs.append({
                "title": title,
                "category": category,
                "path": rel,
                "url": "topics/" + encode_rel_path(rel),
                "text": text,
            })

    sorted_cats = sorted(categories)
    js_payload = (
        "window.VentangleSearchCategories = "
        + json.dumps(sorted_cats, ensure_ascii=False)
        + ";\nwindow.VentangleSearchIndex = "
        + json.dumps(docs, ensure_ascii=False)
        + ";\n"
    )
    with open(os.path.join(ASSETS_DIR, "search-index.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write(js_payload)

    with open(os.path.join(DATA_DIR, "search_filters.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"categories": sorted_cats, "defaultCategory": ""}, f, ensure_ascii=False, indent=2)

    return len(docs), sorted_cats


def main():
    toc_path = os.path.join(DATA_DIR, "toc.json")
    raw_toc = json.load(open(toc_path, encoding="utf-8"))

    counter = [0]
    divlist = []
    created_topics = []
    prepared = assign_ids_and_prepare(raw_toc, counter, divlist, [], created_topics)

    write_webhelpcontents(prepared, divlist)
    write_webhelpindex(prepared)
    gen_count = write_generated_pages(prepared)
    search_count, cats = build_offline_search_index()

    print(f"[BUILD OK] {SITE_TITLE}")
    print(f"  Total TOC nodes      : {counter[0]}")
    print(f"  Generated index pages: {gen_count} (__generated__/topic-*.htm)")
    print(f"  Newly created topics : {len(created_topics)}")
    print(f"  Search indexed docs  : {search_count} across {len(cats)} categories: {cats}")


if __name__ == "__main__":
    main()
