from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from .security import get_client_ip


class TrustedClientIpThrottleMixin:
    def get_ident(self, request):
        client_ip = get_client_ip(request)
        if client_ip:
            return client_ip
        return str(request.META.get("REMOTE_ADDR", "") or "").strip() or "unknown"


class TrustedAnonRateThrottle(TrustedClientIpThrottleMixin, AnonRateThrottle):
    pass


class TrustedUserRateThrottle(TrustedClientIpThrottleMixin, UserRateThrottle):
    pass


class LoginRateThrottle(TrustedAnonRateThrottle):
    scope = "login"


class RegisterRateThrottle(TrustedAnonRateThrottle):
    scope = "register"


class RegisterVerifyRateThrottle(TrustedAnonRateThrottle):
    scope = "register_verify"


class PasswordResetRequestRateThrottle(TrustedAnonRateThrottle):
    scope = "password_reset_request"


class PasswordResetConfirmRateThrottle(TrustedAnonRateThrottle):
    scope = "password_reset_confirm"


class PasswordChangeRateThrottle(TrustedUserRateThrottle):
    scope = "password_change"


class PasswordChangeRequestRateThrottle(TrustedUserRateThrottle):
    scope = "password_change_request"


class PasswordChangeConfirmRateThrottle(TrustedUserRateThrottle):
    scope = "password_change_confirm"


class ProfileUpdateRateThrottle(TrustedUserRateThrottle):
    scope = "profile_update"


class EmailChangeRequestRateThrottle(TrustedUserRateThrottle):
    scope = "email_change_request"


class EmailChangeConfirmRateThrottle(TrustedUserRateThrottle):
    scope = "email_change_confirm"


class ContentCreateRateThrottle(TrustedUserRateThrottle):
    scope = "content_create"


class CommunityReactionRateThrottle(TrustedUserRateThrottle):
    scope = "community_reaction"


class PracticeProgressRateThrottle(TrustedUserRateThrottle):
    scope = "practice_progress"


class SurveyOpenRateThrottle(TrustedUserRateThrottle):
    scope = "survey_open"


class SurveyAutosaveRateThrottle(TrustedUserRateThrottle):
    scope = "survey_autosave"


class ContentUpdateRateThrottle(TrustedUserRateThrottle):
    scope = "content_update"


class ContentDeleteRateThrottle(TrustedUserRateThrottle):
    scope = "content_delete"


class AssistantAnonRateThrottle(TrustedAnonRateThrottle):
    scope = "assistant_anon"


class AssistantUserRateThrottle(TrustedUserRateThrottle):
    scope = "assistant_user"


class GlobalSearchAnonRateThrottle(TrustedAnonRateThrottle):
    scope = "global_search_anon"


class GlobalSearchUserRateThrottle(TrustedUserRateThrottle):
    scope = "global_search_user"


class PulseCodeforcesRateThrottle(TrustedUserRateThrottle):
    scope = "pulse_codeforces"


class RealNameCallbackRateThrottle(TrustedAnonRateThrottle):
    scope = "real_name_callback"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class McpRateThrottle(TrustedAnonRateThrottle):
    scope = "mcp"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }
