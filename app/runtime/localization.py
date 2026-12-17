"""
请求语言解析和受控语言资源的文本翻译。
"""

import copy
import json
import re
from contextvars import ContextVar, Token
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional


class LocaleHelper:
    """
    后端多语言文本辅助器。

    该类只为需要返回给前端展示的文本生成并行多语言字段，旧有中文字段仍由调用方保留。
    """

    DEFAULT_LOCALE = "zh-CN"
    SUPPORTED_LOCALES = ("zh-CN", "zh-TW", "en-US", "vi-VN")
    HEADER_NAMES = ("x-moviepilot-locale", "x-locale")
    _PATTERN_FIELD = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
    # None 表示不在请求上下文内（后台任务/通知），此时回退系统语言设置。
    _CURRENT_LOCALE: ContextVar[Optional[str]] = ContextVar("moviepilot_locale", default=None)
    _LOCALES_DIR = Path(__file__).resolve().parents[1] / "locales"
    _LOCALE_ALIASES = {
        "zh": "zh-CN",
        "zh-cn": "zh-CN",
        "zh-hans": "zh-CN",
        "zh-hans-cn": "zh-CN",
        "zh-tw": "zh-TW",
        "zh-hant": "zh-TW",
        "zh-hant-tw": "zh-TW",
        "en": "en-US",
        "en-us": "en-US",
        "vi": "vi-VN",
        "vi-vn": "vi-VN",
    }

    @classmethod
    def normalize_locale(cls, locale: Optional[str]) -> str:
        """
        规范化语言标识，无法识别时返回默认简体中文。

        :param locale: 原始语言标识，如 zh-CN、zh_CN、en-US
        :return: 项目支持的语言标识
        """
        return cls._match_locale(locale) or cls.DEFAULT_LOCALE

    @classmethod
    def get_locale_from_request(cls, request: Any) -> str:
        """
        从请求参数或请求头解析前端期望语言。

        :param request: FastAPI Request 或带 headers 属性的兼容对象
        :return: 项目支持的语言标识
        """
        query_params = getattr(request, "query_params", {}) or {}
        query_locale = query_params.get("locale") if hasattr(query_params, "get") else None
        if query_locale:
            matched = cls._match_locale(query_locale)
            if matched:
                return matched

        headers = getattr(request, "headers", {}) or {}
        for header_name in cls.HEADER_NAMES:
            value = headers.get(header_name)
            if value:
                matched = cls._match_locale(value)
                if matched:
                    return matched

        accept_language = headers.get("accept-language")
        if not accept_language:
            return cls.DEFAULT_LOCALE
        return cls._negotiate_accept_language(accept_language)

    @classmethod
    def _negotiate_accept_language(cls, accept_language: str) -> str:
        """
        按 Accept-Language 权重协商语言，q=0 的语言范围一律排除。

        每个受支持语言取与之匹配的最具体范围的权重：如
        ``en-US;q=0, en;q=0.8`` 中 en-US 被更具体的 q=0 排除，
        而 ``vi;q=0, vi-VN;q=0.8`` 中更具体的正权重胜出。
        主语言范围（zh/en/vi）覆盖其全部受支持变体，``*`` 覆盖
        其余语言。无正权重命中时回退默认语言，默认语言也被
        q=0 排除时改选第一个未被排除的受支持语言。

        :param accept_language: Accept-Language 请求头原文
        :return: 项目支持的语言标识
        """
        entries: list[tuple[int, str, float]] = []
        for index, item in enumerate(accept_language.split(",")):
            parts = [part.strip() for part in item.split(";") if part.strip()]
            if not parts:
                continue
            quality = 1.0
            for part in parts[1:]:
                name, separator, value = part.partition("=")
                if separator and name.strip().lower() == "q":
                    try:
                        quality = float(value.strip())
                    except ValueError:
                        quality = 0.0
            entries.append((index, parts[0], min(1.0, max(0.0, quality))))

        # 每个受支持语言的有效权重来自匹配它的最具体范围，
        # 具体程度相同取最先出现的范围。
        effective: dict[str, tuple[int, int, float]] = {}
        for locale in cls.SUPPORTED_LOCALES:
            best: Optional[tuple[int, int, float]] = None
            for index, language_range, quality in entries:
                specificity = cls._range_specificity(language_range, locale)
                if specificity is None:
                    continue
                candidate = (specificity, -index, quality)
                if best is None or candidate[:2] > best[:2]:
                    best = candidate
            if best is not None:
                effective[locale] = (best[0], -best[1], best[2])

        positive = [
            (quality, -index, -order, locale)
            for order, locale in enumerate(cls.SUPPORTED_LOCALES)
            for _, index, quality in [effective.get(locale, (0, 0, 0.0))]
            if quality > 0
        ]
        if positive:
            return max(positive)[3]
        for locale in cls.SUPPORTED_LOCALES:
            if effective.get(locale, (0, 0, 1.0))[2] > 0:
                return locale
        return cls.DEFAULT_LOCALE

    @classmethod
    def _range_specificity(cls, language_range: str, locale: str) -> Optional[int]:
        """
        计算语言范围对受支持语言的匹配具体程度，不匹配返回 None。

        ``*`` 为 0，主语言范围为 1，其余按子标签数量计；范围经
        规范化后与受支持语言相同（如 en-GB 对 en-US、zh-HK 对
        zh-TW）也算匹配。
        """
        normalized = language_range.strip().replace("_", "-").lower()
        if normalized == "*":
            return 0
        if not normalized:
            return None
        subtags = normalized.split("-")
        if len(subtags) == 1:
            return 1 if locale.lower().startswith(f"{subtags[0]}-") else None
        return len(subtags) if cls._match_locale(language_range) == locale else None

    @classmethod
    def get_system_locale(cls) -> str:
        """
        获取系统语言设置，供无请求上下文的后台通知与系统文案使用。

        读取 ``SYSTEM_LOCALE`` 运行配置（可在系统设置或环境变量中
        修改），未配置或无法识别时回退简体中文，保持存量行为。

        :return: 项目支持的语言标识
        """
        try:
            from app.runtime.settings import get_runtime_setting

            configured = get_runtime_setting("SYSTEM_LOCALE", None)
        except Exception:
            configured = None
        return (cls._match_locale(str(configured)) if configured else None) or cls.DEFAULT_LOCALE

    @classmethod
    def get_current_locale(cls) -> str:
        """
        获取当前语言标识：请求上下文优先，后台场景回退系统语言。

        :return: 项目支持的语言标识
        """
        return cls._CURRENT_LOCALE.get() or cls.get_system_locale()

    @classmethod
    def set_current_locale(cls, locale: Optional[str]) -> Token[Optional[str]]:
        """
        设置当前请求上下文中的语言标识。

        :param locale: 原始语言标识
        :return: 用于恢复上下文的令牌
        """
        return cls._CURRENT_LOCALE.set(cls.normalize_locale(locale))

    @classmethod
    def reset_current_locale(cls, token: Token[Optional[str]]) -> None:
        """
        恢复当前请求上下文中的语言标识。

        :param token: set_current_locale 返回的上下文令牌
        """
        cls._CURRENT_LOCALE.reset(token)

    @classmethod
    def translate(
            cls,
            key: str,
            locale: Optional[str] = None,
            default: Optional[str] = None,
            **kwargs: Any,
    ) -> str:
        """
        根据翻译键获取多语言文本。

        :param key: 点分隔翻译键
        :param locale: 目标语言，未传入或无法识别时使用默认语言
        :param default: 翻译缺失时返回的默认文本
        :param kwargs: 字符串格式化参数
        :return: 翻译后的文本
        """
        normalized_locale = cls.normalize_locale(locale) if locale else cls.get_current_locale()
        template = cls._lookup(cls._load_catalog(normalized_locale), key)
        if template is None and normalized_locale != cls.DEFAULT_LOCALE:
            template = cls._lookup(cls._load_catalog(cls.DEFAULT_LOCALE), key)
        if template is None:
            template = default or key
        return cls._format(template, kwargs)

    @classmethod
    def translate_text(cls, text: Optional[str], locale: Optional[str] = None) -> str:
        """
        翻译存量接口返回的中文文本。

        :param text: 原始中文文本
        :param locale: 目标语言，未传入或无法识别时使用默认语言
        :return: 翻译后的文本，缺失翻译时返回原文
        """
        if not text:
            return ""
        normalized_locale = cls.normalize_locale(locale) if locale else cls.get_current_locale()
        translated = cls._lookup_message(cls._load_catalog(normalized_locale), text)
        if translated is None and cls._contains_chinese(text):
            translated = cls._lookup_pattern(normalized_locale, text)
        if translated is None and normalized_locale != cls.DEFAULT_LOCALE:
            translated = cls._lookup_message(cls._load_catalog(cls.DEFAULT_LOCALE), text)
        if (
                translated is None
                and normalized_locale != cls.DEFAULT_LOCALE
                and cls._contains_chinese(text)
        ):
            translated = cls._lookup_pattern(cls.DEFAULT_LOCALE, text)
        return translated or text

    @classmethod
    def translate_description(
            cls,
            text: Optional[str],
            key: Optional[str] = None,
            locale: Optional[str] = None,
    ) -> str:
        """
        翻译配置或字段的展示说明，优先使用稳定键，其次使用存量文本表。

        稳定键只查目标语言，避免默认语言目录中的中文原文遮蔽文本表译文；
        两处都缺失时原样返回中文说明，旧调用方展示不受影响。

        :param text: 原始中文说明
        :param key: 点分隔的稳定翻译键，如 settings.TMDB_API_KEY.description
        :param locale: 目标语言，未传入时使用当前请求上下文语言
        :return: 翻译后的说明，缺失翻译时返回原文
        """
        if not text:
            return ""
        normalized_locale = cls.normalize_locale(locale) if locale else cls.get_current_locale()
        if key:
            translated = cls._lookup(cls._load_catalog(normalized_locale), key)
            if translated:
                return translated
        return cls.translate_text(text, locale=normalized_locale)

    @classmethod
    def localize_schema(
            cls,
            schema: dict[str, Any],
            key_prefix: Optional[str] = None,
            locale: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        为 JSON Schema 递归补充 description_i18n 与 title_i18n 并行字段。

        原有 description/title 保持不变，旧前端与配置校验不受影响；嵌套字段
        按 properties/$defs 下的字段名拼稳定键，未命中时回退存量文本表，
        再缺失时回退中文原文。

        :param schema: 待补充多语言字段的 JSON Schema，不会被就地修改
        :param key_prefix: 稳定键前缀，如 settings.Downloaders
        :param locale: 目标语言，未传入时使用当前请求上下文语言
        :return: 补充了并行多语言字段的 Schema 副本
        """
        normalized_locale = cls.normalize_locale(locale) if locale else cls.get_current_locale()
        localized = copy.deepcopy(schema)
        cls._localize_schema_node(localized, key_prefix, normalized_locale)
        return localized

    @classmethod
    def _localize_schema_node(
            cls,
            node: Any,
            key_prefix: Optional[str],
            locale: str,
    ) -> None:
        """
        递归处理 Schema 节点，为展示文本补充并行多语言字段。

        :param node: 当前 Schema 节点
        :param key_prefix: 当前节点对应的稳定键前缀
        :param locale: 目标语言
        """
        if isinstance(node, list):
            for item in node:
                cls._localize_schema_node(item, key_prefix, locale)
            return
        if not isinstance(node, dict):
            return
        for field in ("description", "title"):
            value = node.get(field)
            if isinstance(value, str) and value:
                key = f"{key_prefix}.{field}" if key_prefix else None
                node[f"{field}_i18n"] = cls.translate_description(
                    value, key=key, locale=locale,
                )
        for name, child in node.items():
            if name in {"description", "title", "description_i18n", "title_i18n"}:
                continue
            if name in {"properties", "$defs", "definitions"} and isinstance(child, dict):
                for field_name, field_schema in child.items():
                    child_prefix = (
                        f"{key_prefix}.{field_name}" if key_prefix else field_name
                    )
                    cls._localize_schema_node(field_schema, child_prefix, locale)
            else:
                cls._localize_schema_node(child, key_prefix, locale)

    @classmethod
    def translate_openapi_text(
            cls,
            text: Optional[str],
            locale: Optional[str] = None,
    ) -> str:
        """
        翻译 OpenAPI 中供人阅读的短文本（操作摘要等）。

        优先查目录 ``openapi`` 段的原文表，其次存量消息表与动态
        模式，未命中保留原文。

        :param text: 原始中文文本
        :param locale: 目标语言，未传入时使用当前请求上下文语言
        :return: 翻译后的文本，缺失翻译时返回原文
        """
        if not text:
            return ""
        normalized_locale = cls.normalize_locale(locale) if locale else cls.get_current_locale()
        catalog = cls._load_catalog(normalized_locale)
        table = catalog.get("openapi")
        if isinstance(table, dict):
            translated = table.get(text)
            if isinstance(translated, str) and translated:
                return translated
        return cls.translate_text(text, locale=normalized_locale)

    @classmethod
    def localize_openapi(
            cls,
            schema: dict[str, Any],
            locale: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        为 OpenAPI 文档的人读部分生成本地化副本。

        只翻译 ``info.description``、标签说明与每个操作的
        ``summary``：这些是管理员在 Swagger/ReDoc 里阅读的导航
        文字。Schema 字段、参数与请求体说明是面向开发者的 API
        合同（且参与 MCP 工具合同生成），保持中文原文不本地化，
        避免合同漂移。输入不会被就地修改，缓存文档不受影响。

        :param schema: FastAPI 生成的 OpenAPI 文档
        :param locale: 目标语言，未传入时使用当前请求上下文语言
        :return: 本地化后的文档副本，简体中文时返回原文档
        """
        normalized_locale = cls.normalize_locale(locale) if locale else cls.get_current_locale()
        if normalized_locale == cls.DEFAULT_LOCALE:
            return schema
        localized = copy.deepcopy(schema)
        info = localized.get("info")
        if isinstance(info, dict) and isinstance(info.get("description"), str):
            info["description"] = cls.translate_openapi_text(
                info["description"], locale=normalized_locale,
            )
        tags = localized.get("tags")
        if isinstance(tags, list):
            for tag in tags:
                if isinstance(tag, dict) and isinstance(tag.get("description"), str):
                    tag["description"] = cls.translate_openapi_text(
                        tag["description"], locale=normalized_locale,
                    )
        paths = localized.get("paths")
        if isinstance(paths, dict):
            for operations in paths.values():
                if not isinstance(operations, dict):
                    continue
                for operation in operations.values():
                    if isinstance(operation, dict) and isinstance(
                            operation.get("summary"), str,
                    ):
                        operation["summary"] = cls.translate_openapi_text(
                            operation["summary"], locale=normalized_locale,
                        )
        return localized

    @classmethod
    def notification_template(
            cls,
            scene: str,
            field: str,
            locale: Optional[str] = None,
    ) -> Optional[str]:
        """
        读取通知场景默认模板的目标语言版本。

        只查目标语言目录：缺失时返回 None，由调用方继续使用代码内的中文
        默认模板，用户自定模板永远优先于本方法的结果。

        :param scene: 通知场景标识，如 organizeSuccess
        :param field: 模板字段，如 title 或 text
        :param locale: 目标语言，未传入时使用当前请求上下文语言
        :return: 目标语言模板源码，缺失时为 None
        """
        normalized_locale = cls.normalize_locale(locale) if locale else cls.get_current_locale()
        if normalized_locale == cls.DEFAULT_LOCALE:
            return None
        return cls._lookup(
            cls._load_catalog(normalized_locale),
            f"notifications.templates.{scene}.{field}",
        )

    @classmethod
    def _match_locale(cls, locale: Optional[str]) -> Optional[str]:
        """
        将原始语言标识匹配为项目支持的语言。

        先查别名表，再按主语言回退：en 的任意地区变体归 en-US，
        vi 的任意地区变体归 vi-VN，zh 带 Hant/TW/HK/MO 归 zh-TW，
        其余 zh 变体归 zh-CN。POSIX 形式的编码与修饰后缀
        （如 en_US.UTF-8）会被剥离。不支持的主语言返回 None。
        """
        if not locale:
            return None
        normalized = locale.strip().replace("_", "-").lower()
        normalized = normalized.split(".", 1)[0].split("@", 1)[0]
        if not normalized:
            return None
        alias = cls._LOCALE_ALIASES.get(normalized)
        if alias:
            return alias
        subtags = normalized.split("-")
        primary = subtags[0]
        if primary == "en":
            return "en-US"
        if primary == "vi":
            return "vi-VN"
        if primary == "zh":
            if any(subtag in {"hant", "tw", "hk", "mo"} for subtag in subtags[1:]):
                return "zh-TW"
            return "zh-CN"
        return None

    @staticmethod
    @lru_cache(maxsize=16)
    def _load_catalog(locale: str) -> dict[str, object]:
        """
        加载指定语言的翻译表。
        """
        catalog_path = LocaleHelper._LOCALES_DIR / f"{locale}.json"
        try:
            with catalog_path.open("r", encoding="utf-8") as file:
                catalog: dict[str, object] = json.load(file)
                return catalog
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    @staticmethod
    def _lookup(catalog: dict[str, object], key: str) -> Optional[str]:
        """
        按点分隔键从结构化翻译表中查找文本。
        """
        current: Any = catalog
        for part in key.split("."):
            if not isinstance(current, dict) or part not in current:
                return None
            current = current[part]
        return current if isinstance(current, str) else None

    @staticmethod
    def _lookup_message(catalog: dict[str, object], text: str) -> Optional[str]:
        """
        从精确消息表中查找存量中文文本。
        """
        messages = catalog.get("messages")
        if not isinstance(messages, dict):
            return None
        translated = messages.get(text)
        return translated if isinstance(translated, str) else None

    @classmethod
    def _lookup_pattern(cls, locale: str, text: str) -> Optional[str]:
        """
        使用动态模板匹配存量中文文本。
        """
        for pattern, target in cls._load_pattern_matchers(locale):
            matched = pattern.fullmatch(text)
            if matched:
                return cls._format(
                    target,
                    cls._build_pattern_values(locale, matched.groupdict()),
                )
        return None

    @classmethod
    def _build_pattern_values(cls, locale: str, values: dict[str, str]) -> dict[str, str]:
        """
        为动态模板补充可选的占位值翻译。
        """
        pattern_values = dict(values)
        catalog = cls._load_catalog(locale)
        default_catalog = (
            cls._load_catalog(cls.DEFAULT_LOCALE)
            if locale != cls.DEFAULT_LOCALE
            else catalog
        )
        for name, value in values.items():
            translated = cls._lookup_message(catalog, value)
            if translated is None and locale != cls.DEFAULT_LOCALE:
                translated = cls._lookup_message(default_catalog, value)
            pattern_values[f"{name}_i18n"] = translated or value
        return pattern_values

    @staticmethod
    @lru_cache(maxsize=16)
    def _load_pattern_matchers(locale: str) -> list[tuple[re.Pattern[str], str]]:
        """
        加载并缓存指定语言的动态文本匹配器。
        """
        catalog = LocaleHelper._load_catalog(locale)
        patterns = catalog.get("message_patterns")
        if not isinstance(patterns, list):
            return []
        matchers = []
        for item in patterns:
            if not isinstance(item, dict):
                continue
            source = item.get("source")
            target = item.get("target")
            if not isinstance(source, str) or not isinstance(target, str):
                continue
            pattern = LocaleHelper._compile_pattern(source)
            if pattern is None:
                continue
            matchers.append((pattern, target))
        return matchers

    @classmethod
    def _compile_pattern(cls, source: str) -> Optional[re.Pattern[str]]:
        """
        将带命名占位符的中文模板编译为正则。
        """
        field_names = cls._PATTERN_FIELD.findall(source)
        if not field_names:
            return None

        pattern = cls._PATTERN_FIELD.sub(
            lambda match: f"(?P<{match.group(1)}>.+?)",
            re.escape(source).replace(r"\{", "{").replace(r"\}", "}"),
        )
        return re.compile(pattern)

    @staticmethod
    def _contains_chinese(text: str) -> bool:
        """
        判断文本是否包含中文字符。
        """
        return any("\u4e00" <= char <= "\u9fff" for char in text)

    @staticmethod
    def _format(template: str, kwargs: dict[str, Any]) -> str:
        """
        格式化翻译模板，参数缺失时保留模板原文。
        """
        if not kwargs:
            return template
        try:
            return template.format(**kwargs)
        except (KeyError, AttributeError, IndexError):
            return template
