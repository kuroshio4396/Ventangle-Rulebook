# -*- coding: utf-8 -*-
"""Build interactive 5echm-style quick-reference lookup pages for Ventangle.

Parses structured cards and tables directly from `topics/` (single source of
truth across CRB v1.0.2, SMZ v2.1, and EXP2 v1.0) and generates 6 interactive
lookup pages under `topics/速查/`:
  1. 能力与术法速查.htm
  2. 装备与武装速查.htm
  3. 敌对NPC速查.htm
  4. 追猎者速查.htm
  5. 神魔智地点与服务速查.htm
  6. 负面状态与术语速查.htm
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

from lxml import html as lxml_html

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ROOT / "topics"
QUICKREF_DIR = TOPICS / "速查"

FULLWIDTH_TRANS = str.maketrans("０１２３４５６７８９＋－～／（）：", "0123456789+-~/():")


def norm_num(text: str) -> str:
    return text.translate(FULLWIDTH_TRANS)


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def rel_href_from_quickref(target: Path) -> str:
    rel = target.relative_to(TOPICS).as_posix()
    return "../" + "/".join(quote(part) for part in rel.split("/"))


def parse_doc(path: Path):
    return lxml_html.fromstring(path.read_text(encoding="utf-8"))


def extract_cards(path: Path) -> list[dict]:
    doc = parse_doc(path)
    cards = []
    for card in doc.xpath('//div[contains(concat(" ", normalize-space(@class), " "), " vt-card ")]'):
        title_el = card.xpath('.//*[contains(@class, "vt-card-title")]')
        badge_el = card.xpath('.//*[contains(@class, "vt-card-badge")]')
        body_el = card.xpath('.//*[contains(@class, "vt-card-body")]')
        title = clean_text(title_el[0].text_content()) if title_el else ""
        badge = clean_text(badge_el[0].text_content()) if badge_el else ""
        cond = ""
        effect_parts = []
        flavor = ""
        weapons = []
        abilities = []

        if body_el:
            body = body_el[0]
            mode = None
            for child in body:
                tag = child.tag.lower() if isinstance(child.tag, str) else ""
                cls = child.get("class", "")
                txt = clean_text(child.text_content())
                if not txt:
                    continue
                if "vt-card-flavor" in cls:
                    flavor = txt
                    continue
                if tag == "p":
                    if txt.startswith("条件：") or txt.startswith("取得条件："):
                        cond = re.sub(r"^(?:取得)?条件：", "", txt).strip()
                    elif txt.startswith("效果："):
                        effect_parts.append(txt[len("效果："):].strip())
                    elif txt.startswith("武器："):
                        mode = "weapons"
                        rest = txt[len("武器："):].strip()
                        if rest:
                            weapons.append(rest)
                    elif txt.startswith("能力："):
                        mode = "abilities"
                        rest = txt[len("能力："):].strip()
                        if rest:
                            abilities.append(rest)
                    else:
                        effect_parts.append(txt)
                elif tag == "ul":
                    items = [clean_text(li.text_content()) for li in child.xpath("./li")]
                    items = [x for x in items if x]
                    if mode == "weapons":
                        weapons.extend(items)
                    elif mode == "abilities":
                        abilities.extend(items)
                    else:
                        effect_parts.extend(items)

        cards.append(
            {
                "title": title,
                "badge": badge,
                "cond": cond,
                "effect": " ".join(effect_parts).strip(),
                "flavor": flavor,
                "weapons": weapons,
                "abilities": abilities,
            }
        )
    return cards


def strip_brackets(name: str) -> str:
    s = name.strip()
    s = re.sub(r"^专属能力[：:]\s*", "", s)
    return s.strip()


def truncate(text: str, limit: int = 86) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# 1. Abilities Dataset (CRB + EXP2)
# ---------------------------------------------------------------------------
def build_abilities() -> list[dict]:
    items: list[dict] = []

    def norm_kind(raw: str) -> str:
        raw = raw.strip()
        if raw in ("赠礼", "天赋"):
            return "赠礼/天赋"
        if raw in ("术法", "法术"):
            return "术法/法术"
        if raw == "仪式":
            return "仪式"
        return raw or "其他"

    def norm_sys(sys_name: str) -> str:
        s = sys_name.replace("（二扩）", "").strip()
        if s in ("枪艺", "铳剧"):
            return "枪艺/铳剧"
        return s

    # CRB 10 systems (ordered logically)
    crb_sys_order = ["俗世", "斗争", "枪艺", "死神", "幻惑", "淫魔", "咒术", "暗黑", "祝福", "混沌"]
    crb_sys_dir = TOPICS / "核心规则书" / "系统档案夹" / "能力列表"
    for name in crb_sys_order:
        p = crb_sys_dir / f"{name}.htm"
        href = rel_href_from_quickref(p)
        sys_key = norm_sys(name)
        for c in extract_cards(p):
            kind = norm_kind(c["badge"])
            items.append(
                {
                    "name": strip_brackets(c["title"]),
                    "kind": kind,
                    "kindRaw": c["badge"],
                    "system": sys_key,
                    "systemLabel": name,
                    "book": "CRB",
                    "summary": truncate(c["effect"], 88),
                    "cond": c["cond"],
                    "detail": c["effect"],
                    "flavor": c["flavor"],
                    "href": href,
                    "sortCat": f"01-{sys_key}-{kind}",
                    "search": f"{c['title']} {c['badge']} {kind} {name} {sys_key} CRB {c['cond']} {c['effect']} {c['flavor']}",
                }
            )

    # CRB 10 origins + 10 classes signature abilities
    for folder, group_key, label_prefix in [
        (TOPICS / "核心规则书" / "个人档案夹" / "出身", "出身专属", "出身·"),
        (TOPICS / "核心规则书" / "个人档案夹" / "职业", "职业/倾向专属", "职业·"),
    ]:
        for p in sorted(folder.glob("*.htm")):
            href = rel_href_from_quickref(p)
            owner = p.stem
            for c in extract_cards(p):
                kind = norm_kind(c["badge"])
                items.append(
                    {
                        "name": strip_brackets(c["title"]),
                        "kind": kind,
                        "kindRaw": c["badge"],
                        "system": group_key,
                        "systemLabel": f"{label_prefix}{owner}",
                        "book": "CRB",
                        "summary": truncate(c["effect"], 88),
                        "cond": c["cond"] or f"{label_prefix}{owner} 专属",
                        "detail": c["effect"],
                        "flavor": c["flavor"],
                        "href": href,
                        "sortCat": f"02-{group_key}-{owner}",
                        "search": f"{c['title']} {c['badge']} {kind} {owner} {group_key} CRB 专属 {c['effect']} {c['flavor']}",
                    }
                )

    # EXP2 13 systems
    exp2_sys_order = ["泛用", "技术", "野兽", "俗世", "斗争", "铳剧", "死神", "幻惑", "淫魔", "咒术", "暗黑", "祝福", "混沌"]
    exp2_sys_dir = TOPICS / "规则扩展二扩" / "ExpansionFolder"
    for name in exp2_sys_order:
        p = exp2_sys_dir / f"{name}.htm"
        href = rel_href_from_quickref(p)
        sys_key = norm_sys(name)
        for c in extract_cards(p):
            kind = norm_kind(c["badge"])
            items.append(
                {
                    "name": strip_brackets(c["title"]),
                    "kind": kind,
                    "kindRaw": c["badge"],
                    "system": sys_key,
                    "systemLabel": f"{name}（二扩）",
                    "book": "EXP2",
                    "summary": truncate(c["effect"], 88),
                    "cond": c["cond"],
                    "detail": c["effect"],
                    "flavor": c["flavor"],
                    "href": href,
                    "sortCat": f"03-{sys_key}-{kind}",
                    "search": f"{c['title']} {c['badge']} {kind} {name} {sys_key} EXP2 二扩 {c['cond']} {c['effect']} {c['flavor']}",
                }
            )

    # EXP2 HunterFolder signature abilities
    exp2_origins = {"素人", "人造人", "修格斯", "海栖", "传令官", "哥布林之子", "鬼嗣"}
    exp2_hunter_dir = TOPICS / "规则扩展二扩" / "HunterFolder"
    for p in sorted(exp2_hunter_dir.glob("*.htm")):
        if p.stem == "追加妖精表":
            continue
        href = rel_href_from_quickref(p)
        owner = p.stem
        is_origin = owner in exp2_origins
        group_key = "出身专属" if is_origin else "职业/倾向专属"
        label_prefix = "二扩出身·" if is_origin else "二扩倾向·"
        for c in extract_cards(p):
            kind = norm_kind(c["badge"])
            items.append(
                {
                    "name": strip_brackets(c["title"]),
                    "kind": kind,
                    "kindRaw": c["badge"],
                    "system": group_key,
                    "systemLabel": f"{label_prefix}{owner}",
                    "book": "EXP2",
                    "summary": truncate(c["effect"], 88),
                    "cond": c["cond"] or f"{label_prefix}{owner} 专属",
                    "detail": c["effect"],
                    "flavor": c["flavor"],
                    "href": href,
                    "sortCat": f"04-{group_key}-{owner}",
                    "search": f"{c['title']} {c['badge']} {kind} {owner} {group_key} EXP2 二扩 专属 {c['effect']} {c['flavor']}",
                }
            )

    # EXP2 既存数据的变更方案 (2 modified flight abilities)
    chg_path = exp2_sys_dir / "既存数据的变更方案.htm"
    if chg_path.exists():
        href = rel_href_from_quickref(chg_path)
        for c in extract_cards(chg_path):
            if c["title"].startswith("《"):
                sys_key = "暗黑" if "月下" in c["title"] else "祝福"
                kind = norm_kind(c["badge"])
                items.append(
                    {
                        "name": strip_brackets(c["title"]) + "（飞行变更版）",
                        "kind": kind,
                        "kindRaw": c["badge"],
                        "system": sys_key,
                        "systemLabel": f"{sys_key}（变更方案）",
                        "book": "EXP2",
                        "summary": truncate(c["effect"], 88),
                        "cond": "采用二扩「飞行能力」变更方案时替换核心同名能力",
                        "detail": c["effect"],
                        "flavor": c["flavor"],
                        "href": href,
                        "sortCat": f"05-{sys_key}-{kind}",
                        "search": f"{c['title']} 飞行能力 变更方案 {sys_key} EXP2 {c['effect']} {c['flavor']}",
                    }
                )

    return items


# ---------------------------------------------------------------------------
# 2. Gear, Weapons, Services & Shops Dataset (CRB + EXP2 + SMZ)
# ---------------------------------------------------------------------------
def parse_price(badge: str) -> tuple[int, str]:
    nb = norm_num(badge)
    m = re.search(r"价格[：:]\s*([^\s·]+)", nb)
    if m:
        raw_p = m.group(1).strip()
    else:
        raw_p = nb.strip()
    m_num = re.search(r"(\d+)", raw_p)
    num = int(m_num.group(1)) if m_num else 0
    if not raw_p:
        raw_p = "—"
    return num, raw_p


def build_gear() -> list[dict]:
    items: list[dict] = []

    # CRB gear
    crb_gear_dir = TOPICS / "核心规则书" / "个人档案夹" / "装备与武装"
    crb_order = [
        ("电子装备", "肉体改造物"),
        ("魔术装备", "肉体改造物"),
        ("生化装备", "肉体改造物"),
        ("纳米装备", "肉体改造物"),
        ("道具", "道具/消耗品"),
        ("格斗", "武器改装"),
        ("利器", "武器改装"),
        ("祸鞭", "武器改装"),
        ("手枪", "武器改装"),
        ("突击步枪", "武器改装"),
        ("狙击步枪", "武器改装"),
        ("法杖", "武器改装"),
        ("圣物", "武器改装"),
        ("强化服", "武器改装"),
        ("诱惑", "武器改装"),
    ]
    for stem, cat in crb_order:
        p = crb_gear_dir / f"{stem}.htm"
        href = rel_href_from_quickref(p)
        for c in extract_cards(p):
            pnum, ptxt = parse_price(c["badge"])
            items.append(
                {
                    "name": c["title"],
                    "cat": cat,
                    "subcat": stem,
                    "price": pnum,
                    "priceText": ptxt,
                    "sortNum": pnum,
                    "sortCat": f"01-{cat}-{stem}",
                    "book": "CRB",
                    "summary": truncate(c["effect"], 84),
                    "cond": c["cond"],
                    "detail": c["effect"],
                    "flavor": c["flavor"],
                    "href": href,
                    "search": f"{c['title']} {cat} {stem} CRB {c['badge']} {c['cond']} {c['effect']} {c['flavor']}",
                }
            )

    # EXP2 TacticsFolder
    exp2_gear_dir = TOPICS / "规则扩展二扩" / "TacticsFolder"
    exp2_order = [
        ("赛博改造物", "肉体改造物"),
        ("法术改造物", "肉体改造物"),
        ("生体改造物", "肉体改造物"),
        ("纳米改造物", "肉体改造物"),
        ("道具", "道具/消耗品"),
        ("弓", "武器改装"),
        ("战友", "武器改装"),
        ("载具", "武器改装"),
        ("武术", "武器改装"),
        ("刀剑", "武器改装"),
        ("咒鞭", "武器改装"),
        ("手枪", "武器改装"),
        ("突击步枪", "武器改装"),
        ("狙击步枪", "武器改装"),
        ("法杖", "武器改装"),
        ("遗物", "武器改装"),
        ("装甲服", "武器改装"),
        ("诱惑", "武器改装"),
        ("NPC改装", "NPC改装"),
        ("特制弹药", "特制弹药"),
    ]
    for stem, cat in exp2_order:
        p = exp2_gear_dir / f"{stem}.htm"
        if not p.exists():
            continue
        href = rel_href_from_quickref(p)
        for c in extract_cards(p):
            pnum, ptxt = parse_price(c["badge"])
            items.append(
                {
                    "name": c["title"],
                    "cat": cat,
                    "subcat": f"{stem}（二扩）",
                    "price": pnum,
                    "priceText": ptxt,
                    "sortNum": pnum,
                    "sortCat": f"02-{cat}-{stem}",
                    "book": "EXP2",
                    "summary": truncate(c["effect"], 84),
                    "cond": c["cond"],
                    "detail": c["effect"],
                    "flavor": c["flavor"],
                    "href": href,
                    "search": f"{c['title']} {cat} {stem} EXP2 二扩 {c['badge']} {c['cond']} {c['effect']} {c['flavor']}",
                }
            )

    # EXP2 粒子机翼 flight variant
    chg_path = TOPICS / "规则扩展二扩" / "ExpansionFolder" / "既存数据的变更方案.htm"
    if chg_path.exists():
        href = rel_href_from_quickref(chg_path)
        for c in extract_cards(chg_path):
            if c["title"].startswith("【"):
                pnum, ptxt = parse_price(c["badge"])
                items.append(
                    {
                        "name": c["title"] + "（飞行变更版）",
                        "cat": "武器改装",
                        "subcat": "装甲服（变更方案）",
                        "price": pnum,
                        "priceText": ptxt,
                        "sortNum": pnum,
                        "sortCat": "02-武器改装-装甲服",
                        "book": "EXP2",
                        "summary": truncate(c["effect"], 84),
                        "cond": "采用二扩「飞行能力」变更方案时替换核心同名改装",
                        "detail": c["effect"],
                        "flavor": c["flavor"],
                        "href": href,
                        "search": f"{c['title']} 装甲服 强化服 飞行能力 变更方案 EXP2 {c['effect']} {c['flavor']}",
                    }
                )

    # SMZ universal services
    smz_shop = TOPICS / "区域设定神魔智" / "SystemFolder" / "购物.htm"
    if smz_shop.exists():
        href = rel_href_from_quickref(smz_shop)
        for c in extract_cards(smz_shop):
            pnum, ptxt = parse_price(c["badge"])
            sub_kind = c["badge"].split("·")[0].strip() if "·" in c["badge"] else "通用服务"
            items.append(
                {
                    "name": c["title"],
                    "cat": "神魔智服务",
                    "subcat": f"通用 · {sub_kind}",
                    "price": pnum,
                    "priceText": ptxt,
                    "sortNum": pnum,
                    "sortCat": "03-神魔智服务-通用",
                    "book": "SMZ",
                    "summary": truncate(c["effect"], 84),
                    "cond": c["cond"],
                    "detail": c["effect"],
                    "flavor": c["flavor"],
                    "href": href,
                    "search": f"{c['title']} 神魔智 通用服务 {c['badge']} SMZ {c['effect']} {c['flavor']}",
                }
            )

    # SMZ location-specific services/items/customs/slaves (exclude NPC cards)
    smz_map_dir = TOPICS / "区域设定神魔智" / "MapFolder"
    for p in sorted(smz_map_dir.glob("*.htm")):
        if p.stem == "各地点的使用方法":
            continue
        href = rel_href_from_quickref(p)
        loc_label = p.stem
        for c in extract_cards(p):
            if c["badge"].startswith("属性："):
                continue  # NPC card
            pnum, ptxt = parse_price(c["badge"])
            raw_kind = c["badge"].split("·")[0].strip() if "·" in c["badge"] else ""
            if raw_kind.startswith("服务"):
                cat = "神魔智服务"
            elif raw_kind.startswith("道具"):
                cat = "道具/消耗品"
            else:
                cat = "神魔智特调/奴隶"
            subcat = f"{loc_label}" + (f" · {raw_kind}" if raw_kind else "")
            items.append(
                {
                    "name": c["title"],
                    "cat": cat,
                    "subcat": subcat,
                    "price": pnum,
                    "priceText": ptxt,
                    "sortNum": pnum,
                    "sortCat": f"04-{cat}-{loc_label}",
                    "book": "SMZ",
                    "summary": truncate(c["effect"], 84),
                    "cond": c["cond"],
                    "detail": c["effect"],
                    "flavor": c["flavor"],
                    "href": href,
                    "search": f"{c['title']} {cat} {subcat} SMZ 神魔智 {c['badge']} {c['effect']} {c['flavor']}",
                }
            )

    return items


# ---------------------------------------------------------------------------
# 3. Enemies & NPCs Dataset (CRB + SMZ + EXP2)
# ---------------------------------------------------------------------------
def parse_npc_badge(badge: str) -> tuple[str, str, int, int, str]:
    nb = norm_num(badge)
    # Determine attr (人/妖/机/异) and group (暴徒/集群 vs 单体)
    group = "暴徒/集群" if ("暴徒" in nb or "集群" in nb) else "单体"
    attr = "人"
    for a in ("人", "妖", "机", "异"):
        if re.search(rf"(?:属性[：:]|/\s*){a}(?:\s|/|$|·)", nb):
            attr = a
            break
    m_lv = re.search(r"Lv\.?\s*(\d+)", nb, re.IGNORECASE)
    lv = int(m_lv.group(1)) if m_lv else 0
    m_hp = re.search(r"(?:耐力|矜持)\s*(\d+)", nb)
    hp = int(m_hp.group(1)) if m_hp else 0
    hp_label = f"{hp}" if hp else "—"
    return attr, group, lv, hp, hp_label


def build_enemies() -> list[dict]:
    items: list[dict] = []

    def add_npc_card(c: dict, book: str, source_label: str, href: str, attr_hint: str | None = None):
        attr, group, lv, hp, hp_label = parse_npc_badge(c["badge"])
        if attr_hint:
            attr = attr_hint
        attr_display = f"{attr}（暴徒/集群）" if group == "暴徒/集群" else attr
        brief_parts = []
        if c["weapons"]:
            brief_parts.append("武器：" + " / ".join(w.split("（")[0].split("(")[0].strip() for w in c["weapons"][:3]))
        if c["abilities"]:
            ab_names = re.findall(r"《[^《》]+》", " ".join(c["abilities"]))
            if ab_names:
                brief_parts.append("能力：" + "".join(ab_names[:4]))
            else:
                brief_parts.append("能力：" + truncate(c["abilities"][0], 30))
        summary = " ｜ ".join(brief_parts) if brief_parts else truncate(c["flavor"], 70)

        items.append(
            {
                "name": c["title"],
                "attr": attr,
                "attrDisplay": attr_display,
                "group": group,
                "level": lv,
                "levelText": f"Lv.{lv}",
                "hpNum": hp,
                "hpText": hp_label,
                "sortNum": lv,
                "sortCat": f"{attr}-{lv:02d}",
                "book": book,
                "source": source_label,
                "summary": truncate(summary, 90),
                "weapons": c["weapons"],
                "abilities": c["abilities"],
                "detail": "",
                "flavor": c["flavor"],
                "href": href,
                "search": f"{c['title']} {attr} {group} Lv.{lv} {book} {source_label} {' '.join(c['weapons'])} {' '.join(c['abilities'])} {c['flavor']}",
            }
        )

    # CRB enemies (74)
    crb_dir = TOPICS / "核心规则书" / "主持人档案夹" / "敌对NPC"
    for attr in ("人", "妖", "机", "异"):
        p = crb_dir / f"属性-{attr}.htm"
        href = rel_href_from_quickref(p)
        for c in extract_cards(p):
            add_npc_card(c, "CRB", f"核心·属性{attr}", href, attr_hint=attr)

    # SMZ NPCs (39)
    smz_dir = TOPICS / "区域设定神魔智" / "MapFolder"
    for p in sorted(smz_dir.glob("*.htm")):
        if p.stem == "各地点的使用方法":
            continue
        href = rel_href_from_quickref(p)
        for c in extract_cards(p):
            if c["badge"].startswith("属性："):
                add_npc_card(c, "SMZ", p.stem, href)

    # EXP2 enemies (54)
    exp2_dir = TOPICS / "规则扩展二扩" / "EnemyFolder"
    for attr in ("人", "妖", "机", "异"):
        p = exp2_dir / f"属性-{attr}.htm"
        href = rel_href_from_quickref(p)
        for c in extract_cards(p):
            add_npc_card(c, "EXP2", f"二扩·属性{attr}", href, attr_hint=attr)

    return items


# ---------------------------------------------------------------------------
# 4. Hunters: Origins, Classes, EXP2 Options & 20 Templates (53)
# ---------------------------------------------------------------------------
def build_hunters() -> list[dict]:
    items: list[dict] = []

    def first_intro(doc) -> str:
        paras = []
        for p in doc.xpath("//body/p"):
            if p.xpath(".//img"):
                continue
            t = clean_text(p.text_content())
            if len(t) >= 12 and not t.startswith("——") and not t.startswith("――"):
                paras.append(t)
                if len(paras) >= 2:
                    break
        return " ".join(paras)

    # CRB 10 origins & 10 classes
    for folder, cat, book in [
        (TOPICS / "核心规则书" / "个人档案夹" / "出身", "核心出身", "CRB"),
        (TOPICS / "核心规则书" / "个人档案夹" / "职业", "核心职业", "CRB"),
    ]:
        for p in sorted(folder.glob("*.htm")):
            doc = parse_doc(p)
            h2 = doc.xpath("//h2")
            title = clean_text(h2[0].text_content()) if h2 else p.stem
            cards = extract_cards(p)
            sig = f"{strip_brackets(cards[0]['title'])}（{cards[0]['badge']}）" if cards else "—"
            sig_eff = cards[0]["effect"] if cards else ""
            intro = first_intro(doc)
            href = rel_href_from_quickref(p)
            items.append(
                {
                    "name": title,
                    "cat": cat,
                    "book": book,
                    "sig": sig,
                    "summary": truncate(sig_eff or intro, 82),
                    "detail": (f"专属能力效果：{sig_eff}\n" if sig_eff else "") + intro,
                    "flavor": cards[0]["flavor"] if cards else "",
                    "href": href,
                    "sortCat": f"01-{cat}",
                    "search": f"{title} {cat} {book} {sig} {sig_eff} {intro}",
                }
            )

    # EXP2 13 hunter options
    exp2_origins = {"素人", "人造人", "修格斯", "海栖", "传令官", "哥布林之子", "鬼嗣"}
    exp2_dir = TOPICS / "规则扩展二扩" / "HunterFolder"
    for p in sorted(exp2_dir.glob("*.htm")):
        if p.stem == "追加妖精表":
            continue
        doc = parse_doc(p)
        h2 = doc.xpath("//h2")
        title = clean_text(h2[0].text_content()) if h2 else p.stem
        cat = "二扩出身" if p.stem in exp2_origins else "二扩倾向"
        cards = extract_cards(p)
        sig = f"{strip_brackets(cards[0]['title'])}（{cards[0]['badge']}）" if cards else "无固定专属能力（见规则）"
        sig_eff = cards[0]["effect"] if cards else ""
        intro = first_intro(doc)
        href = rel_href_from_quickref(p)
        items.append(
            {
                "name": title,
                "cat": cat,
                "book": "EXP2",
                "sig": sig,
                "summary": truncate(sig_eff or intro, 82),
                "detail": (f"专属能力效果：{sig_eff} " if sig_eff else "") + intro,
                "flavor": cards[0]["flavor"] if cards else "",
                "href": href,
                "sortCat": f"02-{cat}",
                "search": f"{title} {cat} EXP2 二扩 {sig} {sig_eff} {intro}",
            }
        )

    # CRB 20 template hunters
    tpl_overview = TOPICS / "核心规则书" / "追猎者档案夹" / "模板追猎者.htm"
    doc = parse_doc(tpl_overview)
    for tr in doc.xpath("//table[@class='part']//tr[position()>1]"):
        tds = tr.xpath("./td")
        if len(tds) < 5:
            continue
        no = clean_text(tds[0].text_content())
        name = clean_text(tds[1].text_content())
        a = tds[1].xpath(".//a/@href")
        role = clean_text(tds[2].text_content())
        intro = clean_text(tds[3].text_content())
        page_ref = clean_text(tds[4].text_content())
        target_rel = a[0] if a else ""
        # Resolve relative to 追猎者档案夹/
        href = "../" + "/".join(quote(x) for x in ["核心规则书", "追猎者档案夹"]) + "/" + target_rel
        items.append(
            {
                "name": f"#{no.zfill(2)} {name}",
                "cat": "模板追猎者",
                "book": "CRB",
                "sig": f"倾向：{role}（{page_ref}）",
                "summary": intro,
                "detail": f"预设定位：{role} · 原书页码：{page_ref}。{intro}",
                "flavor": "",
                "href": href,
                "sortCat": f"03-模板-{no.zfill(2)}",
                "search": f"{name} 模板追猎者 {role} {intro} {page_ref} CRB",
            }
        )

    return items


# ---------------------------------------------------------------------------
# 5. Shenmozhi D66 Locations & Facilities (31)
# ---------------------------------------------------------------------------
def build_smz_locations() -> list[dict]:
    items: list[dict] = []
    overview = TOPICS / "区域设定神魔智" / "MapFolder" / "各地点的使用方法.htm"
    doc = parse_doc(overview)
    fac_keys = [
        ("饮食店", 4),
        ("街娼", 5),
        ("娼馆", 6),
        ("旅店", 7),
        ("赌场", 8),
        ("社交场所", 9),
        ("观光景点", 10),
        ("温泉", 11),
    ]
    base_dir = overview.parent
    for tr in doc.xpath("//table[@class='part']//tr[position()>1]"):
        tds = tr.xpath("./td")
        if len(tds) < 13:
            continue
        d66 = clean_text(tds[0].text_content())
        name = clean_text(tds[1].text_content())
        a = tds[1].xpath(".//a/@href")
        href_rel = a[0] if a else ""
        summary = clean_text(tds[3].text_content())
        npc = clean_text(tds[12].text_content())

        facs: list[str] = []
        row_cells = {}
        for fk, idx in fac_keys:
            cell = clean_text(tds[idx].text_content())
            row_cells[fk] = cell or "—"
            if cell:
                facs.append(fk)
        if npc:
            facs.append("有代表NPC")

        # Pull brief scene & service notes from the location page
        detail_text = ""
        if href_rel:
            from urllib.parse import unquote
            loc_file = base_dir / unquote(href_rel)
            if loc_file.exists():
                ldoc = parse_doc(loc_file)
                bits = []
                for h3 in ldoc.xpath("//h3"):
                    ht = clean_text(h3.text_content())
                    if ht in ("情景", "服务") or ht.startswith("特殊规则"):
                        sib = h3.getnext()
                        sec_txt = []
                        while sib is not None and sib.tag.lower() != "h3":
                            t = clean_text(sib.text_content())
                            if t:
                                sec_txt.append(t)
                            sib = sib.getnext()
                        if sec_txt:
                            bits.append(f"【{ht}】" + truncate(" ".join(sec_txt), 110))
                detail_text = " ".join(bits[:3])
            href = "../" + "/".join(quote(x) for x in ["区域设定神魔智", "MapFolder"]) + "/" + href_rel
        else:
            href = ""

        items.append(
            {
                "name": name,
                "d66": d66,
                "summary": summary,
                "f_food": row_cells["饮食店"],
                "f_street": row_cells["街娼"],
                "f_brothel": row_cells["娼馆"],
                "f_inn": row_cells["旅店"],
                "f_casino": row_cells["赌场"],
                "f_social": row_cells["社交场所"],
                "f_sight": row_cells["观光景点"],
                "f_onsen": row_cells["温泉"],
                "npc": npc or "—",
                "facilities": facs,
                "detail": detail_text or summary,
                "flavor": "",
                "href": href,
                "search": f"{d66} {name} {summary} {npc} {' '.join(facs)} {detail_text}",
            }
        )
    return items


# ---------------------------------------------------------------------------
# 6. Statuses, BS, Attributes & Weapon Traits (CRB + EXP2)
# ---------------------------------------------------------------------------
def build_terms() -> list[dict]:
    crb_bs_href = rel_href_from_quickref(TOPICS / "核心规则书" / "系统档案夹" / "负面状态与角色属性.htm")
    crb_wp_href = rel_href_from_quickref(TOPICS / "核心规则书" / "系统档案夹" / "武器的能力与特殊效果.htm")
    exp2_bs_href = rel_href_from_quickref(TOPICS / "规则扩展二扩" / "SystemFolder" / "新增的状态与BS.htm")
    exp2_wp_href = rel_href_from_quickref(TOPICS / "规则扩展二扩" / "SystemFolder" / "新增的武器能力.htm")

    raw = [
        # BS
        ("「BS：恐怖」", "负面状态 BS", "CRB", "使失误值上升对应强度；精神萎缩，攻击与反击更易失手。战斗结束后解除；属性机/异免疫。", crb_bs_href),
        ("「BS：拘束」", "负面状态 BS", "CRB", "使失误值上升对应强度；被触手、关节技等限制行动而露出破绽。战斗结束后解除。", crb_bs_href),
        ("「BS：混乱」", "负面状态 BS", "CRB", "使失误值上升对应强度；陷入困惑难以集中战斗。战斗结束后解除；属性机/异免疫。", crb_bs_href),
        ("「BS：羞耻」", "负面状态 BS", "CRB", "使失误值上升对应强度；衣衫破碎或私处暴露导致心理动摇。战斗结束后解除；属性机/异免疫。", crb_bs_href),
        ("「BS：发情」", "负面状态 BS", "CRB", "使失误值上升对应强度；被媚药或魅惑勾起强烈性欲难以冷静。战斗结束后解除；属性机/异免疫。", crb_bs_href),
        ("「BS：破灭」", "负面状态 BS", "EXP2", "强力厄运诅咒。计入失误值，且强度达 3 时矜持立即归 0（视为昏厥归零）。战斗结束不解除，持续至情节结束，可通过「放松」代替常规效果降低 1 点强度。", exp2_bs_href),
        # Combat / Rule States
        ("永续BS", "战斗/规则状态", "EXP2", "无法减轻、无效化或解除的 BS；只要赋予源（能力/改造物）仍在即持续生效，且失误值上升同样影响准备阶段的业力判定。", exp2_bs_href),
        ("无法移动状态", "战斗/规则状态", "EXP2", "无法进行「移动」。施加者退场或撤销时解除；自身或零距离友方消耗 1 次行动通过业力判定（运动），或以非「移动」方式改变距离（如《跃迁》）可解除。", exp2_bs_href),
        ("持续伤害X（属性）", "战斗/规则状态", "EXP2", "每回合结束时承受 X 点对应属性伤害（不受增伤影响，可被减轻）。同源不叠加，不同来源分别结算；战斗结束或满足特定条件解除。", exp2_bs_href),
        ("捕获状态X（属性）", "战斗/规则状态", "EXP2", "与施加者距离立即变为零距离，同时承受「无法移动状态」与「持续伤害X（属性）」；施加者移动时一并被带走。「无法移动状态」解除时一并解除。", exp2_bs_href),
        ("骑乘状态", "战斗/规则状态", "EXP2", "骑乘具「可供骑乘」或「骑乘装备」的武器时进入：业力判定（运动）+2，且 1 次行动内可额外用另一武器攻击 1 次。若大失败则强制解除并缴械，须选择承受 3 点昏厥伤害或失去坐骑（事后 50 信誉修复）。", exp2_bs_href),
        ("飞行能力", "战斗/规则状态", "EXP2", "业力判定（运动）+2，攀墙等行为可自动成功；飞行中陷入「无法移动状态」会因坠落受到昏厥伤害。", exp2_bs_href),
        ("装备（状态）", "战斗/规则状态", "EXP2", "武器已随身携带并随时可用。被缴械视为未装备；「无法常用」武器在战斗中展开装备需消耗 1 个行动次序（该次序无法法术/移动/行动）。", exp2_bs_href),
        ("条件（改造/能力）", "战斗/规则状态", "EXP2", "未满足所标注的前置条件（如特定改造物或能力）时，对应条目无法发挥效果。", exp2_bs_href),
        # Character Attributes
        ("属性：人", "角色属性", "CRB", "普通人类、人造人、强改者，以及未显神身的现人神与高智慧野兽。", crb_bs_href),
        ("属性：妖", "角色属性", "CRB", "妖精、神明、魅魔、吸血鬼、换身灵等大变革后诞生的灵性存在。", crb_bs_href),
        ("属性：机", "角色属性", "CRB", "机器人、无人机与安保机械等电子程序驱动存在。免疫「屈服」「魅惑」伤害及恐怖/混乱/羞耻/发情等精神 BS。", crb_bs_href),
        ("属性：异", "角色属性", "CRB", "僵尸、史莱姆、树绳妖、异形虫等低智或异质存在。免疫「屈服」「魅惑」伤害及精神类 BS。", crb_bs_href),
        ("属性：暴徒 / 集群", "角色属性", "CRB", "由多名成员构成、作为单一数据结算的 NPC 集团；受「压制/镇压」攻击时伤害 +2。", crb_bs_href),
        # Weapon Traits
        ("枪械", "武器特性", "CRB", "标记该武器属于枪械分类，触发枪艺/铳剧、智能联结、特制弹药等相关效果。", crb_wp_href),
        ("无法常用", "武器特性", "CRB", "无法在日常或突发战斗中直接拿出，携带公开移动会遭盘问，须在预知战斗前提前展开（或战斗中耗 1 次序展开）。", crb_wp_href),
        ("奇效值-X / 特殊值-X", "武器特性", "CRB", "使用该武器进行等级判定时，奇效值（特殊值）降低 X，更易打出暴击。", crb_wp_href),
        ("压制 / 镇压", "武器特性", "CRB", "大范围扫射或冲击效果；对「暴徒/集群」造成的伤害 +2。", crb_wp_href),
        ("战斗噪音", "武器特性", "CRB", "使用时会产生巨大声响，在非隔音区域容易引来敌方增援或警备人员。", crb_wp_href),
        ("对○伤害+X", "武器特性", "CRB", "对指定角色属性（人/妖/机/异）造成的伤害额外增加 X 点。", crb_wp_href),
        ("缴械", "武器特性", "CRB", "使目标的 1 件武器在后续战斗中无法使用；目标须在自己回合消耗 1 次「行动」重新拾起/恢复使用。", crb_wp_href),
        ("缴械无效", "武器特性", "CRB", "该武器（通常为肉体一部分或全身着装）不会受到「缴械」效果影响。", crb_wp_href),
        ("射程提升 / 射程延长", "武器特性", "CRB", "攻击或反击时可主动令业力 +1，使本回合该武器射程延长 1 个阶段（不可重复叠加）。", crb_wp_href),
        ("〇〇限定", "武器特性", "EXP2", "仅满足指定条件（如所属能力系统或已植入特定改造物）的角色方可装备；失去前置改造物时无法使用。", exp2_wp_href),
        ("可供骑乘", "武器特性", "EXP2", "装备者可在战斗开始时或以「法术」形式进入「骑乘状态」；即使不骑乘也可正常使用。", exp2_wp_href),
        ("骑乘装备", "武器特性", "EXP2", "非「骑乘状态」下不视为已装备，且无法用以攻击或反击（常见于机械载具）。", exp2_wp_href),
        ("致命失误值+X", "武器特性", "EXP2", "使用该武器进行等级判定时，致命失误（大失败）判定线提高 X 点，更易走火或失误。", exp2_wp_href),
        ("致命失误值-X", "武器特性", "EXP2", "使用该武器进行等级判定时，致命失误（大失败）判定线降低 X 点，稳定性极高。", exp2_wp_href),
        ("武器NPC", "武器特性", "EXP2", "该武器同时视作一名 NPC，可记入人脉、作为 E-Role 对象，并可适用「NPC改装」。", exp2_wp_href),
    ]

    items = []
    for name, cat, book, desc, href in raw:
        items.append(
            {
                "name": name,
                "cat": cat,
                "book": book,
                "summary": desc,
                "detail": desc,
                "flavor": "",
                "href": href,
                "sortCat": f"{cat}-{book}",
                "search": f"{name} {cat} {book} {desc}",
            }
        )
    return items


# ---------------------------------------------------------------------------
# HTML Shell Renderer (Matches 5echm topic shell + blue-white theme, no breadcrumbs)
# ---------------------------------------------------------------------------
def render_quickref_page(
    filename: str,
    title: str,
    meta_pill: str,
    intro_html: str,
    config: dict,
) -> Path:
    cfg_json = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
    html = f"""<!-- coding: utf-8 -->
<html>
<head><meta charset="utf-8">
<title>{title}</title>
<link rel="stylesheet" href="../style.css">
<script id="webhelpPrepaint" src="../../assets/webhelp-prepaint.js" data-webhelp-kind="topic"></script>
<link id="webhelpTopicStyles" rel="stylesheet" href="../../assets/webhelp-topic.css">
<link id="webhelpContentEnhanceStyles" rel="stylesheet" href="../../assets/content-enhance.css">
<link rel="stylesheet" href="../../assets/vt-quickref.css">
<script id="webhelpContentEnhanceScript" src="../../assets/content-enhance.js" defer></script>
<script src="../../webhelp-content-bridge.js"></script>
</head>
<body>
<h2>{title}</h2>
<div class="vt-meta-bar"><span class="vt-pill">{meta_pill}</span></div>
{intro_html}
<div id="vtQuickRefApp"><p>正在载入交互式速查表……</p></div>
<script src="../../assets/vt-quickref.js"></script>
<script>
(function () {{
  var cfg = {cfg_json};
  if (typeof window.initVentangleQuickRef === "function") {{
    window.initVentangleQuickRef(cfg);
  }}
}})();
</script>
</body>
</html>
"""
    out = QUICKREF_DIR / filename
    out.write_text(html, encoding="utf-8")
    return out


def main():
    abilities = build_abilities()
    gear = build_gear()
    enemies = build_enemies()
    hunters = build_hunters()
    smz_locs = build_smz_locations()
    terms = build_terms()

    # 1. 能力与术法速查.htm
    ab_sys_opts = [
        {"value": x, "label": x}
        for x in [
            "俗世", "斗争", "枪艺/铳剧", "死神", "幻惑", "淫魔", "咒术", "暗黑", "祝福", "混沌",
            "泛用", "技术", "野兽", "出身专属", "职业/倾向专属",
        ]
    ]
    render_quickref_page(
        "能力与术法速查.htm",
        "Ventangle 能力大全速查表",
        f"全量交互式速查 · 核心 CRB + 二扩 EXP2 共 {len(abilities)} 项能力",
        "<p>汇总核心规则书与二扩全部通用能力、专属能力及飞行变更方案；支持关键词实时检索、类别/系别/出处多维勾选筛选，点击任意行可展开完整效果与风味文本。</p>",
        {
            "placeholder": "搜索能力名称、效果关键词、BS或出处（支持空格多关键词，如：枪械 优势）……",
            "filters": [
                {
                    "key": "kind",
                    "label": "能力类别",
                    "options": [
                        {"value": "赠礼/天赋", "label": "赠礼 / 天赋"},
                        {"value": "术法/法术", "label": "术法 / 法术"},
                        {"value": "仪式", "label": "仪式"},
                    ],
                },
                {"key": "system", "label": "系别归属", "options": ab_sys_opts},
                {
                    "key": "book",
                    "label": "收录出处",
                    "options": [
                        {"value": "CRB", "label": "核心规则书 (CRB)"},
                        {"value": "EXP2", "label": "二扩目录 (EXP2)"},
                    ],
                },
            ],
            "sorts": [
                {"value": "default", "label": "默认顺序"},
                {"value": "name", "label": "名称拼音"},
                {"value": "cat", "label": "按系别排序"},
            ],
            "columns": [
                {"key": "name", "label": "能力名称", "width": "18%"},
                {"key": "kind", "label": "类别", "type": "badge", "width": "11%"},
                {"key": "systemLabel", "label": "系别 / 归属", "width": "14%"},
                {"key": "book", "label": "出处", "type": "book", "width": "8%"},
                {"key": "summary", "label": "效果摘要", "type": "rich"},
            ],
            "items": abilities,
        },
    )

    # 2. 装备与武装速查.htm
    render_quickref_page(
        "装备与武装速查.htm",
        "Ventangle 装备、武装与商店大全速查表",
        f"全量交互式速查 · CRB + EXP2 + SMZ 共 {len(gear)} 项",
        "<p>汇总核心规则书、二扩全部肉体改造物、武器改装、道具、特制弹药、NPC改装，以及神魔智街通用服务与各地点专属商品/特调/奴隶；支持按价格区间与大类组合检索。</p>",
        {
            "placeholder": "搜索装备、改造物、武装改装、特制弹药、神魔智商店或效果关键词……",
            "filters": [
                {
                    "key": "cat",
                    "label": "物品大类",
                    "options": [
                        {"value": "肉体改造物", "label": "肉体改造物"},
                        {"value": "道具/消耗品", "label": "道具 / 消耗品"},
                        {"value": "武器改装", "label": "武器改装"},
                        {"value": "特制弹药", "label": "特制弹药"},
                        {"value": "NPC改装", "label": "NPC改装"},
                        {"value": "神魔智服务", "label": "神魔智服务"},
                        {"value": "神魔智特调/奴隶", "label": "神魔智特调 / 奴隶"},
                    ],
                },
                {
                    "key": "book",
                    "label": "收录出处",
                    "options": [
                        {"value": "CRB", "label": "核心规则书 (CRB)"},
                        {"value": "EXP2", "label": "二扩目录 (EXP2)"},
                        {"value": "SMZ", "label": "神魔智街 (SMZ)"},
                    ],
                },
            ],
            "ranges": [
                {
                    "key": "price",
                    "label": "价格区间",
                    "options": [
                        {"label": "0 信誉", "num": 0},
                        {"label": "5 信誉", "num": 5},
                        {"label": "10 信誉", "num": 10},
                        {"label": "20 信誉", "num": 20},
                        {"label": "30 信誉", "num": 30},
                        {"label": "50 信誉", "num": 50},
                        {"label": "100 信誉", "num": 100},
                        {"label": "200 信誉", "num": 200},
                        {"label": "不限上限", "num": 99999},
                    ],
                }
            ],
            "sorts": [
                {"value": "default", "label": "默认顺序"},
                {"value": "num_asc", "label": "价格从低到高"},
                {"value": "num_desc", "label": "价格从高到低"},
                {"value": "name", "label": "名称拼音"},
                {"value": "cat", "label": "按类别排序"},
            ],
            "columns": [
                {"key": "name", "label": "名称", "width": "18%"},
                {"key": "cat", "label": "大类", "type": "badge", "width": "13%"},
                {"key": "subcat", "label": "细类 / 地点", "width": "16%"},
                {"key": "priceText", "label": "价格", "width": "9%"},
                {"key": "book", "label": "出处", "type": "book", "width": "7%"},
                {"key": "summary", "label": "效果摘要", "type": "rich"},
            ],
            "items": gear,
        },
    )

    # 3. 敌对NPC速查.htm
    max_lv = max((e["level"] for e in enemies), default=12)
    lv_opts = [{"label": f"Lv.{i}", "num": i} for i in range(0, max_lv + 1)]
    render_quickref_page(
        "敌对NPC速查.htm",
        "Ventangle 万敌大全速查表",
        f"全量交互式速查 · CRB + SMZ + EXP2 共 {len(enemies)} 名 NPC",
        "<p>汇总三书全部敌对 NPC 与神魔智街代表人物；支持按属性（人/妖/机/异）、单体/暴徒形态、等级区间与出处快速筛选，点击行内直接展开完整武器、能力与生态背景。</p>",
        {
            "placeholder": "搜索 NPC 名称、武器、能力、地点或关键词（如：狙击、暴徒、神魔智）……",
            "filters": [
                {
                    "key": "attr",
                    "label": "角色属性",
                    "options": [
                        {"value": "人", "label": "属性：人"},
                        {"value": "妖", "label": "属性：妖"},
                        {"value": "机", "label": "属性：机"},
                        {"value": "异", "label": "属性：异"},
                    ],
                },
                {
                    "key": "group",
                    "label": "敌方形态",
                    "options": [
                        {"value": "单体", "label": "单体"},
                        {"value": "暴徒/集群", "label": "暴徒 / 集群"},
                    ],
                },
                {
                    "key": "book",
                    "label": "收录出处",
                    "options": [
                        {"value": "CRB", "label": "核心规则书 (CRB)"},
                        {"value": "SMZ", "label": "神魔智街 (SMZ)"},
                        {"value": "EXP2", "label": "二扩目录 (EXP2)"},
                    ],
                },
            ],
            "ranges": [{"key": "level", "label": "等级范围", "options": lv_opts}],
            "sorts": [
                {"value": "default", "label": "默认顺序"},
                {"value": "num_asc", "label": "等级从低到高"},
                {"value": "num_desc", "label": "等级从高到低"},
                {"value": "hp_desc", "label": "耐力/矜持从高到低"},
                {"value": "name", "label": "名称拼音"},
            ],
            "columns": [
                {"key": "name", "label": "NPC 名称", "width": "17%"},
                {"key": "attrDisplay", "label": "属性", "type": "badge", "width": "12%"},
                {"key": "levelText", "label": "等级", "width": "7%"},
                {"key": "hpText", "label": "耐力/矜持", "width": "9%"},
                {"key": "book", "label": "出处", "type": "book", "width": "7%"},
                {"key": "source", "label": "所属章节/地点", "width": "14%"},
                {"key": "summary", "label": "武器与能力摘要", "type": "rich"},
            ],
            "items": enemies,
        },
    )

    # 4. 追猎者速查.htm
    render_quickref_page(
        "追猎者速查.htm",
        "Ventangle 出身、职业与模板追猎者速查表",
        f"全量交互式速查 · 出身 / 职业 / 倾向 / 模板共 {len(hunters)} 项",
        "<p>一站检索核心规则书 10 出身 + 10 职业 + 20 位开团即用模板追猎者，以及二扩新增的 7 出身与 6 倾向；点击行可展开专属能力详情与背景简介。</p>",
        {
            "placeholder": "搜索出身、职业、倾向、专属能力或模板追猎者（如：新手、狙击、人造人）……",
            "filters": [
                {
                    "key": "cat",
                    "label": "构建类别",
                    "options": [
                        {"value": "核心出身", "label": "核心出身"},
                        {"value": "核心职业", "label": "核心职业"},
                        {"value": "二扩出身", "label": "二扩出身"},
                        {"value": "二扩倾向", "label": "二扩倾向"},
                        {"value": "模板追猎者", "label": "模板追猎者"},
                    ],
                },
                {
                    "key": "book",
                    "label": "收录出处",
                    "options": [
                        {"value": "CRB", "label": "核心规则书 (CRB)"},
                        {"value": "EXP2", "label": "二扩目录 (EXP2)"},
                    ],
                },
            ],
            "sorts": [
                {"value": "default", "label": "默认顺序"},
                {"value": "cat", "label": "按类别排序"},
                {"value": "name", "label": "名称拼音"},
            ],
            "columns": [
                {"key": "name", "label": "名称", "width": "18%"},
                {"key": "cat", "label": "类别", "type": "badge", "width": "11%"},
                {"key": "book", "label": "出处", "type": "book", "width": "7%"},
                {"key": "sig", "label": "专属能力 / 定位倾向", "width": "22%"},
                {"key": "summary", "label": "效果与简介", "type": "rich"},
            ],
            "items": hunters,
        },
    )

    # 5. 神魔智地点与服务速查.htm
    render_quickref_page(
        "神魔智地点与服务速查.htm",
        "神魔智街 D66 地点与服务速查表",
        f"神魔智街 v2.1 · 全 {len(smz_locs)} 处地点设施多维筛选",
        "<p>勾选下方「必须包含的设施」可按交集（AND）快速定位满足条件的神魔智街地点（● 为常规可用，△ 为受限可用）；点击任意行展开情景、服务与特殊规则摘要。</p>",
        {
            "placeholder": "搜索 D66 编号、地点名、NPC 名称、服务或特殊规则关键词……",
            "filters": [
                {
                    "key": "facilities",
                    "label": "必须包含设施",
                    "mode": "and",
                    "options": [
                        {"value": "饮食店", "label": "饮食店"},
                        {"value": "街娼", "label": "街娼"},
                        {"value": "娼馆", "label": "娼馆"},
                        {"value": "旅店", "label": "旅店"},
                        {"value": "赌场", "label": "赌场"},
                        {"value": "社交场所", "label": "社交场所"},
                        {"value": "观光景点", "label": "观光景点"},
                        {"value": "温泉", "label": "温泉"},
                        {"value": "有代表NPC", "label": "有代表NPC"},
                    ],
                }
            ],
            "sorts": [
                {"value": "default", "label": "D66 顺序"},
                {"value": "name", "label": "地点名拼音"},
            ],
            "columns": [
                {"key": "name", "label": "地点", "width": "15%"},
                {"key": "d66", "label": "D66", "type": "badge", "width": "8%"},
                {"key": "summary", "label": "概述", "width": "18%"},
                {"key": "f_food", "label": "饮食", "width": "6%"},
                {"key": "f_street", "label": "街娼", "width": "6%"},
                {"key": "f_brothel", "label": "娼馆", "width": "6%"},
                {"key": "f_inn", "label": "旅店", "width": "6%"},
                {"key": "f_casino", "label": "赌场", "width": "6%"},
                {"key": "f_social", "label": "社交", "width": "6%"},
                {"key": "f_sight", "label": "观光", "width": "6%"},
                {"key": "f_onsen", "label": "温泉", "width": "6%"},
                {"key": "npc", "label": "代表NPC", "width": "11%"},
            ],
            "items": smz_locs,
        },
    )

    # 6. 负面状态与术语速查.htm
    render_quickref_page(
        "负面状态与术语速查.htm",
        "Ventangle 负面状态、属性与武器特性速查表",
        f"全量交互式速查 · CRB + EXP2 共 {len(terms)} 项规则术语",
        "<p>跑团实操速查：汇总全部负面状态（BS）、二扩新增战斗状态、角色属性与武器特性略称，支持实时搜索与分类勾选。</p>",
        {
            "placeholder": "搜索 BS、状态名、武器特性或效果关键词（如：破灭、骑乘、缴械、暴徒）……",
            "filters": [
                {
                    "key": "cat",
                    "label": "术语分类",
                    "options": [
                        {"value": "负面状态 BS", "label": "负面状态 BS"},
                        {"value": "战斗/规则状态", "label": "战斗 / 规则状态"},
                        {"value": "角色属性", "label": "角色属性"},
                        {"value": "武器特性", "label": "武器特性"},
                    ],
                },
                {
                    "key": "book",
                    "label": "收录出处",
                    "options": [
                        {"value": "CRB", "label": "核心规则书 (CRB)"},
                        {"value": "EXP2", "label": "二扩目录 (EXP2)"},
                    ],
                },
            ],
            "sorts": [
                {"value": "default", "label": "默认顺序"},
                {"value": "cat", "label": "按分类排序"},
                {"value": "name", "label": "名称拼音"},
            ],
            "columns": [
                {"key": "name", "label": "术语 / 状态", "width": "20%"},
                {"key": "cat", "label": "分类", "type": "badge", "width": "14%"},
                {"key": "book", "label": "出处", "type": "book", "width": "8%"},
                {"key": "summary", "label": "规则说明", "type": "rich"},
            ],
            "items": terms,
        },
    )

    print("Quickref build complete:")
    print(f"  1. 能力与术法速查: {len(abilities)}")
    print(f"  2. 装备与武装速查: {len(gear)}")
    print(f"  3. 敌对NPC速查: {len(enemies)}")
    print(f"  4. 追猎者速查: {len(hunters)}")
    print(f"  5. 神魔智地点与服务速查: {len(smz_locs)}")
    print(f"  6. 负面状态与术语速查: {len(terms)}")

    # Quick data hygiene audit
    for label, ds in [
        ("abilities", abilities),
        ("gear", gear),
        ("enemies", enemies),
        ("hunters", hunters),
        ("smz_locs", smz_locs),
        ("terms", terms),
    ]:
        empty_names = [x for x in ds if not x.get("name")]
        if empty_names:
            print(f"  [WARN] {label} has {len(empty_names)} empty names!")


if __name__ == "__main__":
    main()
