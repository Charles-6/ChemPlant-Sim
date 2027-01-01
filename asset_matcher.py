"""基于结构化中英文术语库的本地图片文件名匹配。无需联网或第三方依赖。"""
from __future__ import annotations
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOCAB_PATH = ROOT / 'asset_vocabulary.json'


def normalize_keyword(value: str) -> str:
    """统一大小写并移除空格、标点、下划线和连字符，保留中英文及数字。"""
    return re.sub(r'[^0-9a-z\u4e00-\u9fff]+', '', str(value).casefold())


def load_vocabulary(path: Path = VOCAB_PATH) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data.get('entries', {}) if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


VOCABULARY = load_vocabulary()

# 同一别名被多个目录条目使用时视为歧义词，不用于自动分配，避免顺序决定误配。
_ALIAS_OWNERS = {}
for _canonical, _record in VOCABULARY.items():
    for _alias in [_canonical] + list(_record.get('aliases', [])):
        _key = normalize_keyword(_alias)
        if _key:
            _ALIAS_OWNERS.setdefault(_key, set()).add(_canonical)
AMBIGUOUS_ALIASES = {k for k, owners in _ALIAS_OWNERS.items() if len(owners) > 1}

# 目录名可作为弱提示；不能单独决定设备匹配，以免把通用照片误配给同类设备。
FOLDER_HINTS = {
    'pumps': ['泵', 'pump'], 'compressors': ['压缩机', 'compressor', 'blower', '风机'],
    'tanks': ['储罐', '罐', 'tank', 'vessel', 'silo'], 'mixers': ['搅拌', '混合', 'mixer', 'agitator'],
    'filters': ['过滤', 'filter', '压滤'], 'towers': ['塔', 'tower', 'column', 'cyclone'],
    'heat-exchangers': ['换热', '冷凝', '再沸', 'heat exchanger', 'condenser', 'reboiler'],
    'dryers': ['干燥', 'dryer', 'drying'], 'solids': ['输送', '破碎', '筛', '造粒', 'conveyor', 'crusher', 'mill'],
    'instruments': ['仪表', '流量计', '变送器', 'analyzer', 'instrument', 'transmitter', 'gauge'],
    'buildings': ['厂房', '建筑', 'building', 'plant'], 'utilities': ['公用工程', '锅炉', '冷却塔', 'utility', 'boiler', 'cooling tower'],
    'centrifuges': ['离心', 'centrifuge'], 'reactors': ['反应器', '反应釜', 'reactor'],
}


def _valid_alias(alias: str) -> bool:
    n = normalize_keyword(alias)
    if not n:
        return False
    # 避免通用短缩写造成大量误命中；化学式、行业缩写仍可在更长词组中作为次级线索。
    return len(n) >= 3 or (len(n) >= 2 and any('\u4e00' <= c <= '\u9fff' for c in n))


def aliases_for(item: dict) -> list[str]:
    name = item.get('name', '')
    rec = VOCABULARY.get(name, {})
    aliases = [name] + list(rec.get('aliases', []))
    # 兼容用户自定义目录项或旧版目录字段。
    aliases += [item.get('group', ''), item.get('type', '')]
    aliases += [p.strip() for p in re.split(r'[/（）()、]', name) if p.strip()]
    seen, result = set(), []
    for alias in aliases:
        key = normalize_keyword(alias)
        if key and key not in seen and _valid_alias(alias):
            seen.add(key); result.append(alias)
    return result


def search_terms_for(item: dict) -> str:
    rec = VOCABULARY.get(item.get('name', ''), {})
    values = [item.get('name', ''), item.get('group', ''), item.get('type', ''), item.get('spec', '')]
    values += list(rec.get('aliases', []))
    return ' '.join(str(v) for v in values if v)


def score_asset(item: dict, image_path: Path) -> tuple[int, list[str]]:
    """返回文件名匹配分与命中的别名；0 表示没有足够证据。"""
    stem = normalize_keyword(image_path.stem)
    if not stem:
        return 0, []
    hits = []
    best = 0
    for alias in aliases_for(item):
        key = normalize_keyword(alias)
        if not key or len(key) < 3 or key in AMBIGUOUS_ALIASES:
            continue
        if stem == key:
            score = 120 + min(len(key), 30)
        elif key in stem:
            score = 85 + min(len(key), 30)
        elif stem in key and len(stem) >= 5:
            score = 55 + min(len(stem), 20)
        else:
            continue
        if score > best:
            best = score
        hits.append(alias)
    # 目录提示只作轻微加权；不能把泛化目录名称变成强匹配。
    parts = [normalize_keyword(p) for p in image_path.parts]
    for folder, hints in FOLDER_HINTS.items():
        if normalize_keyword(folder) in parts:
            item_text = normalize_keyword(' '.join([item.get('name', ''), item.get('group', ''), item.get('type', '')]))
            if any(normalize_keyword(h) in item_text for h in hints if len(normalize_keyword(h)) >= 2):
                best += 5
            break
    return best, hits


def best_asset_match(item: dict, candidates: list[Path], used: set[Path], min_score: int = 80):
    """只返回强匹配且未被占用的照片；不确定时返回 None，不猜测。"""
    ranked = []
    for path in candidates:
        resolved = path.resolve()
        if resolved in used or 'placeholders' in {p.casefold() for p in path.parts}:
            continue
        score, hits = score_asset(item, path)
        if score >= min_score:
            ranked.append((score, path, hits))
    if not ranked:
        return None, 0, []
    ranked.sort(key=lambda x: (-x[0], x[1].name.casefold()))
    best = ranked[0]
    # 同分且来自不同照片时保守地保留第一名并把信息写入审计，便于用户复核。
    return best[1], best[0], best[2]
