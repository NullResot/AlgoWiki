import logging
import ipaddress
import socket
import urllib.error
import urllib.request
from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.contrib.sessions.models import Session
from django.utils import timezone
from rest_framework.authtoken.models import Token

from .models import LoginAttempt, PasswordHistory, SecurityAuditLog

security_logger = logging.getLogger("algowiki.security")


def revoke_user_credentials(user) -> None:
    """Revoke both API tokens and live Django sessions for one user."""
    if not user or not getattr(user, "pk", None):
        return
    Token.objects.filter(user=user).delete()
    session_ids = []
    for session in Session.objects.filter(expire_date__gte=timezone.now()).iterator():
        try:
            auth_user_id = session.get_decoded().get("_auth_user_id")
        except Exception:
            continue
        if str(auth_user_id or "") == str(user.pk):
            session_ids.append(session.pk)
    if session_ids:
        Session.objects.filter(pk__in=session_ids).delete()


def get_security_value(key: str, default):
    values = getattr(settings, "AUTH_SECURITY", {}) or {}
    return values.get(key, default)


def get_client_ip(request):
    if not request:
        return None
    candidate = str(request.META.get("REMOTE_ADDR", "") or "").strip()
    if getattr(settings, "TRUST_X_FORWARDED_FOR", False):
        forwarded = str(request.META.get("HTTP_X_FORWARDED_FOR", "") or "")
        # The bundled Nginx config overwrites this header with one normalized
        # address.  Reject unexpected chains instead of choosing a caller value.
        if forwarded and "," not in forwarded:
            candidate = forwarded.strip()
    try:
        return str(ipaddress.ip_address(candidate)) if candidate else None
    except ValueError:
        return None


def neutralize_csv_cell(value):
    if not isinstance(value, str):
        return value
    probe = value.lstrip(" \t\r\n")
    if value.startswith(("\t", "\r", "\n")) or (
        probe and probe[0] in {"=", "+", "-", "@"}
    ):
        return f"'{value}"
    return value


def write_safe_csv_row(writer, values) -> None:
    writer.writerow([neutralize_csv_cell(value) for value in values])


def _build_attempt_key(username: str, ip_address: str | None):
    identity = (username or "").strip().lower() or "<empty>"
    ip = (ip_address or "").strip().lower() or "-"
    return f"{identity}|{ip}", identity


def check_login_locked(username: str, ip_address: str | None):
    key, _ = _build_attempt_key(username, ip_address)
    attempt = LoginAttempt.objects.filter(key=key).first()
    if not attempt:
        return False, 0

    now = timezone.now()
    if attempt.locked_until and attempt.locked_until > now:
        wait_seconds = int((attempt.locked_until - now).total_seconds())
        return True, max(wait_seconds, 1)

    if attempt.locked_until and attempt.locked_until <= now:
        attempt.locked_until = None
        attempt.failure_count = 0
        attempt.save(update_fields=["locked_until", "failure_count", "updated_at"])

    return False, 0


def register_login_failure(username: str, ip_address: str | None):
    key, username_ci = _build_attempt_key(username, ip_address)
    now = timezone.now()
    max_failures = int(get_security_value("LOGIN_MAX_FAILURES", 5))
    failure_window_minutes = int(get_security_value("LOGIN_FAILURE_WINDOW_MINUTES", 15))
    lock_minutes = int(get_security_value("LOGIN_LOCK_MINUTES", 15))
    window_start = now - timedelta(minutes=max(1, failure_window_minutes))

    attempt, _ = LoginAttempt.objects.get_or_create(
        key=key,
        defaults={
            "username_ci": username_ci[:150],
            "ip_address": ip_address,
            "failure_count": 0,
        },
    )

    if attempt.last_failed_at is None or attempt.last_failed_at < window_start:
        attempt.failure_count = 0

    attempt.failure_count += 1
    attempt.username_ci = username_ci[:150]
    attempt.ip_address = ip_address
    attempt.last_failed_at = now

    if attempt.failure_count >= max(1, max_failures):
        attempt.locked_until = now + timedelta(minutes=max(1, lock_minutes))
    else:
        attempt.locked_until = None

    attempt.save(
        update_fields=[
            "username_ci",
            "ip_address",
            "failure_count",
            "last_failed_at",
            "locked_until",
            "updated_at",
        ]
    )

    return attempt


def clear_login_failures(username: str, ip_address: str | None):
    key, _ = _build_attempt_key(username, ip_address)
    LoginAttempt.objects.filter(key=key).delete()


def record_security_event(
    *,
    event_type: str,
    request=None,
    user=None,
    username: str = "",
    success: bool = True,
    detail: str = "",
    metadata=None,
):
    actor = user if user and getattr(user, "is_authenticated", False) else None
    resolved_username = (username or "").strip()
    if not resolved_username and actor is not None:
        resolved_username = actor.username

    user_agent = ""
    if request:
        user_agent = (request.META.get("HTTP_USER_AGENT", "") or "").strip()[:255]

    event = SecurityAuditLog.objects.create(
        event_type=event_type,
        user=actor,
        username=resolved_username[:150],
        ip_address=get_client_ip(request),
        user_agent=user_agent,
        success=bool(success),
        detail=(detail or "").strip()[:255],
        metadata=metadata or {},
    )
    log_method = security_logger.info if success else security_logger.warning
    log_method(
        "Security event id=%s type=%s success=%s",
        event.pk,
        event.event_type,
        event.success,
    )


def is_password_reused(user, raw_password: str):
    if not user or not raw_password:
        return False

    history_limit = int(get_security_value("PASSWORD_HISTORY_COUNT", 5))
    history_limit = max(history_limit, 1)
    if user.password and check_password(raw_password, user.password):
        return True

    historical_hashes = (
        PasswordHistory.objects.filter(user=user)
        .order_by("-created_at")
        .values_list("password_hash", flat=True)[:history_limit]
    )
    for password_hash in historical_hashes:
        if password_hash and check_password(raw_password, password_hash):
            return True
    return False


def record_password_history(user):
    if not user or not user.password:
        return

    latest = PasswordHistory.objects.filter(user=user).order_by("-created_at").first()
    if latest and latest.password_hash == user.password:
        return

    PasswordHistory.objects.create(user=user, password_hash=user.password)

    history_limit = int(get_security_value("PASSWORD_HISTORY_COUNT", 5))
    history_limit = max(history_limit, 1)
    stale_ids = list(
        PasswordHistory.objects.filter(user=user)
        .order_by("-created_at")
        .values_list("id", flat=True)[history_limit:]
    )
    if stale_ids:
        PasswordHistory.objects.filter(id__in=stale_ids).delete()


MAX_AI_PROVIDER_RESPONSE_BYTES = 2 * 1024 * 1024
_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")


class OutboundAIRequestError(ValueError):
    def __init__(self, message: str, *, status_code: int = 400, is_dns_error: bool = False):
        super().__init__(message)
        self.public_detail = message
        self.status_code = status_code
        self.is_dns_error = is_dns_error


def get_url_origin(url: str) -> tuple[str, str, int | None]:
    parsed = urlparse(str(url or "").strip())
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    try:
        port = parsed.port
    except ValueError:
        port = None
    if port is None:
        if scheme == "https":
            port = 443
        elif scheme == "http":
            port = 80
    return scheme, host, port


def _is_forbidden_outbound_ip(ip_obj) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    ):
        return True
    if isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in _CGNAT_NETWORK:
        return True
    return False


def validate_outbound_ai_base_url(url: str) -> str:
    value = str(url or "").strip()
    if not value:
        raise OutboundAIRequestError("Base URL is required.")
    if "\\" in value or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise OutboundAIRequestError("AI provider base_url contains invalid characters.")

    parsed = urlparse(value)
    scheme = (parsed.scheme or "").lower()
    if scheme != "https":
        raise OutboundAIRequestError("AI provider base_url must use https://.")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise OutboundAIRequestError("AI provider base_url must not contain credentials.")
    if parsed.query or parsed.fragment:
        raise OutboundAIRequestError("AI provider base_url must not contain query parameters or fragments.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise OutboundAIRequestError("AI provider base_url must include a valid host.")
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(
        (".localhost", ".local")
    ):
        raise OutboundAIRequestError("AI provider base_url cannot target local hostnames.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise OutboundAIRequestError("AI provider base_url contains an invalid port.") from exc
    if port is not None and not (1 <= port <= 65535):
        raise OutboundAIRequestError("AI provider base_url contains an invalid port.")

    try:
        ip_literal = ipaddress.ip_address(hostname)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_forbidden_outbound_ip(ip_literal):
            raise OutboundAIRequestError(
                "AI provider base_url cannot target private, loopback, link-local, or reserved IP addresses."
            )
    else:
        try:
            addr_info = socket.getaddrinfo(
                hostname,
                port or 443,
                type=socket.SOCK_STREAM,
            )
        except (socket.gaierror, OSError) as exc:
            raise OutboundAIRequestError(
                "AI provider hostname could not be resolved.",
                status_code=502,
                is_dns_error=True,
            ) from exc

        resolved_ips = []
        for entry in addr_info:
            sockaddr = entry[4]
            if not sockaddr:
                continue
            raw_ip = str(sockaddr[0]).split("%", 1)[0]
            try:
                resolved_ips.append(ipaddress.ip_address(raw_ip))
            except ValueError:
                continue
        if not resolved_ips:
            raise OutboundAIRequestError(
                "AI provider hostname could not be resolved.",
                status_code=502,
                is_dns_error=True,
            )
        for ip_obj in resolved_ips:
            if _is_forbidden_outbound_ip(ip_obj):
                raise OutboundAIRequestError(
                    "AI provider base_url resolves to a forbidden private, loopback, link-local, or reserved IP address."
                )

    return value.rstrip("/")


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def _reject_redirect(self, req, fp, code, msg, headers):
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            f"Redirects are not allowed for outbound AI requests (HTTP {code}).",
            headers,
            fp,
        )

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return self._reject_redirect(req, fp, code, msg, headers)

    def http_error_301(self, req, fp, code, msg, headers):
        return self._reject_redirect(req, fp, code, msg, headers)

    def http_error_302(self, req, fp, code, msg, headers):
        return self._reject_redirect(req, fp, code, msg, headers)

    def http_error_303(self, req, fp, code, msg, headers):
        return self._reject_redirect(req, fp, code, msg, headers)

    def http_error_307(self, req, fp, code, msg, headers):
        return self._reject_redirect(req, fp, code, msg, headers)

    def http_error_308(self, req, fp, code, msg, headers):
        return self._reject_redirect(req, fp, code, msg, headers)


def build_no_redirect_opener():
    return urllib.request.build_opener(NoRedirectHandler())
