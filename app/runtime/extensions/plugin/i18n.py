"""
已安装插件展示文案的宿主侧翻译。

插件目录可携带 ``i18n.json``，以中文原文为键按 locale 提供译文。
宿主只替换展示键下的精确匹配字符串，配置键、存储值与事件处理
一律不碰；未命中或中文 locale 时保留原文。
"""

import copy
import json
import re
import threading
from pathlib import Path
from typing import Any, Optional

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
    解析目标语言，中文 locale 返回 None 表示无需翻译。

    :param locale: 目标语言，未传入时使用当前请求上下文语言
    :return: 需要翻译的语言标识，中文时为 None
    """
    normalized = LocaleHelper.normalize_locale(locale) if locale else LocaleHelper.get_current_locale()
    return None if normalized.startswith("zh") else normalized


def translate_plugin_text(
        plugin_id: str,
        text: Optional[str],
        locale: Optional[str] = None,
        plugins_root: Optional[Path] = None,
) -> Optional[str]:
    """
    精确匹配翻译单个插件展示字符串，未命中保留原文。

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
    return _translations(plugin_id, normalized, plugins_root).get(text, text)


def translate_plugin_payload(
        plugin_id: str,
        payload: Any,
        locale: Optional[str] = None,
        plugins_root: Optional[Path] = None,
) -> Any:
    """
    递归翻译表单、页面或仪表板 JSON 中的展示文案。

    仅当键属于展示键集合且字符串与译文表精确相等时替换；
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
                node[key] = translations.get(value, value)
            else:
                _translate_node(value, translations, parent_key=key)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            if parent_key in DISPLAY_KEYS and isinstance(item, str):
                node[index] = translations.get(item, item)
            else:
                _translate_node(item, translations, parent_key=None)
