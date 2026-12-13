from __future__ import annotations

import json

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from ..throttles import McpRateThrottle
from .protocol import (
    DEFAULT_PROTOCOL_VERSION,
    PARSE_ERROR,
    SUPPORTED_PROTOCOL_VERSIONS,
    handle_mcp_payload,
    jsonrpc_error,
)
from .tools import McpContext

MCP_MAX_BODY_BYTES = 64 * 1024


def _resolve_public_base_url(request) -> str:
    configured = str(getattr(settings, "PUBLIC_SITE_URL", "") or "").strip().rstrip("/")
    if configured:
        return configured
    try:
        return request.build_absolute_uri("/").rstrip("/")
    except Exception:
        return ""


def _accepts_json(request) -> bool:
    accept = str(request.headers.get("Accept", "") or "").strip().lower()
    if not accept:
        return True
    tokens = [part.split(";", 1)[0].strip() for part in accept.split(",")]
    return any(token in {"application/json", "application/*", "*/*"} for token in tokens)


class McpEndpointView(APIView):
    """Stateless Streamable HTTP MCP endpoint for public read-only AlgoWiki tools.

    - Strictly public read-only (`authentication_classes = []`, `AllowAny`) so no
      browser session/CSRF or privileged visibility can ever leak drafts or private data.
    - Stateless JSON responses only (`GET` and `DELETE` return 405 Method Not Allowed)
      so sync Gunicorn workers are never pinned by long-lived SSE connections.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [McpRateThrottle]
    renderer_classes = [JSONRenderer]
    http_method_names = ["post", "get", "delete", "options"]

    def perform_content_negotiation(self, request, force=False):
        # Always allow request dispatch so GET with Accept: text/event-stream
        # returns spec-compliant 405 Method Not Allowed instead of DRF 406.
        return (self.renderer_classes[0](), "application/json")

    def _build_json_response(
        self,
        payload,
        *,
        status_code: int = 200,
        protocol_version: str = DEFAULT_PROTOCOL_VERSION,
    ) -> JsonResponse:
        response = JsonResponse(
            payload,
            status=status_code,
            safe=isinstance(payload, dict),
            json_dumps_params={"ensure_ascii": False},
        )
        response["Cache-Control"] = "no-store"
        response["MCP-Protocol-Version"] = protocol_version
        return response

    def post(self, request, *args, **kwargs):
        if not _accepts_json(request):
            return self._build_json_response(
                {
                    "detail": "Client Accept header must allow application/json.",
                },
                status_code=406,
            )

        content_type = str(request.content_type or "").split(";", 1)[0].strip().lower()
        if content_type and content_type != "application/json":
            return self._build_json_response(
                {
                    "detail": "Content-Type must be application/json.",
                },
                status_code=415,
            )

        header_version = str(request.headers.get("MCP-Protocol-Version", "") or "").strip()
        if header_version and header_version not in SUPPORTED_PROTOCOL_VERSIONS:
            return self._build_json_response(
                {
                    "detail": (
                        f"Unsupported MCP-Protocol-Version '{header_version}'. "
                        f"Supported versions: {', '.join(SUPPORTED_PROTOCOL_VERSIONS)}."
                    ),
                    "supported_versions": list(SUPPORTED_PROTOCOL_VERSIONS),
                },
                status_code=400,
            )

        raw_body = request.body or b""
        if len(raw_body) > MCP_MAX_BODY_BYTES:
            return self._build_json_response(
                {
                    "detail": f"MCP request body exceeds maximum size of {MCP_MAX_BODY_BYTES} bytes.",
                },
                status_code=413,
            )

        if not raw_body.strip():
            return self._build_json_response(
                jsonrpc_error(None, PARSE_ERROR, "Empty JSON-RPC request body."),
                status_code=400,
            )

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._build_json_response(
                jsonrpc_error(None, PARSE_ERROR, "Invalid UTF-8 JSON payload."),
                status_code=400,
            )

        context = McpContext(base_url=_resolve_public_base_url(request))
        response_payload, status_code, negotiated_version = handle_mcp_payload(
            payload,
            context=context,
            header_protocol_version=header_version or None,
        )

        if response_payload is None:
            response = HttpResponse(status=status_code)
            response["Cache-Control"] = "no-store"
            response["MCP-Protocol-Version"] = negotiated_version
            return response

        return self._build_json_response(
            response_payload,
            status_code=status_code,
            protocol_version=negotiated_version,
        )

    def get(self, request, *args, **kwargs):
        response = self._build_json_response(
            {
                "detail": (
                    "AlgoWiki MCP endpoint is stateless and does not open SSE streams. "
                    "Send JSON-RPC 2.0 requests via HTTP POST."
                ),
            },
            status_code=405,
        )
        response["Allow"] = "POST, OPTIONS"
        return response

    def delete(self, request, *args, **kwargs):
        response = self._build_json_response(
            {
                "detail": "AlgoWiki MCP endpoint is stateless and does not use sessions.",
            },
            status_code=405,
        )
        response["Allow"] = "POST, OPTIONS"
        return response

    def options(self, request, *args, **kwargs):
        response = HttpResponse(status=204)
        response["Allow"] = "POST, OPTIONS"
        response["Cache-Control"] = "no-store"
        response["MCP-Protocol-Version"] = DEFAULT_PROTOCOL_VERSION
        return response
