from __future__ import annotations

import json
import logging
from typing import Any

from .tools import (
    UNKNOWN_TOOL,
    McpContext,
    ToolErrorResult,
    call_tool,
    list_tool_definitions,
)

LOGGER = logging.getLogger("algowiki.api")

LATEST_PROTOCOL_VERSION = "2026-07-28"
SUPPORTED_PROTOCOL_VERSIONS: tuple[str, ...] = (
    "2026-07-28",
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)
DEFAULT_PROTOCOL_VERSION = "2025-06-18"
MAX_BATCH_SIZE = 10

JSONRPC_VERSION = "2.0"
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
UNSUPPORTED_PROTOCOL_VERSION = -32022

META_PROTOCOL_VERSION_KEY = "io.modelcontextprotocol/protocolVersion"
META_SERVER_INFO_KEY = "io.modelcontextprotocol/serverInfo"
DISCOVER_TTL_MS = 3600000

SERVER_INFO = {
    "name": "algowiki-mcp",
    "title": "AlgoWiki Public Knowledge MCP Server",
    "version": "1.0.0",
}

SERVER_INSTRUCTIONS = (
    "AlgoWiki MCP Server 可查询公开的竞赛知识和赛事资料。所有工具均为只读。\n"
    "1. Wiki 文章：先用 list_wiki_categories / list_articles 筛选定位，再调用 get_article 按需获取完整 Markdown 正文。\n"
    "2. 竞赛技巧：可先用 list_trick_terms 查标准算法词条，再用 list_tricks 筛选或用 get_random_tricks 随机浏览技巧。\n"
    "3. 历年赛事资料可使用 list_practice_links 按年份、ICPC/CCPC 系列、赛段或关键词筛选。\n"
    "4. 线下赛事时刻表与公告：使用 list_upcoming_competition_schedules 获取未结束的线下锦标赛；"
    "使用 list_competition_notices / get_competition_notice 查赛事公告全文。\n"
    "5. 全站检索：不确定内容位置时，优先调用 search_algowiki 一次性跨板块检索。"
)


def jsonrpc_result(msg_id: str | int | None, result: dict[str, Any]) -> dict[str, Any]:
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": msg_id,
        "result": result,
    }


def jsonrpc_error(
    msg_id: str | int | None,
    code: int,
    message: str,
    *,
    data: Any = None,
) -> dict[str, Any]:
    error_obj: dict[str, Any] = {
        "code": code,
        "message": message,
    }
    if data is not None:
        error_obj["data"] = data
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": msg_id,
        "error": error_obj,
    }


def _is_valid_id(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, bool):
        return False
    return isinstance(value, (str, int))


def negotiate_protocol_version(
    requested: str | None,
    *,
    default: str = DEFAULT_PROTOCOL_VERSION,
) -> str:
    if isinstance(requested, str) and requested.strip() in SUPPORTED_PROTOCOL_VERSIONS:
        return requested.strip()
    return default


def _handle_single_message(
    message: Any,
    *,
    context: McpContext,
    header_protocol_version: str | None,
) -> tuple[dict[str, Any] | None, int, str]:
    """Process one JSON-RPC 2.0 message across modern (2026-07-28) and legacy MCP revisions.

    Returns (response_payload_or_none, http_status, response_protocol_version).
    """
    effective_version = negotiate_protocol_version(header_protocol_version)

    if not isinstance(message, dict):
        return (
            jsonrpc_error(None, INVALID_REQUEST, "JSON-RPC message must be an object."),
            400,
            effective_version,
        )

    is_notification = "id" not in message
    msg_id = message.get("id")
    if not is_notification and not _is_valid_id(msg_id):
        return (
            jsonrpc_error(None, INVALID_REQUEST, "Invalid JSON-RPC 'id' field."),
            400,
            effective_version,
        )

    if message.get("jsonrpc") != JSONRPC_VERSION:
        return (
            jsonrpc_error(
                None if is_notification else msg_id,
                INVALID_REQUEST,
                "Invalid 'jsonrpc' version; expected '2.0'.",
            ),
            400,
            effective_version,
        )

    method = message.get("method")
    if not isinstance(method, str) or not method.strip():
        return (
            jsonrpc_error(
                None if is_notification else msg_id,
                INVALID_REQUEST,
                "Missing or invalid JSON-RPC 'method'.",
            ),
            400,
            effective_version,
        )
    method = method.strip()

    params = message.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        if is_notification:
            return None, 202, effective_version
        return (
            jsonrpc_error(msg_id, INVALID_PARAMS, "JSON-RPC 'params' must be an object."),
            200,
            effective_version,
        )

    # Validate per-request protocol version in _meta (MCP 2026-07-28 stateless core).
    meta = params.get("_meta")
    meta_version = meta.get(META_PROTOCOL_VERSION_KEY) if isinstance(meta, dict) else None
    if meta_version is not None:
        if (
            not isinstance(meta_version, str)
            or meta_version.strip() not in SUPPORTED_PROTOCOL_VERSIONS
        ):
            if is_notification:
                return None, 202, LATEST_PROTOCOL_VERSION
            return (
                jsonrpc_error(
                    msg_id,
                    UNSUPPORTED_PROTOCOL_VERSION,
                    "Unsupported protocol version",
                    data={
                        "supported": list(SUPPORTED_PROTOCOL_VERSIONS),
                        "requested": meta_version,
                    },
                ),
                200,
                LATEST_PROTOCOL_VERSION,
            )
        effective_version = meta_version.strip()

    # JSON-RPC notifications (no 'id') receive HTTP 202 Accepted with no body.
    if is_notification:
        return None, 202, effective_version

    if method == "server/discover":
        discover_version = (
            effective_version
            if (meta_version is not None or header_protocol_version in SUPPORTED_PROTOCOL_VERSIONS)
            else LATEST_PROTOCOL_VERSION
        )
        return (
            jsonrpc_result(
                msg_id,
                {
                    "resultType": "complete",
                    "supportedVersions": list(SUPPORTED_PROTOCOL_VERSIONS),
                    "capabilities": {
                        "tools": {"listChanged": False},
                    },
                    "instructions": SERVER_INSTRUCTIONS,
                    "ttlMs": DISCOVER_TTL_MS,
                    "cacheScope": "public",
                    "_meta": {
                        META_PROTOCOL_VERSION_KEY: discover_version,
                        META_SERVER_INFO_KEY: SERVER_INFO,
                    },
                },
            ),
            200,
            discover_version,
        )

    if method == "initialize":
        negotiated = negotiate_protocol_version(params.get("protocolVersion"))
        return (
            jsonrpc_result(
                msg_id,
                {
                    "protocolVersion": negotiated,
                    "capabilities": {
                        "tools": {"listChanged": False},
                    },
                    "serverInfo": SERVER_INFO,
                    "instructions": SERVER_INSTRUCTIONS,
                },
            ),
            200,
            negotiated,
        )

    if method == "ping":
        return jsonrpc_result(msg_id, {}), 200, effective_version

    if method == "tools/list":
        return (
            jsonrpc_result(msg_id, {"tools": list_tool_definitions()}),
            200,
            effective_version,
        )

    if method == "tools/call":
        tool_name = params.get("name")
        if not isinstance(tool_name, str) or not tool_name.strip():
            return (
                jsonrpc_error(msg_id, INVALID_PARAMS, "Missing required string param 'name'."),
                200,
                effective_version,
            )
        tool_name = tool_name.strip()

        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        elif not isinstance(arguments, dict):
            return (
                jsonrpc_error(msg_id, INVALID_PARAMS, "Tool 'arguments' must be an object."),
                200,
                effective_version,
            )

        try:
            outcome = call_tool(tool_name, arguments, context=context)
        except Exception:
            LOGGER.exception("Unhandled error while executing MCP tool '%s'", tool_name)
            return (
                jsonrpc_error(
                    msg_id,
                    INTERNAL_ERROR,
                    "Internal server error while executing tool.",
                ),
                200,
                effective_version,
            )

        if outcome is UNKNOWN_TOOL:
            return (
                jsonrpc_error(msg_id, INVALID_PARAMS, f"Unknown tool: {tool_name}"),
                200,
                effective_version,
            )

        if isinstance(outcome, ToolErrorResult):
            return (
                jsonrpc_result(
                    msg_id,
                    {
                        "content": [{"type": "text", "text": outcome.message}],
                        "isError": True,
                    },
                ),
                200,
                effective_version,
            )

        return (
            jsonrpc_result(
                msg_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(outcome, ensure_ascii=False, indent=2),
                        }
                    ],
                    "structuredContent": outcome,
                    "isError": False,
                },
            ),
            200,
            effective_version,
        )

    if method == "resources/list":
        return jsonrpc_result(msg_id, {"resources": []}), 200, effective_version

    if method == "resources/templates/list":
        return (
            jsonrpc_result(msg_id, {"resourceTemplates": []}),
            200,
            effective_version,
        )

    if method == "prompts/list":
        return jsonrpc_result(msg_id, {"prompts": []}), 200, effective_version

    return (
        jsonrpc_error(msg_id, METHOD_NOT_FOUND, f"Method not found: {method}"),
        200,
        effective_version,
    )


def handle_mcp_payload(
    payload: Any,
    *,
    context: McpContext,
    header_protocol_version: str | None = None,
) -> tuple[dict[str, Any] | list[dict[str, Any]] | None, int, str]:
    default_version = negotiate_protocol_version(header_protocol_version)

    if isinstance(payload, list):
        if not payload:
            return (
                jsonrpc_error(None, INVALID_REQUEST, "Empty JSON-RPC batch."),
                400,
                default_version,
            )
        if len(payload) > MAX_BATCH_SIZE:
            return (
                jsonrpc_error(
                    None,
                    INVALID_REQUEST,
                    f"JSON-RPC batch size exceeds maximum of {MAX_BATCH_SIZE}.",
                ),
                400,
                default_version,
            )

        responses: list[dict[str, Any]] = []
        active_version = default_version
        for item in payload:
            resp, _item_status, active_version = _handle_single_message(
                item,
                context=context,
                header_protocol_version=header_protocol_version,
            )
            if resp is not None:
                responses.append(resp)

        if not responses:
            return None, 202, active_version
        return responses, 200, active_version

    return _handle_single_message(
        payload,
        context=context,
        header_protocol_version=header_protocol_version,
    )
