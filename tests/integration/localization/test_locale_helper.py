"""
验证本地化资源加载与语言选择。
"""

import ast
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException

from app.factory import create_app, localized_http_exception_handler
from app.runtime.localization import LocaleHelper
from app.runtime.progress import ProgressHelper
from app.schemas.dashboard import ScheduleInfo, ScheduleProgress
from app.schemas.response import Response
from version import APP_VERSION


def _has_chinese(text: str) -> bool:
    """
    判断文本是否包含中文字符。
    """
    return any("\u4e00" <= char <= "\u9fff" for char in text)


def _sample_message_expression(value: ast.AST) -> list[str]:
    """
    从接口 message 表达式中生成用于翻译校验的样本文本。
    """
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return [value.value]
    if isinstance(value, ast.JoinedStr):
        parts = []
        has_chinese = False
        index = 0
        for item in value.values:
            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                parts.append(item.value)
                has_chinese = has_chinese or _has_chinese(item.value)
            else:
                index += 1
                parts.append(f"样例{index}")
        return ["".join(parts)] if has_chinese else []
    if isinstance(value, ast.IfExp):
        return _sample_message_expression(value.body) + _sample_message_expression(value.orelse)
    if isinstance(value, ast.BoolOp):
        samples = []
        for item in value.values:
            samples.extend(_sample_message_expression(item))
        return samples
    if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Add):
        left_samples = _sample_message_expression(value.left)
        right_samples = _sample_message_expression(value.right)
        if left_samples and right_samples:
            return [left + right for left in left_samples for right in right_samples]
        if left_samples:
            return [f"{left}样例" for left in left_samples]
        if right_samples:
            return [f"样例{right}" for right in right_samples]
    return []


def _sample_progress_text_expression(value: ast.AST) -> list[str]:
    """
    从进度 text 表达式中生成用于翻译校验的样本文本。
    """
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return [value.value]
    if isinstance(value, ast.JoinedStr):
        samples = [""]
        placeholder_index = 0
        for item in value.values:
            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                choices = [item.value]
            elif isinstance(item, ast.FormattedValue):
                choices = [
                    sample
                    for sample in _sample_progress_text_expression(item.value)
                    if _has_chinese(sample)
                ]
                if not choices:
                    placeholder_index += 1
                    choices = [f"样例{placeholder_index}"]
            else:
                placeholder_index += 1
                choices = [f"样例{placeholder_index}"]
            samples = [prefix + choice for prefix in samples for choice in choices]
        return [sample for sample in samples if _has_chinese(sample)]
    if isinstance(value, ast.IfExp):
        return (
            _sample_progress_text_expression(value.body)
            + _sample_progress_text_expression(value.orelse)
        )
    if isinstance(value, ast.BoolOp):
        samples = []
        for item in value.values:
            samples.extend(_sample_progress_text_expression(item))
        return samples
    if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Add):
        left_samples = _sample_progress_text_expression(value.left)
        right_samples = _sample_progress_text_expression(value.right)
        if left_samples and right_samples:
            return [left + right for left in left_samples for right in right_samples]
        if left_samples:
            return [f"{left}样例" for left in left_samples]
        if right_samples:
            return [f"样例{right}" for right in right_samples]
    return []


def _is_progress_text_call(node: ast.Call) -> bool:
    """
    判断调用是否可能写入前端展示的进度文本。
    """
    func = ast.unparse(node.func)
    return (
        func.endswith("progress_callback")
        or func.endswith(".update")
        or func.endswith(".end")
    )


def test_locale_helper_normalizes_supported_aliases():
    """
    语言别名应规范化为项目支持的语言标识。
    """
    assert LocaleHelper.normalize_locale("en") == "en-US"
    assert LocaleHelper.normalize_locale("zh_Hant") == "zh-TW"
    assert LocaleHelper.normalize_locale("unknown") == "zh-CN"


def test_locale_helper_reads_request_headers_by_priority():
    """
    请求语言应优先使用显式前端语言头，再回退 Accept-Language。
    """
    request = SimpleNamespace(
        headers={
            "x-moviepilot-locale": "en-US",
            "accept-language": "zh-TW,zh;q=0.9",
        }
    )

    assert LocaleHelper.get_locale_from_request(request) == "en-US"


def test_locale_helper_reads_query_locale_before_headers():
    """
    SSE 请求可通过查询参数显式指定前端语言。
    """
    request = SimpleNamespace(
        query_params={"locale": "zh-TW"},
        headers={
            "x-moviepilot-locale": "en-US",
            "accept-language": "en-US",
        },
    )

    assert LocaleHelper.get_locale_from_request(request) == "zh-TW"


def test_locale_helper_parses_accept_language_quality():
    """
    Accept-Language 应按 q 权重选择支持的语言。
    """
    request = SimpleNamespace(
        headers={
            "accept-language": "fr-FR, en-US;q=0.8, zh-TW;q=0.9",
        }
    )

    assert LocaleHelper.get_locale_from_request(request) == "zh-TW"


def test_locale_helper_translates_module_name_and_keeps_missing_text():
    """
    翻译存在时返回目标语言，缺失时返回默认文本。
    """
    assert LocaleHelper.translate(
        "system.modules.DoubanModule.name",
        locale="en-US",
        default="豆瓣",
    ) == "Douban"
    assert LocaleHelper.translate_text("模块不支持测试", locale="en-US") == "Module does not support testing"
    assert LocaleHelper.translate_text(
        "requirements.txt 文件下载失败", locale="en-US"
    ) == "Failed to download requirements.txt"
    assert LocaleHelper.translate_text("未收录的中文错误", locale="en-US") == "未收录的中文错误"


def test_locale_helper_translates_dynamic_message_patterns():
    """
    动态消息应保留变量并翻译模板文本。
    """
    assert LocaleHelper.translate_text(
        "无法连接Qbittorrent下载器：默认",
        locale="en-US",
    ) == "Unable to connect to qBittorrent downloader: 默认"
    assert LocaleHelper.translate_text(
        "无法连接 api.themoviedb.org，错误码：403",
        locale="en-US",
    ) == "Unable to connect to api.themoviedb.org, error code: 403"
    assert LocaleHelper.translate_text(
        "飞书 工作 未就绪",
        locale="zh-TW",
    ) == "飛書 工作 尚未就緒"


def test_locale_helper_translates_common_backend_response_messages():
    """
    常见后端链路消息应能生成英文展示文本。
    """
    samples = {
        "QQ Bot 默认 未就绪": "QQ Bot 默认 is not ready",
        "微信 ClawBot 工作 未就绪：未登录": "WeChat ClawBot 工作 is not ready: 未登录",
        "无法打开网站！": "Unable to open the site!",
        "错误：403 Forbidden": "Error: 403 Forbidden",
        "站点【https://example.com】不存在": "Site [https://example.com] does not exist",
        "下载字幕文件失败，状态码：404 Not Found": "Failed to download subtitle file, status code: 404 Not Found",
        "未获取到第 2 季的总集数": "Unable to get the total episode count for season 2",
        "电影.mkv 已在整理队列中": "电影.mkv is already in the organization queue",
        "未识别到媒体信息，类型：电视剧，id：123": "Unable to recognize media information, type: 电视剧, id: 123",
        "默认 的下载目录 /downloads 不存在": "Download directory for 默认 does not exist: /downloads",
        "不支持 Local 到 Alist 的文件整理": "File organization from Local to Alist is not supported",
        "文件 /tmp/a.mkv 不存在": "File /tmp/a.mkv does not exist",
        "添加种子任务失败：种子无效": "Failed to add torrent task: 种子无效",
        "检查授权状态失败: timeout": "Failed to check authorization status: timeout",
        "未找到名为 工作 的微信 ClawBot 通知配置": (
            "No WeChat ClawBot notification configuration named 工作 was found"
        ),
        "整理记录不存在: 1, 2": "Organization record does not exist: 1, 2",
        "插件要求 MoviePilot 版本 >=2.14.0，当前版本 2.13.0 不满足，已拒绝安装": (
            "The plugin requires MoviePilot version >=2.14.0, but current version 2.13.0 "
            "does not satisfy it. Installation was rejected"
        ),
        "已安排一次性 release 升级并重启": "Scheduled one-shot release upgrade and restart",
        "已将微信 ClawBot 登录缓存从 old 迁移到 new": (
            "Migrated WeChat ClawBot login cache from old to new"
        ),
        "搜索完成，共 3 个资源": "Search completed, 3 resources",
        "正在搜索关键字，已完成 1 / 6 个请求 ...": (
            "Searching 关键字, completed 1/6 requests ..."
        ),
        "正在搜索字幕关键字，已完成 1 / 6 个请求 ...": (
            "Searching subtitles 关键字, completed 1/6 requests ..."
        ),
        "未开启任何支持字幕搜索的有效站点，无法搜索字幕": (
            "No valid subtitle-search site is enabled, unable to search subtitles"
        ),
        "用户名或密码错误": "Incorrect username or password",
        "工具 'query_schedulers' 未找到": "Tool 'query_schedulers' was not found",
        "插件 test 不存在或未加载": "Plugin test does not exist or is not loaded",
        "站点 1 不存在": "Site 1 does not exist",
        "智能助手未启用，请先在系统设置中开启。": (
            "The assistant is not enabled. Enable it in system settings first."
        ),
        "智能助手执行失败: timeout": "Assistant execution failed: timeout",
    }

    for message, expected in samples.items():
        assert LocaleHelper.translate_text(message, locale="en-US") == expected


def test_database_backup_messages_have_english_and_traditional_chinese() -> None:
    """
    数据库备份 API 与配置校验文案应覆盖所有受支持的非默认语言。
    """
    samples = {
        "读取数据库备份列表失败，请查看日志": (
            "Failed to load database backups. Check the logs for details",
            "讀取資料庫備份清單失敗，請查看日誌",
        ),
        "创建数据库备份失败，请查看日志": (
            "Failed to create the database backup. Check the logs for details",
            "建立資料庫備份失敗，請查看日誌",
        ),
        "已有数据库备份任务正在执行": (
            "A database backup task is already in progress",
            "已有資料庫備份任務正在執行",
        ),
        "数据库备份文件名无效": (
            "The database backup file name is invalid",
            "資料庫備份檔名無效",
        ),
        "数据库备份不存在": (
            "The database backup does not exist",
            "資料庫備份不存在",
        ),
        "校验数据库备份失败，请查看日志": (
            "Failed to verify the database backup. Check the logs for details",
            "驗證資料庫備份失敗，請查看日誌",
        ),
        "删除数据库备份失败，请查看日志": (
            "Failed to delete the database backup. Check the logs for details",
            "刪除資料庫備份失敗，請查看日誌",
        ),
        "数据库备份周期格式不正确": (
            "The database backup schedule format is invalid",
            "資料庫備份週期格式不正確",
        ),
        "数据库备份目录必须是路径字符串": (
            "The database backup directory must be a path string",
            "資料庫備份目錄必須是路徑字串",
        ),
        "数据库备份过期天数必须是大于等于 0 的整数": (
            "Database backup retention days must be an integer greater than or equal to 0",
            "資料庫備份過期天數必須是大於等於 0 的整數",
        ),
        "数据库备份最大保留份数必须是大于等于 0 的整数": (
            "The maximum number of database backups must be an integer greater than or equal to 0",
            "資料庫備份最大保留份數必須是大於等於 0 的整數",
        ),
    }

    for message, (english, traditional_chinese) in samples.items():
        assert LocaleHelper.translate_text(message, locale="en-US") == english
        assert (
            LocaleHelper.translate_text(message, locale="zh-TW")
            == traditional_chinese
        )


def test_response_localizes_message_from_locale_context():
    """
    通用 Response 应根据请求语言上下文直接翻译消息。
    """
    token = LocaleHelper.set_current_locale("en-US")
    try:
        response = Response(success=False, message="模块不支持测试")
    finally:
        LocaleHelper.reset_current_locale(token)

    assert response.message == "Module does not support testing"
    assert not hasattr(response, "message_i18n")


def test_http_exception_handler_returns_localized_response_envelope():
    """
    HTTPException 响应应统一封装并直接翻译错误文本。
    """
    token = LocaleHelper.set_current_locale("en-US")
    try:
        response = asyncio.run(
            localized_http_exception_handler(
                SimpleNamespace(
                    query_params={},
                    headers={"accept-language": "en-US"},
                ),
                HTTPException(status_code=401, detail="用户名或密码错误"),
            )
        )
    finally:
        LocaleHelper.reset_current_locale(token)

    assert response.status_code == 401
    payload = json.loads(response.body)
    assert payload == {
        "success": False,
        "message": "Incorrect username or password",
        "data": None,
    }


def test_application_docs_use_v1_openapi_and_backend_version():
    """
    接口文档应展示 v1 地址并使用真实后端版本号；是否开放由 API_DOCS_ENABLE 决定。
    """
    app = create_app()

    assert app.version == APP_VERSION
    assert app.openapi()["info"]["version"] == APP_VERSION
    assert "/api/v1/openapi.json" in {route.path for route in app.routes}
    assert "/api/v2/openapi.json" not in {route.path for route in app.routes}


def test_progress_helper_get_adds_i18n_fields_without_mutating_cache():
    """
    通用进度字典应返回展示字段翻译，同时保留缓存中的原始中文。
    """
    progress = ProgressHelper("__test_i18n_progress")
    progress.start()
    progress.update(
        text="开始同步媒体服务器，共 2 个 ...",
        data={"error": "后台服务不存在"},
    )

    detail = progress.get(locale="en-US")
    assert detail is not None
    assert detail["text"] == "开始同步媒体服务器，共 2 个 ..."
    assert detail["text_i18n"] == "Starting media server sync, 2 servers ..."
    assert detail["data"]["error"] == "后台服务不存在"
    assert detail["data"]["error_i18n"] == "Background service does not exist"

    detail["data"]["error_i18n"] = "mutated"
    second_detail = progress.get(locale="en-US")
    assert second_detail is not None
    assert second_detail["data"]["error_i18n"] == "Background service does not exist"


def test_schedule_info_auto_fills_i18n_display_fields():
    """
    后台服务数据应补充前端展示所需的多语言字段。
    """
    token = LocaleHelper.set_current_locale("en-US")
    try:
        schedule = ScheduleInfo(
            id="mediaserver_sync",
            name="同步媒体服务器",
            provider="[系统]",
            status="等待",
            next_run="2小时3分钟",
            progress_text="开始同步媒体服务器，共 2 个 ...",
            progress_detail=ScheduleProgress(
                id="mediaserver_sync",
                name="同步媒体服务器",
                provider="[系统]",
                text="媒体服务器 Emby 无可同步媒体库",
                error="后台服务不存在",
            ),
        )
    finally:
        LocaleHelper.reset_current_locale(token)

    assert schedule.name_i18n == "Sync Media Servers"
    assert schedule.provider_i18n == "[System]"
    assert schedule.status_i18n == "Waiting"
    assert schedule.next_run_i18n == "2h 3m"
    assert schedule.progress_text_i18n == "Starting media server sync, 2 servers ..."
    assert schedule.progress_detail.text_i18n == "Media server Emby has no libraries to sync"
    assert schedule.progress_detail.error_i18n == "Background service does not exist"

    token = LocaleHelper.set_current_locale("en-US")
    try:
        dynamic_schedule = ScheduleInfo(
            id="mediaserver_sync_example",
            name="同步媒体服务器 - Plex",
            progress_text="同步媒体服务器 - Plex 开始执行 ...",
        )
    finally:
        LocaleHelper.reset_current_locale(token)
    assert dynamic_schedule.name_i18n == "Sync Media Server - Plex"
    assert dynamic_schedule.progress_text_i18n == "Starting media server sync - Plex ..."


def test_scheduler_progress_patterns_translate_dynamic_texts():
    """
    定时任务进度动态模板应翻译固定词并保留业务变量。
    """
    assert (
        LocaleHelper.translate_text("同步媒体服务器 开始执行 ...", locale="en-US")
        == "Starting Sync Media Servers ..."
    )
    assert (
        LocaleHelper.translate_text("同步媒体服务器 执行完成", locale="en-US")
        == "Sync Media Servers completed"
    )
    assert (
        LocaleHelper.translate_text("同步媒体服务器 执行失败", locale="zh-TW")
        == "同步媒體伺服器 執行失敗"
    )
    assert (
        LocaleHelper.translate_text("工作流动作（1/3）动作A 执行完成", locale="en-US")
        == "Workflow action (1/3) 动作A completed"
    )


def test_scheduler_progress_texts_have_english_translations():
    """
    定时任务相关进度文案应有英文翻译，避免前端切英文后回退中文。
    """
    untranslated = []
    progress_paths = [
        *sorted(Path("app/scheduler").glob("*.py")),
        Path("app/chain/torrents.py"),
        Path("app/chain/mediaserver.py"),
        Path("app/chain/site.py"),
        Path("app/chain/recommend.py"),
        *sorted(Path("app/chain/transfer").glob("*.py")),
        *sorted(Path("app/chain/subscribe").glob("*.py")),
        Path("app/chain/workflow.py"),
    ]
    for path in progress_paths:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not _is_progress_text_call(node):
                continue
            for keyword in node.keywords:
                if keyword.arg != "text":
                    continue
                for message in _sample_progress_text_expression(keyword.value):
                    translated = LocaleHelper.translate_text(message, locale="en-US")
                    if translated == message:
                        untranslated.append(f"{path}:{keyword.value.lineno}:{message}")

    assert untranslated == []


def test_api_endpoint_literal_messages_have_english_translations():
    """
    接口直接返回的中文 message 应有英文翻译，避免前端切英文后回退中文。
    """
    untranslated = []
    for path in Path("app/api/endpoints").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if keyword.arg != "message":
                    continue
                value = keyword.value
                if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
                    continue
                message = value.value
                if not any("\u4e00" <= char <= "\u9fff" for char in message):
                    continue
                translated = LocaleHelper.translate_text(message, locale="en-US")
                if translated == message:
                    untranslated.append(f"{path}:{value.lineno}:{message}")

    assert untranslated == []


def test_api_endpoint_dynamic_messages_have_english_translations():
    """
    接口动态拼接的中文 message 应由模板翻译覆盖。
    """
    untranslated = []
    for path in Path("app/api/endpoints").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if keyword.arg != "message":
                    continue
                value = keyword.value
                if not isinstance(value, ast.JoinedStr):
                    continue
                parts = []
                has_chinese = False
                index = 0
                for item in value.values:
                    if isinstance(item, ast.Constant) and isinstance(item.value, str):
                        parts.append(item.value)
                        has_chinese = has_chinese or _has_chinese(item.value)
                    else:
                        index += 1
                        parts.append(f"样例{index}")
                if not has_chinese:
                    continue
                message = "".join(parts)
                translated = LocaleHelper.translate_text(message, locale="en-US")
                if translated == message:
                    untranslated.append(f"{path}:{value.lineno}:{message}")

    assert untranslated == []


def test_api_endpoint_message_expressions_have_english_translations():
    """
    接口 message 表达式中的中文分支应有英文翻译。
    """
    untranslated = []
    for path in Path("app/api/endpoints").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if ast.unparse(node.func) not in {"schemas.Response", "Response"}:
                continue
            for keyword in node.keywords:
                if keyword.arg != "message":
                    continue
                for message in _sample_message_expression(keyword.value):
                    if not _has_chinese(message):
                        continue
                    translated = LocaleHelper.translate_text(message, locale="en-US")
                    if translated == message:
                        untranslated.append(f"{path}:{keyword.value.lineno}:{message}")

    assert untranslated == []


def test_api_endpoint_http_exception_details_have_english_translations():
    """
    HTTPException 的中文 detail 应有英文翻译。
    """
    untranslated = []
    for path in Path("app/api/endpoints").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not ast.unparse(node.func).endswith("HTTPException"):
                continue
            for keyword in node.keywords:
                if keyword.arg != "detail":
                    continue
                for message in _sample_message_expression(keyword.value):
                    if not _has_chinese(message):
                        continue
                    translated = LocaleHelper.translate_text(message, locale="en-US")
                    if translated == message:
                        untranslated.append(f"{path}:{keyword.value.lineno}:{message}")

    assert untranslated == []


def test_storage_identity_and_cross_instance_transfer_errors_have_translations():
    """
    新身份快照校验和跨实例中转错误在英文、繁中界面均保留可读的明确原因。
    """
    samples = {
        "整理存储身份快照版本无效": "Invalid storage identity snapshot version",
        "整理存储身份快照必须包含字符串映射": "The storage identity snapshot must contain string mappings",
        "整理存储身份快照的身份与类型不完整": "The storage identity snapshot has incomplete identity and type mappings",
        "整理存储身份快照的首项或提供方关系无效": "The storage identity snapshot has an invalid primary instance or provider mapping",
        "文件 /movie.mkv 的存储身份已变化，禁止清理": "The storage identity of /movie.mkv has changed; cleanup is blocked",
        "文件 /movie.mkv 的存储身份已变化，禁止复制": "The storage identity of /movie.mkv has changed; copying is blocked",
        "文件 /movie.mkv 缺少跨存储复制所需的文件大小": "File /movie.mkv is missing the size required for copying between storage instances",
        "文件 /movie.mkv 的下载结果不属于当前整理临时目录": "The downloaded file for /movie.mkv is outside this organization task temporary directory",
        "文件 /movie.mkv 下载后的大小不一致，禁止上传": "The downloaded size of /movie.mkv does not match; uploading is blocked",
        "目标文件 /movie.mkv 上传后的身份无法确认，保留源文件": "The uploaded target /movie.mkv could not be verified; the source file is retained",
        "不支持 nas-home 到 nas-backup 的 link 文件整理": "File organization using link from nas-home to nas-backup is not supported",
    }
    for source, expected in samples.items():
        assert LocaleHelper.translate_text(source, locale="en-US") == expected
        assert LocaleHelper.translate_text(source, locale="zh-TW") != source
        assert LocaleHelper.translate_text(source, locale="zh-CN") == source


def _flatten_catalog(catalog: dict, prefix: str = "") -> dict:
    """
    将结构化翻译表展平为点分隔键，便于跨语言比较键集合。
    """
    flattened = {}
    for key, value in catalog.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flattened.update(_flatten_catalog(value, path))
        else:
            flattened[path] = value
    return flattened


def test_locale_helper_supports_vietnamese_aliases_and_request_headers():
    """
    越南语别名、显式语言头与 Accept-Language 均应解析为 vi-VN。
    """
    assert "vi-VN" in LocaleHelper.SUPPORTED_LOCALES
    assert LocaleHelper.normalize_locale("vi") == "vi-VN"
    assert LocaleHelper.normalize_locale("vi_VN") == "vi-VN"
    assert LocaleHelper.normalize_locale("vi-vn") == "vi-VN"

    header_request = SimpleNamespace(
        headers={
            "x-moviepilot-locale": "vi-VN",
            "accept-language": "en-US",
        }
    )
    assert LocaleHelper.get_locale_from_request(header_request) == "vi-VN"

    accept_request = SimpleNamespace(
        headers={"accept-language": "fr-FR, vi;q=0.9, en-US;q=0.8"}
    )
    assert LocaleHelper.get_locale_from_request(accept_request) == "vi-VN"


def test_locale_helper_translates_vietnamese_messages_and_patterns():
    """
    越南语应覆盖模块信息、精确消息与动态消息模板，并保留变量。
    """
    assert LocaleHelper.translate(
        "system.modules.QbittorrentModule.description",
        locale="vi-VN",
    ) == "Kết nối trình tải qBittorrent: tạo, tạm dừng và quản lý tác vụ tải."
    assert LocaleHelper.translate_text("模块不支持测试", locale="vi-VN") == (
        "Module không hỗ trợ kiểm tra"
    )
    assert LocaleHelper.translate_text("用户名或密码错误", locale="vi-VN") == (
        "Tên người dùng hoặc mật khẩu không đúng"
    )
    assert LocaleHelper.translate_text(
        "无法连接Qbittorrent下载器：默认",
        locale="vi-VN",
    ) == "Không kết nối được trình tải qBittorrent: 默认"
    assert LocaleHelper.translate_text(
        "搜索完成，共 3 个资源",
        locale="vi-VN",
    ) == "Tìm kiếm hoàn tất, tổng cộng 3 tài nguyên"
    assert LocaleHelper.translate_text("未收录的中文错误", locale="vi-VN") == "未收录的中文错误"


def test_vietnamese_catalog_matches_english_keys_without_chinese_text():
    """
    越南语翻译表应与英文表键、模板源和占位符完全一致，且译文不含中文。
    """
    locales_dir = Path("app/locales")
    english = json.loads((locales_dir / "en-US.json").read_text(encoding="utf-8"))
    vietnamese = json.loads((locales_dir / "vi-VN.json").read_text(encoding="utf-8"))

    assert set(_flatten_catalog(vietnamese["system"])) == set(
        _flatten_catalog(english["system"])
    )
    assert list(vietnamese["messages"]) == list(english["messages"])
    assert [item["source"] for item in vietnamese["message_patterns"]] == [
        item["source"] for item in english["message_patterns"]
    ]

    translated_values = [
        *_flatten_catalog(vietnamese["system"]).values(),
        *vietnamese["messages"].values(),
        *(item["target"] for item in vietnamese["message_patterns"]),
        *_flatten_catalog(english["system"]).values(),
        *english["messages"].values(),
        *(item["target"] for item in english["message_patterns"]),
    ]
    assert [value for value in translated_values if _has_chinese(value)] == []

    def placeholders(text: str) -> set:
        """
        提取模板中的命名占位符集合。
        """
        import re

        return set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", text))

    for english_item, vietnamese_item in zip(
        english["message_patterns"], vietnamese["message_patterns"]
    ):
        assert placeholders(vietnamese_item["target"]) == placeholders(
            english_item["target"]
        )


def test_all_backend_message_kwargs_have_english_and_vietnamese_translations():
    """
    全后端 message/msg/detail 中文文案在英文与越南语下均不得回退中文原文。
    """

    def samples(value: ast.AST) -> list[str]:
        """
        从消息表达式生成样本文本，动态部分以 X 代替。
        """
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            return [value.value]
        if isinstance(value, ast.JoinedStr):
            parts = []
            has_chinese = False
            for item in value.values:
                if isinstance(item, ast.Constant) and isinstance(item.value, str):
                    parts.append(item.value)
                    has_chinese = has_chinese or _has_chinese(item.value)
                else:
                    parts.append("X")
            return ["".join(parts)] if has_chinese else []
        if isinstance(value, ast.IfExp):
            return samples(value.body) + samples(value.orelse)
        if isinstance(value, ast.BoolOp):
            result = []
            for item in value.values:
                result.extend(samples(item))
            return result
        return []

    untranslated = []
    for path in sorted(Path("app").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if keyword.arg not in {"message", "msg", "detail"}:
                    continue
                for message in samples(keyword.value):
                    if not _has_chinese(message):
                        continue
                    for locale in ("en-US", "vi-VN"):
                        if LocaleHelper.translate_text(message, locale=locale) == message:
                            untranslated.append(
                                f"{locale}:{path}:{keyword.value.lineno}:{message}"
                            )

    assert untranslated == []


def test_checkpoint2_messages_translate_in_english_and_vietnamese():
    """
    第二批接口与结果消息应保留变量并按统一术语翻译。
    """
    samples = {
        "订阅已存在": (
            "The subscription already exists",
            "Đăng ký theo dõi đã tồn tại",
        ),
        "站点配置已变化或已删除，稍后重试": (
            "The site configuration has changed or was deleted; try again later",
            "Cấu hình trang nguồn đã thay đổi hoặc bị xóa, vui lòng thử lại sau",
        ),
        "动作执行超时（30秒）": (
            "Action execution timed out (30 seconds)",
            "Thực thi hành động hết thời gian (30 giây)",
        ),
        "无法连接qBittorrent下载器": (
            "Unable to connect to the qBittorrent downloader",
            "Không kết nối được trình tải qBittorrent",
        ),
        "工作流已取消": ("Workflow cancelled", "Quy trình đã bị hủy"),
    }
    for message, (english, vietnamese) in samples.items():
        assert LocaleHelper.translate_text(message, locale="en-US") == english
        assert LocaleHelper.translate_text(message, locale="vi-VN") == vietnamese


def test_settings_and_notification_catalogs_match_between_english_and_vietnamese():
    """
    设置说明与通知模板的英文、越南语键应完全一致，译文除模板内的
    数据比对键外不含中文，且 Jinja 变量集合与中文默认模板一致。
    """
    import re

    locales_dir = Path("app/locales")
    catalogs = {
        locale: json.loads((locales_dir / f"{locale}.json").read_text(encoding="utf-8"))
        for locale in ("zh-CN", "en-US", "vi-VN")
    }
    for section in ("settings", "notifications"):
        assert set(_flatten_catalog(catalogs["vi-VN"][section])) == set(
            _flatten_catalog(catalogs["en-US"][section])
        )
        assert set(_flatten_catalog(catalogs["zh-CN"][section])) == set(
            _flatten_catalog(catalogs["en-US"][section])
        )
    assert len(catalogs["en-US"]["settings"]) == 346

    def jinja_vars(text: str) -> set:
        """
        提取 Jinja 模板中出现的变量名集合。
        """
        blocks = re.findall(r"\{\{.*?\}\}|\{%.*?%\}", text, flags=re.S)
        return set(re.findall(
            r"[A-Za-z_][A-Za-z0-9_.]*",
            re.sub(r'"[^"]*"', "", " ".join(blocks)),
        ))

    for scene, fields in catalogs["zh-CN"]["notifications"]["templates"].items():
        for field, source in fields.items():
            for locale in ("en-US", "vi-VN"):
                translated = catalogs[locale]["notifications"]["templates"][scene][field]
                assert jinja_vars(translated) == jinja_vars(source)
                # 模板中 type == "音乐" 是与业务数据的比对键，不是展示文本。
                assert not _has_chinese(translated.replace('"音乐"', ""))
    for locale in ("en-US", "vi-VN"):
        for entry in catalogs[locale]["settings"].values():
            assert not _has_chinese(entry["description"])


def test_translate_description_prefers_stable_key_then_text_table_then_original():
    """
    配置说明翻译应优先稳定键，其次存量文本表，缺失时回退中文原文。
    """
    assert LocaleHelper.translate_description(
        "TMDB 接口访问密钥",
        key="settings.TMDB_API_KEY.description",
        locale="vi-VN",
    ) == "Khóa truy cập API TMDB"
    assert LocaleHelper.translate_description(
        "下载目录", key="settings.NOPE.description", locale="en-US",
    ) == "Download directory"
    assert LocaleHelper.translate_description(
        "未翻译的说明", key="settings.NOPE.description", locale="en-US",
    ) == "未翻译的说明"
    assert LocaleHelper.translate_description("", locale="en-US") == ""


def test_localize_schema_adds_parallel_fields_without_mutating_original():
    """
    Schema 本地化应递归补充并行字段、保留原文且不修改输入。
    """
    schema = {
        "description": "下载器配置",
        "properties": {
            "name": {"type": "string", "description": "名称"},
            "nested": {
                "type": "object",
                "properties": {"enabled": {"description": "是否启用"}},
            },
        },
        "$defs": {"Conf": {"title": "配置", "description": "未翻译的说明"}},
    }
    localized = LocaleHelper.localize_schema(
        schema, key_prefix="settings.Downloaders", locale="vi-VN",
    )
    assert localized["description"] == "下载器配置"
    assert localized["description_i18n"] == "Cấu hình trình tải"
    assert localized["properties"]["name"]["description_i18n"] == "Tên"
    assert (
        localized["properties"]["nested"]["properties"]["enabled"]["description_i18n"]
        == "Có bật hay không"
    )
    assert localized["$defs"]["Conf"]["title_i18n"] == "Cấu hình"
    assert localized["$defs"]["Conf"]["description_i18n"] == "未翻译的说明"
    assert "description_i18n" not in schema
    assert "description_i18n" not in schema["properties"]["name"]


def test_settings_catalog_and_schema_expose_i18n_fields():
    """
    设置目录与值 Schema 应保留中文原字段并提供当前语言的并行字段。
    """
    from app.application.settings.contract import ALL_SETTING_SPECS, build_value_schema
    from app.application.settings.service import _catalog_item

    token = LocaleHelper.set_current_locale("vi-VN")
    try:
        item = _catalog_item(ALL_SETTING_SPECS["TMDB_API_KEY"])
        assert item["description"] == "TMDB 接口访问密钥"
        assert item["description_i18n"] == "Khóa truy cập API TMDB"
        assert item["label_i18n"] == "Khóa truy cập API TMDB"
        assert item["description_key"] == "settings.TMDB_API_KEY.description"
        schema = build_value_schema(ALL_SETTING_SPECS["Downloaders"])
        assert schema["description_i18n"] == "Cấu hình trình tải"
        assert schema["description"] == "下载器配置"
    finally:
        LocaleHelper.reset_current_locale(token)


def test_notification_default_template_uses_current_locale_and_custom_wins():
    """
    无用户定制时通知默认模板应按当前语言渲染，用户定制永远优先，
    默认语言下保持中文模板不变。
    """
    from app.application.messaging.template.render import render_content
    from app.schemas.message import Message
    from app.schemas.notification import NotificationTemplate
    from app.schemas.types import ContentType

    message = Message(ctype=ContentType.OrganizeSuccess)
    context = {"title_year": "Movie (2026)", "type": "电影", "file_count": 1}
    token = LocaleHelper.set_current_locale("vi-VN")
    try:
        rendered = render_content(message, NotificationTemplate(), context)
        assert rendered.title == "Movie (2026) đã vào thư viện"
        assert "Loại:" in rendered.text
        custom = render_content(
            message, NotificationTemplate(title="Tùy chỉnh {{ title_year }}"), context,
        )
        assert custom.title == "Tùy chỉnh Movie (2026)"
    finally:
        LocaleHelper.reset_current_locale(token)
    chinese = render_content(message, NotificationTemplate(), context)
    assert chinese.title == "Movie (2026) 已入库"
    assert LocaleHelper.notification_template("organizeSuccess", "title") is None
    assert LocaleHelper.translate_text(
        "Movie (2026) 已入库", locale="en-US",
    ) == "Movie (2026) added to library"


def test_plugin_i18n_translates_only_display_keys(tmp_path):
    """
    插件表单翻译只替换展示键下的精确匹配，配置值、选项值与事件不碰，
    中文 locale 与未命中文本保留原文，输入不被修改。
    """
    from app.runtime.extensions.plugin.i18n import (
        translate_plugin_payload,
        translate_plugin_text,
    )

    plugin_dir = tmp_path / "demoplugin"
    plugin_dir.mkdir()
    (plugin_dir / "i18n.json").write_text(json.dumps({
        "en-US": {"演示插件": "Demo Plugin", "启用": "Enable", "说明文字": "Help text"},
        "vi-VN": {"演示插件": "Plugin demo", "启用": "Bật", "说明文字": "Văn bản trợ giúp"},
    }, ensure_ascii=False), encoding="utf-8")
    payload = [{
        "component": "VSwitch",
        "props": {"label": "启用", "hint": "说明文字", "model": "启用"},
        "items": ["启用"],
        "options": [{"title": "启用", "value": "启用"}],
        "onclick": "启用",
        "unknown": "未收录",
    }]
    localized = translate_plugin_payload(
        "DemoPlugin", payload, locale="vi-VN", plugins_root=tmp_path,
    )
    assert localized[0]["props"] == {
        "label": "Bật", "hint": "Văn bản trợ giúp", "model": "启用",
    }
    assert localized[0]["items"] == ["启用"]
    assert localized[0]["options"] == [{"title": "Bật", "value": "启用"}]
    assert localized[0]["onclick"] == "启用"
    assert payload[0]["props"]["label"] == "启用"
    assert translate_plugin_payload(
        "DemoPlugin", payload, locale="zh-CN", plugins_root=tmp_path,
    ) is payload
    assert translate_plugin_text(
        "DemoPlugin", "演示插件", locale="en-US", plugins_root=tmp_path,
    ) == "Demo Plugin"
    assert translate_plugin_text(
        "DemoPlugin", "未收录", locale="en-US", plugins_root=tmp_path,
    ) == "未收录"
    assert translate_plugin_text(
        "../etc", "演示插件", locale="en-US", plugins_root=tmp_path,
    ) == "演示插件"


def test_all_settings_value_schema_field_descriptions_have_en_vi():
    """
    全部设置的嵌套字段说明在英文与越南语下均不得回退中文原文。

    覆盖 build_value_schema 递归生成的 description/title 并行字段，
    包括 $defs 中的下载器、媒体服务器、通知渠道、订阅与分类模型。
    """
    from app.application.settings.contract import ALL_SETTING_SPECS, build_value_schema

    samples = {
        "下载器配置。": ("Downloader configuration.", "Cấu hình trình tải."),
        "订阅名称": ("Subscription name", "Tên đăng ký theo dõi"),
        "是否洗版": (
            "Whether to upgrade to a better release (best-version upgrade)",
            "Có nâng cấp lên bản phát hành tốt hơn hay không",
        ),
        "目标分类 ID": ("Target category ID", "ID danh mục đích"),
    }
    for text, (english, vietnamese) in samples.items():
        assert LocaleHelper.translate_text(text, locale="en-US") == english
        assert LocaleHelper.translate_text(text, locale="vi-VN") == vietnamese

    def collect(node, spec_key, locale, untranslated):
        """
        递归收集并行字段仍含中文的说明节点。
        """
        if isinstance(node, dict):
            for field in ("description", "title"):
                value = node.get(field)
                localized = node.get(f"{field}_i18n")
                if (
                    isinstance(value, str)
                    and _has_chinese(value)
                    and isinstance(localized, str)
                    and _has_chinese(localized)
                ):
                    untranslated.append(f"{locale}:{spec_key}:{value}")
            for name, child in node.items():
                if not name.endswith("_i18n"):
                    collect(child, spec_key, locale, untranslated)
        elif isinstance(node, list):
            for child in node:
                collect(child, spec_key, locale, untranslated)

    untranslated = []
    for locale in ("en-US", "vi-VN"):
        token = LocaleHelper.set_current_locale(locale)
        try:
            for spec_key, spec in ALL_SETTING_SPECS.items():
                collect(build_value_schema(spec), spec_key, locale, untranslated)
        finally:
            LocaleHelper.reset_current_locale(token)
    assert untranslated == []


def test_accept_language_q_zero_excludes_language():
    """
    Accept-Language 中 q=0 的语言不得被选中，包括只有 q=0 条目、
    无效权重与默认语言被排除等情形。
    """
    cases = {
        "vi;q=0": "zh-CN",
        "vi;q=0, en;q=0.5": "en-US",
        "en;q=0, vi;q=0": "zh-CN",
        "fr;q=0.9, vi;q=0": "zh-CN",
        "VI;q=0.000": "zh-CN",
        "vi ; q = 0 , en;q=0.5": "en-US",
        "vi;q=abc, en;q=0.5": "en-US",
        "*;q=0, vi;q=0.5": "vi-VN",
        "zh-CN;q=0": "zh-TW",
        "zh;q=0": "en-US",
        "zh;q=0, *;q=0.5": "en-US",
        "*;q=0.5": "zh-CN",
        # 更具体的范围胜出：具体 q=0 排除主语言正权重，
        # 具体正权重覆盖主语言 q=0。
        "en-US;q=0, en;q=0.8": "zh-CN",
        "zh-TW;q=0, zh;q=0.8": "zh-CN",
        "vi;q=0, vi-VN;q=0.8": "vi-VN",
        "en;q=0, en-US;q=0.8": "en-US",
    }
    for header, expected in cases.items():
        request = SimpleNamespace(headers={"accept-language": header})
        assert LocaleHelper.get_locale_from_request(request) == expected, header


def test_normalize_locale_region_variants():
    """
    地区变体与 POSIX 形式应归一到仓库规范 locale，不支持的
    主语言回退默认语言，显式不支持语言时继续协商。
    """
    cases = {
        "vi": "vi-VN",
        "vi_VN": "vi-VN",
        "VI-vn": "vi-VN",
        "en_US": "en-US",
        "en-GB": "en-US",
        "en_AU": "en-US",
        " en_US.UTF-8 ": "en-US",
        "zh_CN": "zh-CN",
        "zh_TW": "zh-TW",
        "zh-HK": "zh-TW",
        "zh-MO": "zh-TW",
        "zh-Hans-CN": "zh-CN",
        "zh-Hant-HK": "zh-TW",
        "fr-FR": "zh-CN",
    }
    for raw, expected in cases.items():
        assert LocaleHelper.normalize_locale(raw) == expected, raw
    request = SimpleNamespace(headers={
        "x-moviepilot-locale": "fr-FR",
        "accept-language": "vi",
    })
    assert LocaleHelper.get_locale_from_request(request) == "vi-VN"


def test_plugin_i18n_locale_alias_keys(tmp_path):
    """
    插件 i18n.json 可用 en/vi/en_US 等别名声明语言表，规范键
    译文优先，别名只补缺失条目。
    """
    from app.runtime.extensions.plugin.i18n import translate_plugin_text

    plugin_dir = tmp_path / "demoplugin"
    plugin_dir.mkdir()
    (plugin_dir / "i18n.json").write_text(json.dumps({
        "en": {"演示插件": "Demo Plugin (alias)", "启用": "Enable"},
        "en-US": {"演示插件": "Demo Plugin"},
        "vi": {"演示插件": "Plugin demo", "启用": "Bật"},
    }, ensure_ascii=False), encoding="utf-8")
    assert translate_plugin_text(
        "DemoPlugin", "演示插件", locale="en-US", plugins_root=tmp_path,
    ) == "Demo Plugin"
    assert translate_plugin_text(
        "DemoPlugin", "启用", locale="en-US", plugins_root=tmp_path,
    ) == "Enable"
    assert translate_plugin_text(
        "DemoPlugin", "演示插件", locale="vi-VN", plugins_root=tmp_path,
    ) == "Plugin demo"
    assert translate_plugin_text(
        "DemoPlugin", "启用", locale="vi", plugins_root=tmp_path,
    ) == "Bật"


def test_plugin_endpoints_translate_display_fields(tmp_path, monkeypatch):
    """
    插件目录、表单 conf、页面、仪表板、侧栏及小组件等入口应按
    当前语言翻译展示文案，配置键与值保持不变。
    """
    from unittest.mock import patch

    from app.api.endpoints import plugin as plugin_endpoint
    from app.runtime.extensions.plugin import i18n as plugin_i18n
    from app.schemas.plugin import Plugin as PluginSchema
    from app.schemas.plugin import PluginDashboard

    plugin_dir = tmp_path / "demoplugin"
    plugin_dir.mkdir()
    (plugin_dir / "i18n.json").write_text(json.dumps({
        "vi-VN": {
            "演示插件": "Plugin demo",
            "演示说明": "Mô tả demo",
            "启用": "Bật",
            "侧栏标题": "Tiêu đề thanh bên",
            "仪表板": "Bảng điều khiển",
            "小组件": "Tiện ích",
        },
    }, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(plugin_i18n, "_DEFAULT_PLUGINS_ROOT", tmp_path)

    class _FakeInstance:
        """
        提供插件表单与页面所需的最小实例。
        """

        @staticmethod
        def get_render_mode():
            """
            返回渲染模式。
            """
            return "vuetify", ""

        @staticmethod
        def get_form():
            """
            返回含展示键与配置键的表单。
            """
            conf = [{"component": "VSwitch", "props": {"label": "启用", "model": "启用"}}]
            return conf, {"启用": True}

        @staticmethod
        def get_page():
            """
            返回含展示键的页面。
            """
            return [{"component": "VCard", "props": {"title": "演示插件"}}]

    class _FakeManager:
        """
        提供插件入口测试所需的最小管理器。
        """

        running_plugins = {"DemoPlugin": _FakeInstance()}

        @staticmethod
        def get_plugin_config(plugin_id):
            """
            返回已保存配置。
            """
            return {}

        @staticmethod
        def get_plugin_sidebar_nav():
            """
            返回侧栏导航项。
            """
            return [{"plugin_id": "DemoPlugin", "nav_key": "main", "title": "侧栏标题"}]

        @staticmethod
        def get_plugin_dashboard_meta():
            """
            返回仪表板元信息。
            """
            return [{"id": "DemoPlugin", "name": "仪表板", "key": ""}]

        @staticmethod
        def get_plugin_dashboard(plugin_id, key, user_agent=None):
            """
            返回仪表板配置。
            """
            return PluginDashboard(
                id=plugin_id,
                name="仪表板",
                elements=[{"component": "VCard", "props": {"title": "演示插件"}}],
            )

        @staticmethod
        def get_plugin_widget_meta():
            """
            返回小组件元信息。
            """
            return [{
                "plugin_id": "DemoPlugin",
                "plugin_name": "演示插件",
                "key": "",
                "name": "小组件",
                "description": "演示说明",
            }]

        @staticmethod
        def get_plugin_agent_pets():
            """
            返回 Agent 形象声明。
            """
            return [{
                "plugin_id": "DemoPlugin",
                "source_plugin_id": "DemoPlugin",
                "plugin_name": "演示插件",
                "key": "pet",
                "name": "小组件",
                "description": "演示说明",
            }]

        @staticmethod
        def get_plugin_remotes():
            """
            返回联邦远程入口。
            """
            return [{"id": "DemoPlugin", "name": "演示插件", "url": "/remoteEntry.js"}]

    class _FakeCatalogQuery:
        """
        提供插件目录查询的最小实现。
        """

        @staticmethod
        async def query(state, force):
            """
            返回已安装与市场插件各一个。
            """
            return [
                PluginSchema(
                    id="DemoPlugin", plugin_name="演示插件",
                    plugin_desc="演示说明", installed=True,
                ),
                PluginSchema(
                    id="MarketPlugin", plugin_name="演示插件",
                    plugin_desc="演示说明", installed=False,
                ),
            ]

    token = LocaleHelper.set_current_locale("vi-VN")
    try:
        with (
            patch.object(plugin_endpoint, "get_plugin_manager", return_value=_FakeManager()),
            patch.object(
                plugin_endpoint, "get_plugin_catalog_query",
                return_value=_FakeCatalogQuery(),
            ),
        ):
            catalog = asyncio.run(plugin_endpoint.all_plugins(_="admin"))
            # 原字段保留原文，译文走并行 *_i18n 字段。
            assert catalog[0].plugin_name == "演示插件"
            assert catalog[0].plugin_name_i18n == "Plugin demo"
            assert catalog[0].plugin_desc == "演示说明"
            assert catalog[0].plugin_desc_i18n == "Mô tả demo"
            # 市场条目无本地 i18n.json，_i18n 与原文相同供检索回退。
            assert catalog[1].plugin_name == "演示插件"
            assert catalog[1].plugin_name_i18n == "演示插件"

            form = plugin_endpoint.plugin_form("DemoPlugin", _="admin")
            assert form["conf"][0]["props"] == {"label": "Bật", "model": "启用"}
            assert form["model"] == {"启用": True}

            page = plugin_endpoint.plugin_page("DemoPlugin", _="admin")
            assert page["page"][0]["props"]["title"] == "Plugin demo"

            sidebar = plugin_endpoint.plugin_sidebar_nav(_="token")
            assert sidebar[0]["title"] != "Tiêu đề thanh bên"
            assert sidebar[0]["title_i18n"] == "Tiêu đề thanh bên"
            assert sidebar[0]["nav_key"] == "main"

            meta = plugin_endpoint.plugin_dashboard_meta(_="admin")
            assert meta[0]["name_i18n"] == "Bảng điều khiển"

            dashboard = plugin_endpoint.plugin_dashboard_by_key(
                "DemoPlugin", "", _="admin",
            )
            assert dashboard.name_i18n == "Bảng điều khiển"
            assert dashboard.elements[0]["props"]["title"] == "Plugin demo"

            widgets = plugin_endpoint.plugin_widgets_meta(_="admin")
            assert widgets[0]["plugin_name"] == "演示插件"
            assert widgets[0]["plugin_name_i18n"] == "Plugin demo"
            assert widgets[0]["name_i18n"] == "Tiện ích"
            assert widgets[0]["description_i18n"] == "Mô tả demo"

            pets = plugin_endpoint.plugin_agent_pets(_="token")
            assert pets[0]["plugin_name"] == "演示插件"
            assert pets[0]["plugin_name_i18n"] == "Plugin demo"
            assert pets[0]["name_i18n"] == "Tiện ích"

            remotes = asyncio.run(plugin_endpoint.remotes(token="moviepilot"))
            assert remotes[0]["name"] == "演示插件"
            assert remotes[0]["name_i18n"] == "Plugin demo"
            assert remotes[0]["url"] == "/remoteEntry.js"
    finally:
        LocaleHelper.reset_current_locale(token)


def test_plugin_i18n_dynamic_placeholder_patterns(tmp_path):
    """
    插件译文键可含 {} 与 {name} 动态占位，精确匹配优先，
    未命中与简体中文保留原文，配置值不被模式吞掉。
    """
    from app.runtime.extensions.plugin.i18n import (
        translate_plugin_payload,
        translate_plugin_text,
        translate_with_table,
    )

    table = {
        "已处理 {count} 个文件": "Đã xử lý {count} tệp",
        "任务 {} 已完成": "Tác vụ {} đã xong",
        "已处理 3 个文件": "Ba tệp (chính xác)",
        "未知 {missing}": "Thiếu {missing}",
    }
    assert translate_with_table(table, "已处理 12 个文件") == "Đã xử lý 12 tệp"
    assert translate_with_table(table, "已处理 3 个文件") == "Ba tệp (chính xác)"
    assert translate_with_table(table, "任务 同步 已完成") == "Tác vụ 同步 đã xong"
    assert translate_with_table(table, "未收录 9") == "未收录 9"

    plugin_dir = tmp_path / "demoplugin"
    plugin_dir.mkdir()
    (plugin_dir / "i18n.json").write_text(json.dumps({
        "vi-VN": {"共 {total} 项": "Tổng {total} mục"},
    }, ensure_ascii=False), encoding="utf-8")
    assert translate_plugin_text(
        "DemoPlugin", "共 5 项", locale="vi-VN", plugins_root=tmp_path,
    ) == "Tổng 5 mục"
    payload = {"props": {"label": "共 5 项", "model": "共 5 项"}}
    localized = translate_plugin_payload(
        "DemoPlugin", payload, locale="vi-VN", plugins_root=tmp_path,
    )
    assert localized["props"] == {"label": "Tổng 5 mục", "model": "共 5 项"}
    assert translate_plugin_text(
        "DemoPlugin", "共 5 项", locale="zh-CN", plugins_root=tmp_path,
    ) == "共 5 项"


def test_plugin_market_i18n_localizes_catalog_and_changelog():
    """
    市场索引 i18n（结构化字段与原文表）应本地化名称、描述、
    标签与更新记录，检索原文与简体中文展示不受影响。
    """
    from app.api.endpoints.plugin import _localize_plugin_display
    from app.runtime.extensions.plugin.i18n import normalize_plugin_market_i18n
    from app.schemas.plugin import Plugin as PluginSchema

    market = PluginSchema(
        id="MarketPlugin",
        plugin_name="演示插件",
        plugin_desc="演示说明",
        plugin_label="工具",
        installed=False,
        history={"1.0": "修复问题", "1.1": "新增功能"},
    )
    market.market_i18n = normalize_plugin_market_i18n({
        "vi": {
            "name": "Plugin chợ",
            "演示说明": "Mô tả chợ",
            "history": {"1.0": "Đã sửa lỗi"},
            "新增功能": "Thêm tính năng",
        },
        "fr-FR": {"name": "Ignore"},
        "en-US": {"name": "Market plugin"},
    })
    token = LocaleHelper.set_current_locale("vi-VN")
    try:
        localized = _localize_plugin_display(market)
    finally:
        LocaleHelper.reset_current_locale(token)
    # 原字段保留原文，译文走并行 *_i18n 字段供前端展示。
    assert localized.plugin_name == "演示插件"
    assert localized.plugin_name_i18n == "Plugin chợ"
    assert localized.plugin_desc == "演示说明"
    assert localized.plugin_desc_i18n == "Mô tả chợ"
    assert localized.plugin_label == "工具"
    assert localized.plugin_label_i18n == "工具"
    assert localized.history == {"1.0": "修复问题", "1.1": "新增功能"}
    assert localized.history_i18n == {"1.0": "Đã sửa lỗi", "1.1": "Thêm tính năng"}
    # 原条目不被修改，检索仍用中文原文。
    assert market.plugin_name == "演示插件"
    assert market.history["1.0"] == "修复问题"
    # 市场译文不进入 API 响应模型。
    assert "market_i18n" not in localized.model_dump()

    token = LocaleHelper.set_current_locale("zh-CN")
    try:
        zh = _localize_plugin_display(market)
        assert zh.plugin_name == "演示插件"
        assert zh.plugin_name_i18n == "演示插件"
    finally:
        LocaleHelper.reset_current_locale(token)


def test_openapi_localization_covers_summaries_only():
    """
    OpenAPI 只本地化供人阅读的 summary/info/tags 说明，
    Schema 与参数说明等开发者合同保持原文且不修改输入。
    """
    schema = {
        "info": {"title": "MoviePilot", "description": "所有插件"},
        "tags": [{"name": "plugin", "description": "所有插件"}],
        "paths": {
            "/api/v1/plugin/": {
                "get": {
                    "summary": "所有插件",
                    "parameters": [{"name": "state", "description": "插件范围"}],
                    "responses": {"200": {"description": "成功"}},
                },
            },
        },
        "components": {
            "schemas": {
                "Plugin": {
                    "title": "Plugin",
                    "properties": {"id": {"description": "记录标识"}},
                },
            },
        },
    }
    localized = LocaleHelper.localize_openapi(schema, locale="vi-VN")
    operation = localized["paths"]["/api/v1/plugin/"]["get"]
    assert operation["summary"] == "Mọi plugin"
    assert localized["info"]["description"] == "Mọi plugin"
    assert localized["tags"][0] == {"name": "plugin", "description": "Mọi plugin"}
    # 开发者合同与输入文档不被本地化或修改。
    assert operation["parameters"][0]["description"] == "插件范围"
    assert operation["responses"]["200"]["description"] == "成功"
    assert localized["components"]["schemas"]["Plugin"]["properties"]["id"][
        "description"
    ] == "记录标识"
    assert schema["paths"]["/api/v1/plugin/"]["get"]["summary"] == "所有插件"
    assert LocaleHelper.localize_openapi(schema, locale="zh-CN") is schema
    # 未收录摘要回退原文。
    assert LocaleHelper.translate_openapi_text("未收录摘要", locale="vi-VN") == "未收录摘要"


def test_openapi_summary_catalog_coverage():
    """
    app/api 的每个操作 summary 都应在 en-US 与 vi-VN 的
    openapi 段有译文，且译文不残留中文。
    """
    summaries = set()
    for path in Path("app/api").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if (
                    keyword.arg == "summary"
                    and isinstance(keyword.value, ast.Constant)
                    and isinstance(keyword.value.value, str)
                ):
                    summaries.add(keyword.value.value)
    assert len(summaries) >= 500
    for locale in ("en-US", "vi-VN"):
        catalog = json.loads(
            Path(f"app/locales/{locale}.json").read_text(encoding="utf-8")
        )
        table = catalog["openapi"]
        assert summaries <= set(table), locale
        assert not any(_has_chinese(table[item]) for item in summaries), locale


def test_module_catalog_i18n_coverage():
    """
    每个内置模块在 en-US、vi-VN、zh-TW 都应有 name 与
    description 译文，支撑 name_i18n/description_i18n 不回退中文。
    """
    module_ids = []
    for path in Path("app/modules").glob("*/capability.toml"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("id = "):
                module_ids.append(line.split('"')[1])
    assert len(module_ids) >= 40
    for locale in ("en-US", "vi-VN", "zh-TW"):
        catalog = json.loads(
            Path(f"app/locales/{locale}.json").read_text(encoding="utf-8")
        )
        modules = catalog["system"]["modules"]
        for module_id in module_ids:
            assert modules[module_id]["name"], (locale, module_id)
            assert modules[module_id]["description"], (locale, module_id)


def test_message_history_i18n_fields(tmp_path, monkeypatch):
    """
    已发送通知在展示时补 title_i18n/text_i18n（插件译文优先），
    接收消息与原字段不翻译。
    """
    from app.api.endpoints import message as message_endpoint
    from app.runtime.extensions.plugin import i18n as plugin_i18n

    plugin_dir = tmp_path / "demoplugin"
    plugin_dir.mkdir()
    (plugin_dir / "i18n.json").write_text(json.dumps({
        "vi-VN": {"任务完成": "Tác vụ xong", "共 {total} 项": "Tổng {total} mục"},
    }, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(plugin_i18n, "_DEFAULT_PLUGINS_ROOT", tmp_path)

    token = LocaleHelper.set_current_locale("vi-VN")
    try:
        items = message_endpoint._history_items([
            {
                "id": 1, "source": "DemoPlugin", "action": 1,
                "title": "任务完成", "text": "共 5 项",
            },
            {
                "id": 2, "source": "user", "action": 0,
                "title": "任务完成", "text": "共 5 项",
            },
        ])
    finally:
        LocaleHelper.reset_current_locale(token)
    assert items[0].title == "任务完成"
    assert items[0].title_i18n == "Tác vụ xong"
    assert items[0].text_i18n == "Tổng 5 mục"
    assert items[1].title_i18n is None
    assert items[1].text_i18n is None


def test_background_locale_falls_back_to_system_locale(monkeypatch):
    """
    无请求上下文（后台通知）时当前语言应回退 SYSTEM_LOCALE 设置，
    请求上下文显式设置时仍以请求语言为准，非法设置回退简体中文。
    """
    from app.runtime import settings as runtime_settings

    monkeypatch.setattr(
        runtime_settings, "_provider",
        lambda key: "vi-VN" if key == "SYSTEM_LOCALE" else None,
    )
    assert LocaleHelper.get_system_locale() == "vi-VN"
    assert LocaleHelper.get_current_locale() == "vi-VN"
    # 后台通知默认模板按系统语言取译文。
    assert LocaleHelper.notification_template("organizeSuccess", "title")
    token = LocaleHelper.set_current_locale("en-US")
    try:
        assert LocaleHelper.get_current_locale() == "en-US"
    finally:
        LocaleHelper.reset_current_locale(token)
    assert LocaleHelper.get_current_locale() == "vi-VN"
    monkeypatch.setattr(
        runtime_settings, "_provider",
        lambda key: "xx-YY" if key == "SYSTEM_LOCALE" else None,
    )
    assert LocaleHelper.get_system_locale() == "zh-CN"


def test_translate_plugin_fields_keeps_original_and_adds_i18n(tmp_path, monkeypatch):
    """
    插件展示字段翻译应保留原字段、译文写入并行 *_i18n 字段。
    """
    from app.api.endpoints.plugin import _translate_plugin_fields
    from app.runtime.extensions.plugin import i18n as plugin_i18n

    plugin_dir = tmp_path / "demoplugin"
    plugin_dir.mkdir()
    (plugin_dir / "i18n.json").write_text(
        json.dumps({"vi-VN": {"演示插件": "Plugin demo"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    monkeypatch.setattr(plugin_i18n, "_DEFAULT_PLUGINS_ROOT", tmp_path)
    token = LocaleHelper.set_current_locale("vi-VN")
    try:
        item = _translate_plugin_fields(
            {"plugin_name": "演示插件", "id": "DemoPlugin"},
            "DemoPlugin",
            ("plugin_name",),
        )
    finally:
        LocaleHelper.reset_current_locale(token)
    assert item["plugin_name"] == "演示插件"
    assert item["plugin_name_i18n"] == "Plugin demo"
