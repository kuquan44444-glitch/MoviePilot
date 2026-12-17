"""
插件展示文案的宿主侧翻译。

已安装插件目录可携带 ``i18n.json``，市场索引条目可携带 ``i18n``
字段，两者都以中文原文为键按 locale 提供译文；键可含 ``{}`` 或
``{name}`` 动态占位，宿主按整串模式匹配后把捕获值填回译文。
宿主只替换展示字段，配置键、存储值与事件处理一律不碰；
未命中或简体中文 locale 时保留原文。
"""

import copy
import json
import re
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Optional

from app.runtime.localization import LocaleHelper

# 展示键集合与插件仓库 docs/Plugin_I18n.md 的提取范围保持一致。
DISPLAY_KEYS = frozenset({
    "label",
    "hint",
    "placeholder",
    "title",
    "text",
    "subtitle",
    "description",
    "desc",
    "caption",
    "header",
    "tooltip",
    "aria-label",
    "innerHTML",
    "alt",
    "suffix",
    "labels",
})

_PLUGIN_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.\-]+$")
_PLACEHOLDER_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)?\}")
# 市场索引 i18n 中按字段名声明的结构化展示键，其余键按原文译文表处理。
_MARKET_FIELD_ALIASES = {
    "name": "name",
    "plugin_name": "name",
    "description": "description",
    "plugin_desc": "description",
    "label": "label",
    "labels": "label",
}
_MARKET_STRUCTURED_KEYS = frozenset(_MARKET_FIELD_ALIASES) | {"history"}
_DEFAULT_PLUGINS_ROOT = Path(__file__).resolve().parents[3] / "plugins"
_CACHE: dict[tuple[str, int, str], dict[str, str]] = {}
_CACHE_LOCK = threading.Lock()


def _translations(
        plugin_id: str,
        locale: str,
        plugins_root: Optional[Path] = None,
) -> dict[str, str]:
    """
    加载单个插件目标语言的译文表，按文件修改时间缓存。

    :param plugin_id: 插件 ID
    :param locale: 目标语言
    :param plugins_root: 已安装插件根目录，缺省为 app/plugins
    :return: 中文原文到译文的映射，缺失或损坏时为空
    """
    if not plugin_id or not _PLUGIN_ID_PATTERN.match(plugin_id):
        return {}
    root = plugins_root or _DEFAULT_PLUGINS_ROOT
    candidates = [root / plugin_id.lower() / "i18n.json"]
    if plugin_id.lower() != plugin_id:
        candidates.append(root / plugin_id / "i18n.json")
    for path in candidates:
        try:
            mtime_ns = path.stat().st_mtime_ns
        except OSError:
            continue
        cache_key = (str(path), mtime_ns, locale)
        with _CACHE_LOCK:
            cached = _CACHE.get(cache_key)
        if cached is not None:
            return cached
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        translations: dict[str, str] = {}
        if isinstance(data, dict):
            # 插件可用 en、vi、en_US 等别名声明语言表，统一归一到
            # 规范 locale；规范键的译文优先，别名只补缺失条目。
            for declared_locale, table in data.items():
                if not isinstance(table, dict):
                    continue
                if LocaleHelper.normalize_locale(str(declared_locale)) != locale:
                    continue
                for source, target in table.items():
                    if isinstance(target, str):
                        translations.setdefault(str(source), target)
            canonical = data.get(locale)
            if isinstance(canonical, dict):
                for source, target in canonical.items():
                    if isinstance(target, str):
                        translations[str(source)] = target
        with _CACHE_LOCK:
            # 同一文件只保留最新版本，避免插件更新后缓存无限增长。
            for stale in [key for key in _CACHE if key[0] == str(path) and key != cache_key]:
                del _CACHE[stale]
            _CACHE[cache_key] = translations
        return translations
    return {}


def _resolve_locale(locale: Optional[str]) -> Optional[str]:
    """
    解析目标语言，简体中文返回 None 表示无需翻译。

    繁体中文仍可命中插件声明的 zh-TW 译文表，未声明时保留原文。

    :param locale: 目标语言，未传入时使用当前请求上下文语言
    :return: 需要翻译的语言标识，简体中文时为 None
    """
    normalized = LocaleHelper.normalize_locale(locale) if locale else LocaleHelper.get_current_locale()
    return None if normalized == LocaleHelper.DEFAULT_LOCALE else normalized


@lru_cache(maxsize=512)
def _compile_placeholder_pattern(source: str) -> Optional[re.Pattern[str]]:
    """
    把含 ``{}`` 或 ``{name}`` 占位的原文键编译为整串匹配正则。

    占位以外全部按字面转义，捕获组按出现顺序编号；无占位时
    返回 None，调用方走精确匹配。
    """
    if not _PLACEHOLDER_PATTERN.search(source):
        return None
    parts: list[str] = []
    position = 0
    for index, match in enumerate(_PLACEHOLDER_PATTERN.finditer(source)):
        parts.append(re.escape(source[position:match.start()]))
        parts.append(f"(?P<p{index}>.+?)")
        position = match.end()
    parts.append(re.escape(source[position:]))
    return re.compile("".join(parts), re.DOTALL)


def translate_with_table(
        translations: Mapping[str, str],
        text: Optional[str],
) -> Optional[str]:
    """
    用一张原文到译文的映射翻译展示字符串。

    先精确匹配，再按含占位键的整串模式匹配（长键优先，避免短
    模式吞掉更具体的原文）；译文中的 ``{name}`` 按同名捕获填回，
    ``{}`` 按捕获顺序填回，未知占位保留原样。未命中保留原文。

    :param translations: 中文原文到译文的映射
    :param text: 原始展示文本
    :return: 译文或原文
    """
    if not text or not translations:
        return text
    exact = translations.get(text)
    if exact is not None:
        return exact
    pattern_keys = sorted(
        (key for key in translations if "{" in key),
        key=len,
        reverse=True,
    )
    for source in pattern_keys:
        pattern = _compile_placeholder_pattern(source)
        if pattern is None:
            continue
        matched = pattern.fullmatch(text)
        if not matched:
            continue
        named: dict[str, str] = {}
        positional: list[str] = []
        for index, placeholder in enumerate(_PLACEHOLDER_PATTERN.finditer(source)):
            value = matched.group(f"p{index}")
            positional.append(value)
            if placeholder.group(1):
                named[placeholder.group(1)] = value
        counter = iter(positional)

        def _fill(match: re.Match[str]) -> str:
            """
            把译文占位替换为捕获值，未知命名占位保留原样。
            """
            name = match.group(1)
            if name:
                return named.get(name, match.group(0))
            return next(counter, match.group(0))

        return _PLACEHOLDER_PATTERN.sub(_fill, translations[source])
    return text


def normalize_plugin_market_i18n(raw: Any) -> dict[str, dict[str, Any]]:
    """
    归一化市场索引条目的 ``i18n`` 声明。

    接受 ``{locale: {name, description, label, history}}`` 结构化
    字段与 ``{locale: {中文原文: 译文}}`` 原文表两种写法，可混用；
    locale 别名归一到规范标识，规范键优先。非法条目直接丢弃，
    不让第三方索引的脏数据进入响应。

    :param raw: 市场索引中的原始 i18n 字段
    :return: 规范 locale 到展示字段与原文表的映射
    """
    if not isinstance(raw, dict):
        return {}
    normalized: dict[str, dict[str, Any]] = {}
    # 别名先行、规范键后覆盖，与插件 i18n.json 的优先级一致。
    entries = sorted(
        raw.items(),
        key=lambda item: LocaleHelper.normalize_locale(str(item[0])) == str(item[0]),
    )
    for declared_locale, table in entries:
        if not isinstance(table, dict):
            continue
        primary = str(declared_locale).strip().replace("_", "-").lower().split("-")[0]
        if primary not in {"zh", "en", "vi"}:
            continue
        locale = LocaleHelper.normalize_locale(str(declared_locale))
        bucket = normalized.setdefault(locale, {})
        for key, value in table.items():
            key = str(key)
            if key == "history" and isinstance(value, dict):
                history = bucket.setdefault("history", {})
                for version, note in value.items():
                    if isinstance(note, dict):
                        note = note.get("content")
                    if isinstance(note, list):
                        note = "\n".join(str(item) for item in note)
                    if isinstance(note, str):
                        history[str(version)] = note
            elif key in _MARKET_FIELD_ALIASES and isinstance(value, str):
                bucket[_MARKET_FIELD_ALIASES[key]] = value
            elif isinstance(value, str):
                bucket[key] = value
    return {locale: bucket for locale, bucket in normalized.items() if bucket}


def market_i18n_field(
        market_i18n: Mapping[str, Mapping[str, Any]],
        field: str,
        locale: Optional[str] = None,
) -> Optional[str]:
    """
    读取市场 i18n 中按字段名声明的译文，如 name 或 description。

    :param market_i18n: normalize_plugin_market_i18n 的结果
    :param field: 结构化字段名
    :param locale: 目标语言，未传入时使用当前请求上下文语言
    :return: 字段译文，缺失或简体中文时为 None
    """
    normalized = _resolve_locale(locale)
    if normalized is None:
        return None
    value = market_i18n.get(normalized, {}).get(field)
    return value if isinstance(value, str) and value else None


def market_i18n_history(
        market_i18n: Mapping[str, Mapping[str, Any]],
        locale: Optional[str] = None,
) -> dict[str, str]:
    """
    读取市场 i18n 中按版本声明的更新记录译文。

    :param market_i18n: normalize_plugin_market_i18n 的结果
    :param locale: 目标语言，未传入时使用当前请求上下文语言
    :return: 版本到译文的映射，缺失时为空
    """
    normalized = _resolve_locale(locale)
    if normalized is None:
        return {}
    history = market_i18n.get(normalized, {}).get("history")
    return dict(history) if isinstance(history, dict) else {}


def market_i18n_table(
        market_i18n: Mapping[str, Mapping[str, Any]],
        locale: Optional[str] = None,
) -> dict[str, str]:
    """
    取市场 i18n 中的原文译文表部分，剔除结构化字段键。

    :param market_i18n: normalize_plugin_market_i18n 的结果
    :param locale: 目标语言，未传入时使用当前请求上下文语言
    :return: 中文原文到译文的映射
    """
    normalized = _resolve_locale(locale)
    if normalized is None:
        return {}
    return {
        key: value
        for key, value in market_i18n.get(normalized, {}).items()
        if key not in _MARKET_STRUCTURED_KEYS and isinstance(value, str)
    }


def translate_plugin_text(
        plugin_id: str,
        text: Optional[str],
        locale: Optional[str] = None,
        plugins_root: Optional[Path] = None,
) -> Optional[str]:
    """
    翻译单个插件展示字符串，精确匹配优先，其次动态占位模式，未命中保留原文。

    :param plugin_id: 插件 ID
    :param text: 原始展示文本
    :param locale: 目标语言，未传入时使用当前请求上下文语言
    :param plugins_root: 已安装插件根目录，缺省为 app/plugins
    :return: 译文或原文
    """
    if not text:
        return text
    normalized = _resolve_locale(locale)
    if normalized is None:
        return text
    return translate_with_table(_translations(plugin_id, normalized, plugins_root), text)


def translate_plugin_payload(
        plugin_id: str,
        payload: Any,
        locale: Optional[str] = None,
        plugins_root: Optional[Path] = None,
) -> Any:
    """
    递归翻译表单、页面或仪表板 JSON 中的展示文案。

    仅当键属于展示键集合且字符串命中译文表（精确或动态占位）时替换；
    ``model``、``value``、``items`` 纯字符串、``onclick`` 与配置键
    一律不碰。输入不会被就地修改。

    :param plugin_id: 插件 ID
    :param payload: 插件返回的 JSON 结构
    :param locale: 目标语言，未传入时使用当前请求上下文语言
    :param plugins_root: 已安装插件根目录，缺省为 app/plugins
    :return: 翻译后的结构副本，无需翻译时返回原结构
    """
    normalized = _resolve_locale(locale)
    if normalized is None:
        return payload
    translations = _translations(plugin_id, normalized, plugins_root)
    if not translations:
        return payload
    localized = copy.deepcopy(payload)
    _translate_node(localized, translations, parent_key=None)
    return localized


def _translate_node(
        node: Any,
        translations: dict[str, str],
        parent_key: Optional[str],
) -> None:
    """
    递归处理节点，按父键判断字符串是否为展示文案。

    :param node: 当前节点
    :param translations: 中文原文到译文的映射
    :param parent_key: 当前节点在父字典中的键
    """
    if isinstance(node, dict):
        for key, value in list(node.items()):
            if key in DISPLAY_KEYS and isinstance(value, str):
                node[key] = translate_with_table(translations, value)
            else:
                _translate_node(value, translations, parent_key=key)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            if parent_key in DISPLAY_KEYS and isinstance(item, str):
                node[index] = translate_with_table(translations, item)
            else:
                _translate_node(item, translations, parent_key=None)
