import re
import csv
import difflib
import json
import io
import logging
import math
import os
import secrets
import shutil
import zipfile
from uuid import uuid4
from datetime import date, datetime, time, timedelta
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlencode, urlparse

from django.conf import settings
from django.contrib.auth import logout as django_logout
from django.http import HttpResponse
from django.core.files.storage import FileSystemStorage
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.models import (
    Case,
    Count,
    Exists,
    F,
    IntegerField,
    Max,
    Min,
    OuterRef,
    Prefetch,
    PROTECT,
    Q,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.functions import Coalesce, TruncDate
from django.utils.dateparse import parse_date, parse_datetime
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import generics, mixins, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Announcement,
    AnnouncementRead,
    Answer,
    AIModerationConfig,
    AIModerationRecord,
    AssistantProviderConfig,
    Article,
    ArticleComment,
    ArticleStar,
    CaptchaAuditLog,
    Category,
    CompetitionCalendarEvent,
    CompetitionContributionEvent,
    CompetitionNotice,
    CompetitionPracticeLink,
    CompetitionPracticeLinkProposal,
    CompetitionScheduleEntry,
    CompetitionZoneSection,
    ContributionEvent,
    DeletedContentArchive,
    DocumentPageSection,
    ExtensionPage,
    FriendlyLink,
    GalleryImage,
    GalleryImageFolder,
    HeaderNavigationItem,
    InvitationCode,
    InvitationContributionEvent,
    InvitationRecord,
    IssueTicket,
    Moment,
    MomentAuditLog,
    MomentComment,
    MomentFavorite,
    MomentImage,
    MomentLike,
    MomentReport,
    MomentSettings,
    MomentUserRestriction,
    PhoneVerification,
    Question,
    RealNameVerification,
    RevisionProposal,
    SchoolSurveySchool,
    SchoolSurveySubmission,
    SecurityAuditLog,
    SiteVisitDailyStat,
    TeamMember,
    TrickEntry,
    TrickContributionEvent,
    TrickEntryDownvote,
    TrickEntryLike,
    TrickEntryMastery,
    TrickTerm,
    TrickTermSuggestion,
    WikiContributionEvent,
    UserNotification,
    User,
)
from .permissions import (
    AuthenticatedAndNotBanned,
    AdminOrSuperAdmin,
    SuperAdminOnly,
    can_moderate_category,
)
from .security import (
    record_password_history,
    record_security_event,
    revoke_user_credentials,
    write_safe_csv_row,
)
from .trick_terms import FIXED_TRICK_TERM_DEFINITIONS, FIXED_TRICK_TERM_SLUGS
from .throttles import (
    AssistantAnonRateThrottle,
    AssistantUserRateThrottle,
    ContentCreateRateThrottle,
    CommunityReactionRateThrottle,
    SurveyAutosaveRateThrottle,
    SurveyOpenRateThrottle,
    ContentDeleteRateThrottle,
    ContentUpdateRateThrottle,
    EmailChangeConfirmRateThrottle,
    EmailChangeRequestRateThrottle,
    GlobalSearchAnonRateThrottle,
    GlobalSearchUserRateThrottle,
    LoginRateThrottle,
    PasswordChangeConfirmRateThrottle,
    PasswordChangeRequestRateThrottle,
    PasswordResetConfirmRateThrottle,
    PasswordResetRequestRateThrottle,
    ProfileUpdateRateThrottle,
    RealNameCallbackRateThrottle,
    RegisterRateThrottle,
    RegisterVerifyRateThrottle,
)
from .serializers import (
    AnnouncementSerializer,
    AccountCancellationSerializer,
    AnswerSerializer,
    ArticleCommentSerializer,
    ArticleDetailSerializer,
    ArticleSerializer,
    CategorySerializer,
    CompetitionCalendarEventSerializer,
    CompetitionNoticeOutlineSerializer,
    CompetitionNoticeSerializer,
    CompetitionPracticeLinkProposalSerializer,
    CompetitionPracticeLinkSerializer,
    CompetitionPracticeReaderSerializer,
    CompetitionPracticeReviewSerializer,
    practice_review_version,
    practice_contributors,
    trick_contributors,
    CompetitionScheduleEntrySerializer,
    CompetitionZoneSectionSerializer,
    ContributionEventSerializer,
    DeletedContentArchiveSerializer,
    DocumentPageSectionSerializer,
    PasswordChangeCodeSerializer,
    EmailChangeCodeSerializer,
    EmailChangeSerializer,
    ExtensionPageSerializer,
    FriendlyLinkSerializer,
    GalleryImageFolderSerializer,
    GalleryImageSerializer,
    GalleryImageUploadSerializer,
    HeaderNavigationItemSerializer,
    ImageUploadSerializer,
    IssueTicketSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PasswordResetCodeSerializer,
    PasswordResetSerializer,
    QuestionSerializer,
    RegisterPhoneCodeSerializer,
    RegisterSerializer,
    RevisionProposalSerializer,
    TrickEntrySerializer,
    TrickContributionEventSerializer,
    SelfSecurityAuditLogSerializer,
    SecurityAuditLogSerializer,
    TeamMemberSerializer,
    TeamMemberUpsertSerializer,
    UserNotificationSerializer,
    TrickTermSerializer,
    TrickTermSuggestionSerializer,
    UserAdminSerializer,
    UserProfileSettingsSerializer,
    UserProfileUpdateSerializer,
    UserPublicSerializer,
    AIModerationConfigSerializer,
    AIModerationRecordSerializer,
    MomentAuditLogSerializer,
    MomentCommentSerializer,
    MomentImageSerializer,
    MomentReportSerializer,
    MomentSerializer,
    MomentSettingsSerializer,
    MomentUserRestrictionSerializer,
    PhoneVerificationCheckSerializer,
    PhoneVerificationStartSerializer,
    PhoneVerificationSerializer,
    RealNameCheckSerializer,
    RealNameStartSerializer,
    RealNameVerificationSerializer,
    SchoolSurveySchoolSerializer,
    SchoolSurveySubmissionSerializer,
    AssistantChatRequestSerializer,
    AssistantInteractionLogSerializer,
    AssistantProviderConfigSerializer,
    AssistantPublicConfigSerializer,
    CaptchaAuditLogSerializer,
    ContributionRankUserSerializer,
    InvitationCodeSerializer,
    InvitationContributionEventSerializer,
    InvitationRecordSerializer,
)
from .user_identity import (
    DELETED_USER_DISPLAY_NAME,
    DELETED_USER_PLACEHOLDER_USERNAME,
    get_public_username,
    is_deleted_user_placeholder,
)
from .visibility import (
    filter_articles_visible_to,
    filter_visible_competition_calendar_events,
    public_competition_notices,
    public_competition_schedules,
)
from .practice_display import with_practice_links
from .assistant_guides import site_direction
from .calendar_answers import calendar_answer, calendar_key, calendar_url, time_question
from .glossary import lookup_definition
from .contest_references import contest_catalog, reference_for
from .practice_search import practice_title, split_season
from .search_window import SOURCES as SEARCH_SOURCES, SearchWindow
from .assistant import (
    AssistantProviderError,
    build_training_digest,
    strip_assistant_self_reference,
    build_competition_format_digest,
    build_original_problem_site_digest,
    build_recent_competition_digest,
    build_trick_digest,
    clear_public_corpus_cache,
    create_interaction_log,
    expand_daily_budget_reservation,
    get_active_assistant_config,
    get_public_assistant_payload,
    invoke_assistant_completion,
    reconcile_daily_budget,
    reserve_daily_budget,
    search_public_corpus,
)
from .ai_moderation import (
    AIModerationProviderError,
    apply_ai_moderation_to_pending,
    invoke_ai_moderation_completion,
)
from .image_security import (
    ImageUploadRateLimitError,
    ImageUploadValidationError,
    build_webp_thumbnail,
    enforce_image_upload_rate_limit,
    moderate_image_url,
    normalize_uploaded_image,
    resolve_moderation_status,
)
from .invitations import (
    activate_invitation_for_user,
    get_or_create_invitation_code,
    rollback_invitation_for_user,
    rollback_invitation_record,
)
from .real_name_providers import (
    RealNameProviderError,
    start_aliyun_real_name_verification,
    sync_aliyun_real_name_verification,
)
from .phone_verification_providers import (
    PhoneVerificationProviderError,
    check_aliyun_phone_verification,
    load_phone_ticket_from_token,
    start_aliyun_phone_verification,
)
from .captcha import (
    CaptchaService,
    captcha_target,
    extract_email_target,
    extract_captcha_payload,
    extract_phone_target,
    extract_school_survey_target,
    get_public_captcha_config,
    strip_captcha_payload,
)
from .merge import build_snapshot, merge_article_revision, snapshot_article

api_logger = logging.getLogger("algowiki.api")


def is_manager(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and not user.is_banned
        and user.role in {User.Role.ADMIN, User.Role.SUPERADMIN}
    )


def verified_business_data(request, *, scene: str, target=None):
    CaptchaService().verify_or_raise(
        request=request,
        captcha=extract_captcha_payload(request.data),
        scene=scene,
        target=target,
    )
    return strip_captcha_payload(request.data)


QA_MODULE_DISABLED_DETAIL = "问答功能暂未开放。"


def is_qa_module_enabled() -> bool:
    return bool(getattr(settings, "QA_MODULE_ENABLED", False))


QA_CONTRIBUTION_EVENT_TYPES = {
    ContributionEvent.EventType.QUESTION,
    ContributionEvent.EventType.ANSWER,
}
QA_CONTRIBUTION_TARGET_TYPES = {"Question", "Answer"}


def exclude_qa_module_events(queryset):
    if is_qa_module_enabled():
        return queryset
    return queryset.exclude(event_type__in=QA_CONTRIBUTION_EVENT_TYPES).exclude(
        target_type__in=QA_CONTRIBUTION_TARGET_TYPES
    )


def build_fixed_trick_term_order_expression():
    return Case(
        *[
            When(slug=item["slug"], then=Value(index))
            for index, item in enumerate(FIXED_TRICK_TERM_DEFINITIONS)
        ],
        default=Value(len(FIXED_TRICK_TERM_DEFINITIONS)),
        output_field=IntegerField(),
    )


def build_question_auto_close_at(base_time=None):
    return (base_time or timezone.now()) + Question.AUTO_CLOSE_AFTER


def sync_question_auto_close_state(question, reference_time=None):
    if not question:
        return False
    return question.maybe_auto_close(reference_time=reference_time)


def sync_question_auto_close_states(queryset, reference_time=None):
    now = reference_time or timezone.now()
    due_ids = list(
        queryset.filter(
            status=Question.Status.OPEN,
            auto_close_at__isnull=False,
            auto_close_at__lte=now,
        ).values_list("id", flat=True)
    )
    if not due_ids:
        return []
    Question.objects.filter(id__in=due_ids).update(
        status=Question.Status.CLOSED,
        auto_close_at=None,
        updated_at=now,
    )
    return due_ids


def can_manage_competition(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and not user.is_banned
        and user.role in {User.Role.SCHOOL, User.Role.ADMIN, User.Role.SUPERADMIN}
    )


def log_event(user, event_type: str, target, payload=None):
    if not user or not user.is_authenticated:
        return
    ContributionEvent.objects.create(
        user=user,
        event_type=event_type,
        target_type=target.__class__.__name__,
        target_id=target.pk,
        payload=payload or {},
    )


TRICK_LIKE_MIN_SCORE = 10
TRICK_DOWNVOTE_MIN_SCORE = 10
TRICK_DELETE_REVIEW_THRESHOLD = 5
TRICK_APPROVAL_SCORE_DELTA = 10
TRICK_LIKE_RECEIVED_DELTA = 1
TRICK_DOWNVOTE_CAST_DELTA = -1
TRICK_DOWNVOTE_RECEIVED_DELTA = -2
TRICK_DELETE_REVIEW_REWARD_DELTA = 2
WIKI_LINES_PER_SCORE = 10
WIKI_MIN_REVISION_SCORE = 1
COMPETITION_SCHEDULE_SCORE_DELTA = 1
COMPETITION_NOTICE_SCORE_DELTA = 5
COMPETITION_PRACTICE_LINK_SCORE_DELTA = 2


def get_trick_contribution_score(user) -> int:
    if not user or not getattr(user, "pk", None):
        return 0
    return int(getattr(user, "trick_contribution_score", 0) or 0)


def apply_trick_contribution_delta(
    *,
    user,
    delta: int,
    action_type: str,
    trick_entry=None,
    actor=None,
    event_key: str = "",
    is_rollback: bool = False,
    metadata=None,
    minimum_balance_before: int | None = None,
):
    if not user or not getattr(user, "pk", None) or int(delta or 0) == 0:
        return None, False

    metadata = metadata if isinstance(metadata, dict) else {}

    with transaction.atomic():
        if event_key:
            existing = TrickContributionEvent.objects.filter(event_key=event_key).first()
            if existing is not None:
                return existing, False

        locked_user = User.objects.select_for_update().get(pk=user.pk)
        if (
            minimum_balance_before is not None
            and int(getattr(locked_user, "trick_contribution_score", 0) or 0)
            < int(minimum_balance_before)
        ):
            raise ValueError(
                f"贡献值达到 {int(minimum_balance_before)} 后才可点踩。"
            )
        next_balance = int(getattr(locked_user, "trick_contribution_score", 0) or 0) + int(delta)
        locked_user.trick_contribution_score = next_balance
        locked_user.save(update_fields=["trick_contribution_score"])
        user.trick_contribution_score = next_balance

        event = TrickContributionEvent.objects.create(
            user=locked_user,
            actor=actor if actor and getattr(actor, "pk", None) else None,
            trick_entry=trick_entry if trick_entry and getattr(trick_entry, "pk", None) else None,
            trick_title=str(getattr(trick_entry, "title", "") or "")[:220],
            action_type=action_type,
            delta=int(delta),
            balance_after=next_balance,
            is_rollback=bool(is_rollback),
            event_key=str(event_key)[:180] if event_key else None,
            metadata=metadata,
        )
        return event, True


def award_trick_approval_if_needed(entry, *, actor=None):
    if not entry or getattr(entry, "status", "") != TrickEntry.Status.APPROVED:
        return None, False
    return apply_trick_contribution_delta(
        user=entry.author,
        delta=TRICK_APPROVAL_SCORE_DELTA,
        action_type=TrickContributionEvent.ActionType.TRICK_APPROVED,
        trick_entry=entry,
        actor=actor,
        event_key=f"trick-approved:{entry.id}",
        metadata={"trick_id": entry.id},
    )


def rollback_trick_approval_reward_if_needed(entry, *, actor=None):
    if not entry or getattr(entry, "status", "") != TrickEntry.Status.APPROVED:
        return None, False
    if not TrickContributionEvent.objects.filter(
        event_key=f"trick-approved:{entry.id}"
    ).exists():
        return None, False
    return apply_trick_contribution_delta(
        user=entry.author,
        delta=-TRICK_APPROVAL_SCORE_DELTA,
        action_type=TrickContributionEvent.ActionType.TRICK_APPROVAL_ROLLBACK,
        trick_entry=entry,
        actor=actor,
        event_key=f"trick-approved-rollback:{entry.id}",
        is_rollback=True,
        metadata={"trick_id": entry.id},
    )


def _effective_markdown_lines(value: str) -> list[str]:
    return [line.rstrip() for line in str(value or "").splitlines() if line.strip()]


def calculate_wiki_revision_score(base_content: str, proposed_content: str) -> tuple[int, int]:
    base_lines = _effective_markdown_lines(base_content)
    proposed_lines = _effective_markdown_lines(proposed_content)
    changed_lines = 0
    matcher = difflib.SequenceMatcher(a=base_lines, b=proposed_lines, autojunk=False)
    for tag, _base_start, _base_end, proposed_start, proposed_end in matcher.get_opcodes():
        if tag in {"insert", "replace"}:
            changed_lines += proposed_end - proposed_start
    if changed_lines <= 0:
        return 0, 0
    return max(WIKI_MIN_REVISION_SCORE, math.ceil(changed_lines / WIKI_LINES_PER_SCORE)), changed_lines


def apply_wiki_contribution_delta(
    *,
    user,
    delta: int,
    action_type: str,
    revision_proposal=None,
    article=None,
    actor=None,
    event_key: str = "",
    is_rollback: bool = False,
    metadata=None,
):
    if not user or not getattr(user, "pk", None) or int(delta or 0) == 0:
        return None, False

    metadata = metadata if isinstance(metadata, dict) else {}

    with transaction.atomic():
        if event_key:
            existing = WikiContributionEvent.objects.filter(event_key=event_key).first()
            if existing is not None:
                return existing, False

        locked_user = User.objects.select_for_update().get(pk=user.pk)
        next_balance = int(getattr(locked_user, "wiki_contribution_score", 0) or 0) + int(delta)
        locked_user.wiki_contribution_score = next_balance
        locked_user.save(update_fields=["wiki_contribution_score"])
        user.wiki_contribution_score = next_balance

        target_article = article or getattr(revision_proposal, "article", None)
        event = WikiContributionEvent.objects.create(
            user=locked_user,
            actor=actor if actor and getattr(actor, "pk", None) else None,
            revision_proposal=(
                revision_proposal
                if revision_proposal and getattr(revision_proposal, "pk", None)
                else None
            ),
            article=target_article if target_article and getattr(target_article, "pk", None) else None,
            article_title=str(getattr(target_article, "title", "") or getattr(revision_proposal, "proposed_title", "") or "")[:220],
            action_type=action_type,
            delta=int(delta),
            balance_after=next_balance,
            is_rollback=bool(is_rollback),
            event_key=str(event_key)[:180] if event_key else None,
            metadata=metadata,
        )
        return event, True


def award_wiki_revision_if_needed(proposal, *, actor=None):
    if not proposal or getattr(proposal, "status", "") != RevisionProposal.Status.APPROVED:
        return None, False
    score, changed_lines = calculate_wiki_revision_score(
        getattr(proposal, "base_content_md", ""),
        getattr(proposal, "proposed_content_md", ""),
    )
    if score <= 0:
        return None, False
    return apply_wiki_contribution_delta(
        user=proposal.proposer,
        delta=score,
        action_type=WikiContributionEvent.ActionType.WIKI_REVISION_APPROVED,
        revision_proposal=proposal,
        article=getattr(proposal, "article", None),
        actor=actor,
        event_key=f"wiki-revision-approved:{proposal.id}",
        metadata={
            "revision_proposal_id": proposal.id,
            "article_id": proposal.article_id,
            "changed_lines": changed_lines,
            "lines_per_score": WIKI_LINES_PER_SCORE,
        },
    )


def rollback_wiki_revision_reward_if_needed(proposal, *, actor=None, reason=""):
    if not proposal or not getattr(proposal, "pk", None):
        return None, False
    original = WikiContributionEvent.objects.filter(
        event_key=f"wiki-revision-approved:{proposal.id}",
        delta__gt=0,
    ).first()
    if original is None:
        return None, False
    return apply_wiki_contribution_delta(
        user=original.user,
        delta=-int(original.delta),
        action_type=WikiContributionEvent.ActionType.WIKI_REVISION_ROLLBACK,
        revision_proposal=proposal,
        article=getattr(proposal, "article", None),
        actor=actor,
        event_key=f"wiki-revision-rollback:{proposal.id}",
        is_rollback=True,
        metadata={
            "revision_proposal_id": proposal.id,
            "article_id": proposal.article_id,
            "reason": reason,
            "original_event_id": original.id,
        },
    )


def rollback_wiki_article_rewards(article, *, actor=None, reason="article_deleted"):
    if not article or not getattr(article, "pk", None):
        return 0
    count = 0
    events = WikiContributionEvent.objects.filter(
        article_id=article.pk,
        delta__gt=0,
        is_rollback=False,
    ).select_related("user", "revision_proposal")
    for event in events:
        rollback_event, created = apply_wiki_contribution_delta(
            user=event.user,
            delta=-int(event.delta),
            action_type=WikiContributionEvent.ActionType.WIKI_REVISION_ROLLBACK,
            revision_proposal=event.revision_proposal,
            article=article,
            actor=actor,
            event_key=f"wiki-article-rollback:{article.pk}:{event.id}",
            is_rollback=True,
            metadata={
                "article_id": article.pk,
                "reason": reason,
                "original_event_id": event.id,
            },
        )
        if created:
            count += 1
    return count


def _competition_target_title(*, schedule_entry=None, notice=None, practice_link=None, practice_proposal=None):
    target = schedule_entry or notice or practice_link or practice_proposal
    for attr in ("title", "competition_type", "short_name", "proposed_short_name", "official_name"):
        value = getattr(target, attr, "") if target else ""
        if value:
            return str(value)[:220]
    return ""


def apply_competition_contribution_delta(
    *,
    user,
    delta: int,
    action_type: str,
    schedule_entry=None,
    notice=None,
    practice_link=None,
    practice_proposal=None,
    actor=None,
    event_key: str = "",
    is_rollback: bool = False,
    metadata=None,
):
    if not user or not getattr(user, "pk", None) or int(delta or 0) == 0:
        return None, False

    metadata = metadata if isinstance(metadata, dict) else {}

    with transaction.atomic():
        if event_key:
            existing = CompetitionContributionEvent.objects.filter(event_key=event_key).first()
            if existing is not None:
                return existing, False

        locked_user = User.objects.select_for_update().get(pk=user.pk)
        next_balance = int(getattr(locked_user, "competition_contribution_score", 0) or 0) + int(delta)
        locked_user.competition_contribution_score = next_balance
        locked_user.save(update_fields=["competition_contribution_score"])
        user.competition_contribution_score = next_balance

        event = CompetitionContributionEvent.objects.create(
            user=locked_user,
            actor=actor if actor and getattr(actor, "pk", None) else None,
            schedule_entry=schedule_entry if schedule_entry and getattr(schedule_entry, "pk", None) else None,
            notice=notice if notice and getattr(notice, "pk", None) else None,
            practice_link=practice_link if practice_link and getattr(practice_link, "pk", None) else None,
            practice_proposal=(
                practice_proposal
                if practice_proposal and getattr(practice_proposal, "pk", None)
                else None
            ),
            target_title=_competition_target_title(
                schedule_entry=schedule_entry,
                notice=notice,
                practice_link=practice_link,
                practice_proposal=practice_proposal,
            ),
            action_type=action_type,
            delta=int(delta),
            balance_after=next_balance,
            is_rollback=bool(is_rollback),
            event_key=str(event_key)[:180] if event_key else None,
            metadata=metadata,
        )
        return event, True


def award_competition_schedule_if_needed(entry, *, actor=None):
    if not entry or getattr(entry, "status", "") != CompetitionScheduleEntry.Status.APPROVED:
        return None, False
    return apply_competition_contribution_delta(
        user=entry.created_by,
        delta=COMPETITION_SCHEDULE_SCORE_DELTA,
        action_type=CompetitionContributionEvent.ActionType.SCHEDULE_APPROVED,
        schedule_entry=entry,
        actor=actor,
        event_key=f"competition-schedule-approved:{entry.id}",
        metadata={"schedule_entry_id": entry.id},
    )


def rollback_competition_schedule_reward_if_needed(entry, *, actor=None, reason="schedule_deleted"):
    if not entry or not getattr(entry, "pk", None):
        return None, False
    original = CompetitionContributionEvent.objects.filter(
        event_key=f"competition-schedule-approved:{entry.id}",
        delta__gt=0,
    ).first()
    if original is None:
        return None, False
    return apply_competition_contribution_delta(
        user=original.user,
        delta=-int(original.delta),
        action_type=CompetitionContributionEvent.ActionType.SCHEDULE_ROLLBACK,
        schedule_entry=entry,
        actor=actor,
        event_key=f"competition-schedule-rollback:{entry.id}",
        is_rollback=True,
        metadata={
            "schedule_entry_id": entry.id,
            "reason": reason,
            "original_event_id": original.id,
        },
    )


def award_competition_notice_if_needed(notice, *, contributor=None, actor=None, event_key_suffix=None):
    if not notice or getattr(notice, "status", "") != CompetitionNotice.Status.APPROVED:
        return None, False
    contributor = contributor or getattr(notice, "created_by", None)
    if not contributor or not getattr(contributor, "pk", None):
        return None, False
    suffix = event_key_suffix or str(notice.id)
    return apply_competition_contribution_delta(
        user=contributor,
        delta=COMPETITION_NOTICE_SCORE_DELTA,
        action_type=CompetitionContributionEvent.ActionType.NOTICE_APPROVED,
        notice=notice,
        actor=actor,
        event_key=f"competition-notice-approved:{suffix}",
        metadata={"notice_id": notice.id},
    )


def rollback_competition_notice_rewards(notice, *, actor=None, reason="notice_deleted"):
    if not notice or not getattr(notice, "pk", None):
        return 0
    count = 0
    events = CompetitionContributionEvent.objects.filter(
        notice_id=notice.pk,
        action_type=CompetitionContributionEvent.ActionType.NOTICE_APPROVED,
        delta__gt=0,
        is_rollback=False,
    ).select_related("user")
    for event in events:
        rollback_event, created = apply_competition_contribution_delta(
            user=event.user,
            delta=-int(event.delta),
            action_type=CompetitionContributionEvent.ActionType.NOTICE_ROLLBACK,
            notice=notice,
            actor=actor,
            event_key=f"competition-notice-rollback:{notice.pk}:{event.id}",
            is_rollback=True,
            metadata={
                "notice_id": notice.pk,
                "reason": reason,
                "original_event_id": event.id,
            },
        )
        if created:
            count += 1
    return count


def award_competition_practice_if_needed(proposal, *, practice_link=None, actor=None):
    if not proposal or getattr(proposal, "status", "") != CompetitionPracticeLinkProposal.Status.APPROVED:
        return None, False
    return apply_competition_contribution_delta(
        user=proposal.proposer,
        delta=COMPETITION_PRACTICE_LINK_SCORE_DELTA,
        action_type=CompetitionContributionEvent.ActionType.PRACTICE_LINK_APPROVED,
        practice_link=practice_link or getattr(proposal, "target_entry", None),
        practice_proposal=proposal,
        actor=actor,
        event_key=f"competition-practice-approved:{proposal.id}",
        metadata={
            "practice_proposal_id": proposal.id,
            "practice_link_id": getattr(practice_link or getattr(proposal, "target_entry", None), "id", None),
        },
    )


def rollback_competition_practice_rewards(practice_link, *, actor=None, reason="practice_link_deleted"):
    if not practice_link or not getattr(practice_link, "pk", None):
        return 0
    count = 0
    events = CompetitionContributionEvent.objects.filter(
        practice_link_id=practice_link.pk,
        action_type=CompetitionContributionEvent.ActionType.PRACTICE_LINK_APPROVED,
        delta__gt=0,
        is_rollback=False,
    ).select_related("user", "practice_proposal")
    for event in events:
        rollback_event, created = apply_competition_contribution_delta(
            user=event.user,
            delta=-int(event.delta),
            action_type=CompetitionContributionEvent.ActionType.PRACTICE_LINK_ROLLBACK,
            practice_link=practice_link,
            practice_proposal=event.practice_proposal,
            actor=actor,
            event_key=f"competition-practice-rollback:{practice_link.pk}:{event.id}",
            is_rollback=True,
            metadata={
                "practice_link_id": practice_link.pk,
                "reason": reason,
                "original_event_id": event.id,
            },
        )
        if created:
            count += 1
    return count


def maybe_trigger_trick_delete_vote_review(entry, *, actor=None):
    if (
        not entry
        or getattr(entry, "status", "") != TrickEntry.Status.APPROVED
        or getattr(entry, "delete_vote_review_status", "") != TrickEntry.DeleteVoteReviewStatus.NONE
    ):
        return False

    downvote_count = TrickEntryDownvote.objects.filter(trick_entry=entry).count()
    if downvote_count < TRICK_DELETE_REVIEW_THRESHOLD:
        return False

    now = timezone.now()
    entry.delete_vote_review_status = TrickEntry.DeleteVoteReviewStatus.PENDING
    entry.delete_vote_review_requested_at = now
    entry.delete_vote_reviewer = None
    entry.delete_vote_review_note = ""
    entry.delete_vote_reviewed_at = None
    entry.save(
        update_fields=[
            "delete_vote_review_status",
            "delete_vote_review_requested_at",
            "delete_vote_reviewer",
            "delete_vote_review_note",
            "delete_vote_reviewed_at",
            "updated_at",
        ]
    )
    log_event(
        actor or entry.author,
        ContributionEvent.EventType.ADMIN if is_manager(actor) else ContributionEvent.EventType.ISSUE,
        entry,
        {
            "action": "trick_delete_vote_review_pending",
            "downvote_count": downvote_count,
        },
    )
    if entry.author_id:
        create_notification(
            user=entry.author,
            actor=actor,
            target=entry,
            title=f"trick 进入删除审核：{entry.title}",
            content=f"该 trick 已累计 {downvote_count} 个点踩，现已进入管理员删除审核。",
            link="/competitions?tab=tricks",
            level=UserNotification.Level.WARNING,
        )
    downvoters = list(
        User.objects.filter(
            id__in=TrickEntryDownvote.objects.filter(trick_entry=entry).values_list("user_id", flat=True)
        )
    )
    bulk_notify_users(
        users=downvoters,
        title=f"你参与点踩的 trick 进入删除审核：{entry.title}",
        content=f"该 trick 已达到 {TRICK_DELETE_REVIEW_THRESHOLD} 个点踩，管理员将进一步审核。",
        link="/competitions?tab=tricks",
        actor=actor,
        target=entry,
        level=UserNotification.Level.INFO,
    )
    return True


def create_notification(
    *,
    user,
    title: str,
    content: str = "",
    link: str = "",
    actor=None,
    target=None,
    level: str = UserNotification.Level.INFO,
):
    if not user or not user.is_active or user.is_banned:
        return None
    target_type = target.__class__.__name__ if target is not None else ""
    target_id = target.pk if target is not None else None
    return UserNotification.objects.create(
        user=user,
        actor=actor if actor and actor.is_authenticated else None,
        title=(title or "").strip()[:200],
        content=(content or "").strip()[:500],
        link=(link or "").strip()[:255],
        level=(
            level
            if level in dict(UserNotification.Level.choices)
            else UserNotification.Level.INFO
        ),
        target_type=target_type[:80],
        target_id=target_id,
    )


def normalize_review_note(raw_note) -> str:
    return str(raw_note or "").strip()


def increment_site_visit_count(*, replay=False):
    today = timezone.localdate()
    try:
        SiteVisitDailyStat.objects.get_or_create(date=today, defaults={"page_views": 0})
    except IntegrityError:
        pass
    updates = {"page_views": F("page_views") + 1}
    if replay:
        updates["replay_page_views"] = F("replay_page_views") + 1
    SiteVisitDailyStat.objects.filter(date=today).update(**updates)


def build_site_visit_stats_payload():
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    start_day = today - timedelta(days=6)
    filters = {
        "today": Q(date=today),
        "week": Q(date__gte=week_start),
        "month": Q(date__gte=month_start),
        "total": None,
    }
    totals = SiteVisitDailyStat.objects.aggregate(**{
        f"{field}_{period}": Sum(field, filter=condition, default=0)
        for field in ("page_views", "replay_page_views")
        for period, condition in filters.items()
    })
    rows = {
        item["date"]: item
        for item in SiteVisitDailyStat.objects.filter(date__range=(start_day, today))
        .values("date", "page_views", "replay_page_views")
    }

    def counts(field):
        return {
            **{period: int(totals[f"{field}_{period}"]) for period in filters},
            "recent_days": [
                {"date": day.isoformat(), "page_views": int(rows.get(day, {}).get(field, 0))}
                for day in (start_day + timedelta(days=i) for i in range(7))
            ],
        }

    return {
        "generated_at": timezone.localtime(timezone.now()).isoformat(),
        **counts("page_views"),
        "replay": counts("replay_page_views"),
    }


def _normalize_archive_value(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, dict):
        return {
            str(key): _normalize_archive_value(item) for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [_normalize_archive_value(item) for item in value]
    return str(value)


def _compact_archive_text(value, max_length=500):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) <= max_length:
        return text
    return f"{text[: max_length - 3].rstrip()}..."


def _get_archive_user(instance):
    for field_name in ("author", "created_by", "proposer", "user"):
        user = getattr(instance, field_name, None)
        if isinstance(user, User):
            return user
    return None


def _build_deleted_content_snapshot(instance):
    snapshot = {}
    for field in instance._meta.fields:
        try:
            snapshot[field.name] = _normalize_archive_value(field.value_from_object(instance))
        except Exception:
            snapshot[field.name] = _normalize_archive_value(getattr(instance, field.name, None))

    if instance.pk:
        for field in instance._meta.many_to_many:
            related_items = []
            try:
                for related in getattr(instance, field.name).all():
                    related_items.append(
                        {
                            "id": related.pk,
                            "label": str(related),
                        }
                    )
            except Exception:
                related_items = []
            snapshot[field.name] = related_items

    snapshot["model"] = instance.__class__.__name__
    return snapshot


def _build_deleted_content_title(instance):
    if isinstance(instance, Answer):
        question_title = _compact_archive_text(getattr(instance.question, "title", ""), 80)
        return question_title or f"回答 #{instance.pk}"
    if isinstance(instance, CompetitionScheduleEntry):
        return _compact_archive_text(instance.competition_type, 120)
    if isinstance(instance, CompetitionPracticeLink):
        return _compact_archive_text(
            instance.short_name or instance.official_name or f"赛事资料 #{instance.pk}",
            120,
        )
    for field_name in ("title", "short_name", "official_name", "competition_type", "name"):
        value = getattr(instance, field_name, "")
        if str(value or "").strip():
            return _compact_archive_text(value, 120)
    return f"{instance.__class__.__name__} #{instance.pk}"


def _build_deleted_content_summary(instance):
    if isinstance(instance, CompetitionScheduleEntry):
        end_date = instance.end_date or instance.event_date
        parts = [
            f"{instance.event_date} - {end_date}" if instance.event_date else "",
            instance.competition_time_range,
            instance.location,
            instance.qq_group,
        ]
        return _compact_archive_text(" ".join(str(part or "") for part in parts), 500)
    if isinstance(instance, CompetitionPracticeLink):
        parts = [
            instance.year,
            getattr(instance, "get_series_display", lambda: "")(),
            getattr(instance, "get_stage_display", lambda: "")(),
            instance.official_name,
            instance.organizer,
            instance.practice_links_note,
        ]
        return _compact_archive_text(" ".join(str(part or "") for part in parts), 500)
    if isinstance(instance, Answer):
        parts = [getattr(instance.question, "title", ""), instance.content_md]
        return _compact_archive_text(" ".join(str(part or "") for part in parts), 500)
    for field_name in (
        "content_md",
        "content",
        "description",
        "resolution_note",
        "review_note",
        "location",
    ):
        value = getattr(instance, field_name, "")
        if str(value or "").strip():
            return _compact_archive_text(value, 500)
    return ""


def _build_deleted_content_body(instance):
    if isinstance(instance, CompetitionPracticeLink):
        links_payload = json.dumps(instance.practice_links or [], ensure_ascii=False)
        body = " ".join(
            str(part or "")
            for part in [
                instance.official_name,
                instance.practice_links_note,
                links_payload,
            ]
        )
        return _compact_archive_text(body, 5000)
    for field_name in ("content_md", "content"):
        value = getattr(instance, field_name, "")
        if str(value or "").strip():
            return str(value)
    return ""


def archive_deleted_content(*, instance, operator, delete_action):
    original_author = _get_archive_user(instance)
    return DeletedContentArchive.objects.create(
        target_type=instance.__class__.__name__,
        target_id=instance.pk,
        delete_action=delete_action,
        title=_build_deleted_content_title(instance),
        summary=_build_deleted_content_summary(instance),
        content_md=_build_deleted_content_body(instance),
        snapshot=_build_deleted_content_snapshot(instance),
        original_author=original_author,
        original_author_name=getattr(original_author, "username", "") or "",
        deleted_by=operator if operator and operator.is_authenticated else None,
        deleted_by_name=getattr(operator, "username", "") or "",
    )


def build_review_notification_content(
    *,
    action: str,
    review_note: str,
    approved_fallback: str,
    rejected_fallback: str,
) -> str:
    note = normalize_review_note(review_note)
    if note:
        prefix = "驳回批注" if action == "reject" else "审核备注"
        return f"{prefix}：{note[:180]}"
    return rejected_fallback if action == "reject" else approved_fallback


def bulk_notify_users(
    *,
    users,
    title: str,
    content: str = "",
    link: str = "",
    actor=None,
    target=None,
    level: str = UserNotification.Level.INFO,
):
    target_type = target.__class__.__name__ if target is not None else ""
    target_id = target.pk if target is not None else None
    actor_id = actor.id if actor and actor.is_authenticated else None
    now = timezone.now()
    items = []
    valid_level = (
        level
        if level in dict(UserNotification.Level.choices)
        else UserNotification.Level.INFO
    )

    for user in users:
        if not user.is_active or user.is_banned:
            continue
        items.append(
            UserNotification(
                user=user,
                actor_id=actor_id,
                title=(title or "").strip()[:200],
                content=(content or "").strip()[:500],
                link=(link or "").strip()[:255],
                level=valid_level,
                target_type=target_type[:80],
                target_id=target_id,
                is_read=False,
                read_at=None,
                created_at=now,
                updated_at=now,
            )
        )

    if items:
        UserNotification.objects.bulk_create(items, batch_size=500)
    return len(items)


def append_review_note_to_instance(instance, reviewer, raw_note, *, field_name="review_note"):
    note = str(raw_note or "").strip()
    if not note:
        return None, "note is required."
    if not hasattr(instance, field_name):
        return None, "This item does not support review notes."

    existing = str(getattr(instance, field_name, "") or "").strip()
    timestamp = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M")
    username = getattr(reviewer, "username", "") or "admin"
    entry = f"[{timestamp} {username}] {note}"
    setattr(instance, field_name, f"{existing}\n{entry}" if existing else entry)
    instance.save(update_fields=[field_name, "updated_at"])
    return instance, ""


class ReviewNoteActionMixin:
    review_note_field_name = "review_note"

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="append-review-note",
    )
    def append_review_note(self, request, pk=None):
        item = self.get_object()
        item, detail = append_review_note_to_instance(
            item,
            request.user,
            request.data.get("note", request.data.get("review_note", "")),
            field_name=self.review_note_field_name,
        )
        if not item:
            return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            item,
            {"action": "append_review_note"},
        )
        return Response(self.get_serializer(item).data)


def get_deleted_user_placeholder():
    placeholder, _ = User.objects.get_or_create(
        username=DELETED_USER_PLACEHOLDER_USERNAME,
        defaults={
            "email": "",
            "role": User.Role.NORMAL,
            "is_active": False,
            "school_name": "",
            "bio": "System placeholder for permanently deleted accounts.",
            "avatar_url": "",
            "is_staff": False,
            "is_superuser": False,
        },
    )

    update_fields = []
    normalized_values = {
        "email": "",
        "role": User.Role.NORMAL,
        "is_active": False,
        "school_name": "",
        "bio": "System placeholder for permanently deleted accounts.",
        "avatar_url": "",
        "is_staff": False,
        "is_superuser": False,
    }
    for field_name, expected in normalized_values.items():
        if getattr(placeholder, field_name) != expected:
            setattr(placeholder, field_name, expected)
            update_fields.append(field_name)

    if placeholder.has_usable_password():
        placeholder.set_unusable_password()
        update_fields.append("password")

    if update_fields:
        placeholder.save(update_fields=update_fields)
    return placeholder


DELETED_USER_DISPLAY_RELATIONS = {
    "AIModerationConfig": {"created_by", "updated_by"},
    "AIModerationRecord": {"author"},
    "Announcement": {"created_by"},
    "Answer": {"author", "reviewer"},
    "Article": {"author", "last_editor"},
    "ArticleComment": {"author", "reviewer"},
    "AssistantProviderConfig": {"created_by", "updated_by"},
    "CompetitionNotice": {"created_by", "updated_by", "reviewer"},
    "CompetitionPracticeLink": {"created_by", "updated_by"},
    "CompetitionPracticeLinkProposal": {"proposer", "reviewer"},
    "CompetitionScheduleEntry": {"created_by", "updated_by", "reviewer"},
    "DeletedContentArchive": {"original_author", "deleted_by"},
    "FriendlyLink": {"created_by"},
    "GalleryImage": {"uploaded_by", "deleted_by"},
    "IssueTicket": {"author", "assignee", "reviewer"},
    "Moment": {"author", "reviewed_by", "hidden_by", "deleted_by"},
    "MomentAuditLog": {"actor", "target_user"},
    "MomentComment": {"author", "reviewed_by", "deleted_by"},
    "MomentImage": {"uploaded_by"},
    "MomentReport": {"reporter", "target_author", "handled_by"},
    "MomentUserRestriction": {"updated_by"},
    "Question": {"author", "reviewer"},
    "RealNameVerification": {"reviewer"},
    "RevisionProposal": {"proposer", "reviewer"},
    "PhoneVerification": {"reviewer"},
    "TrickContributionEvent": {"actor"},
    "TrickEntry": {"author", "reviewer", "delete_vote_reviewer"},
    "TrickTermSuggestion": {"proposer", "reviewer"},
    "UserNotification": {"actor"},
}


def reassign_deleted_user_display_relations(*, source_user, placeholder_user) -> None:
    if not source_user or not placeholder_user or source_user.pk == placeholder_user.pk:
        return

    for relation in User._meta.related_objects:
        field = relation.field
        allowed_fields = DELETED_USER_DISPLAY_RELATIONS.get(
            relation.related_model.__name__
        )
        if not allowed_fields or field.name not in allowed_fields:
            continue
        relation.related_model.objects.filter(**{field.name: source_user}).update(
            **{field.name: placeholder_user}
        )

    DeletedContentArchive.objects.filter(original_author=source_user).update(
        original_author=placeholder_user,
        original_author_name=DELETED_USER_DISPLAY_NAME,
    )
    DeletedContentArchive.objects.filter(deleted_by=source_user).update(
        deleted_by=placeholder_user,
        deleted_by_name=DELETED_USER_DISPLAY_NAME,
    )


def reassign_protected_user_relations(*, source_user, placeholder_user) -> None:
    for relation in User._meta.related_objects:
        field = relation.field
        if getattr(field.remote_field, "on_delete", None) is not PROTECT:
            continue
        if relation.related_model is User:
            continue
        relation.related_model.objects.filter(**{field.name: source_user}).update(
            **{field.name: placeholder_user}
        )


UNSET = object()


def schema_outdated_response(exc):
    vendor_code = exc.args[0] if exc.args and type(exc.args[0]) is int else "-"
    api_logger.warning(
        "Database request failed type=%s vendor_code=%s",
        type(exc).__name__,
        vendor_code,
    )
    return Response(
        {
            "detail": "\u6570\u636e\u5e93\u7ed3\u6784\u7248\u672c\u8fc7\u65e7\uff0c\u8bf7\u5148\u6267\u884c\u6570\u636e\u5e93\u8fc1\u79fb\uff1apython backend/manage.py migrate",
            "code": "schema_outdated",
        },
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def parse_datetime_query(value: str, *, end_of_day: bool = False):
    if not value:
        return None
    value = value.strip()
    if not value:
        return None

    dt = parse_datetime(value)
    if dt is None:
        date_value = parse_date(value)
        if date_value is None:
            return None
        dt = datetime.combine(date_value, time.max if end_of_day else time.min)

    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def parse_move_direction(request):
    direction = str(request.data.get("direction", "") or "").strip().lower()
    if direction not in {"up", "down"}:
        return None
    return direction


NON_PUBLIC_DETAIL_ACTIONS = {"retrieve", "update", "partial_update", "destroy", "move"}


def can_access_non_public_items(
    *, user, action: str, explicit_include: bool, permission_check
) -> bool:
    if not permission_check(user):
        return False
    return bool(explicit_include or action in NON_PUBLIC_DETAIL_ACTIONS)


def get_next_order_value(queryset, field_name: str) -> int:
    max_value = queryset.aggregate(max_value=Max(field_name)).get("max_value") or 0
    return int(max_value) + 1


def move_ordered_instance(
    *, instance, queryset, order_field: str, direction: str
) -> bool:
    items = list(queryset.order_by(order_field, "id"))
    current_index = next(
        (index for index, item in enumerate(items) if item.pk == instance.pk), None
    )
    if current_index is None:
        return False

    target_index = current_index - 1 if direction == "up" else current_index + 1
    if target_index < 0 or target_index >= len(items):
        return False

    items[current_index], items[target_index] = (
        items[target_index],
        items[current_index],
    )
    now = timezone.now()
    changed_items = []
    for index, item in enumerate(items, start=1):
        current_value = int(getattr(item, order_field) or 0)
        if current_value == index:
            continue
        setattr(item, order_field, index)
        if hasattr(item, "updated_at"):
            item.updated_at = now
        changed_items.append(item)

    if not changed_items:
        return False

    update_fields = [order_field]
    if hasattr(instance, "updated_at"):
        update_fields.append("updated_at")

    instance.__class__.objects.bulk_update(changed_items, update_fields)
    return True


INVALID_EXPORT_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|]+')
MARKDOWN_IMAGE_PATTERN = re.compile(r"!\[[^\]]*]\(([^)\n]+)\)")
MARKDOWN_LINK_PATTERN = re.compile(r"\[([^\]]+)\]\(([^)\n]+)\)")
EXPORT_FEATURE_DISABLED_DETAIL = (
    "Export has been disabled to keep cost and abuse risk under control."
)


class ActionThrottleMixin:
    throttle_action_classes = {}
    throttle_apply_to_managers = False

    def get_throttles(self):
        classes = list(getattr(self, "throttle_classes", []))
        action = getattr(self, "action", "")
        user = getattr(self.request, "user", None)

        if action and (self.throttle_apply_to_managers or not is_manager(user)):
            classes.extend(self.throttle_action_classes.get(action, []))

        return [throttle() for throttle in classes]


def export_feature_disabled_response():
    return Response(
        {"detail": EXPORT_FEATURE_DISABLED_DETAIL}, status=status.HTTP_404_NOT_FOUND
    )


def sanitize_export_filename(value: str, fallback: str = "article") -> str:
    name = INVALID_EXPORT_FILENAME_CHARS.sub("_", (value or "").strip())
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name[:120] or fallback


def resolve_wiki_assets_root() -> Path | None:
    project_root = Path(__file__).resolve().parents[2]
    candidates = [
        project_root / "frontend" / "public" / "wiki-assets",
        project_root / "frontend" / "dist" / "wiki-assets",
        project_root / "wiki-assets",
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_dir():
            return candidate
    return None


def extract_markdown_image_sources(content: str) -> list[str]:
    sources = []
    for match in MARKDOWN_IMAGE_PATTERN.finditer(content or ""):
        raw = (match.group(1) or "").strip()
        if not raw:
            continue
        if raw.startswith("<") and raw.endswith(">"):
            url = raw[1:-1].strip()
        else:
            # Markdown image syntax supports optional title after URL.
            split = re.split(r'\s+(?=(?:[^"]*"[^"]*")*[^"]*$)', raw, maxsplit=1)
            url = (split[0] if split else raw).strip().strip("\"'")
        if url:
            sources.append(url)
    return sources


def normalize_markdown_asset_path(raw_src: str) -> str:
    value = unquote((raw_src or "").strip()).replace("\\", "/")
    if not value:
        return ""

    if re.match(r"^[a-z][a-z\d+\-.]*://", value, flags=re.IGNORECASE):
        value = (urlparse(value).path or "").strip()
    else:
        value = value.split("#", 1)[0].split("?", 1)[0]

    if value.startswith("./"):
        value = value[2:]
    if value.startswith("/"):
        value = value[1:]

    lower = value.lower()
    if lower.startswith("assets/"):
        value = value[7:]
    elif lower.startswith("wiki-assets/"):
        value = value[12:]
    else:
        return ""

    parts = [part for part in PurePosixPath(value).parts if part not in {"", "."}]
    if not parts or any(part == ".." for part in parts):
        return ""
    return PurePosixPath(*parts).as_posix()


def resolve_markdown_image_file(raw_src: str) -> Path | None:
    # 1) Static wiki assets exported with the project.
    relative_asset = normalize_markdown_asset_path(raw_src)
    if relative_asset:
        assets_root = resolve_wiki_assets_root()
        if assets_root:
            assets_root = assets_root.resolve()
            candidate = (assets_root / relative_asset).resolve()
            try:
                candidate.relative_to(assets_root)
            except ValueError:
                candidate = None
            if candidate and candidate.exists() and candidate.is_file():
                return candidate

    # 2) Runtime uploaded images under MEDIA_ROOT.
    value = unquote((raw_src or "").strip())
    if not value:
        return None
    parsed = urlparse(value)
    path = parsed.path if parsed.scheme else value
    path = path.split("#", 1)[0].split("?", 1)[0]
    media_url = (getattr(settings, "MEDIA_URL", "/media/") or "/media/").strip()
    if not media_url.startswith("/"):
        media_url = f"/{media_url}"
    if not media_url.endswith("/"):
        media_url = f"{media_url}/"
    if not path.startswith(media_url):
        return None

    media_root = Path(settings.MEDIA_ROOT).resolve()
    relative_media = path[len(media_url) :].lstrip("/")
    if not relative_media:
        return None
    candidate = (media_root / relative_media).resolve()
    try:
        candidate.relative_to(media_root)
    except ValueError:
        return None
    if candidate.exists() and candidate.is_file():
        return candidate
    return None


def markdown_line_to_plain_text(line: str) -> str:
    value = (line or "").strip()
    if not value:
        return ""
    # Keep links visible in exported PDF text.
    value = MARKDOWN_LINK_PATTERN.sub(lambda m: f"{m.group(1)} ({m.group(2)})", value)
    value = re.sub(r"[*_~`>#]", "", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


MOMENT_ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MOMENT_ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


def get_real_name_verification(user):
    if not user or not user.is_authenticated:
        return None
    try:
        return user.real_name_verification
    except RealNameVerification.DoesNotExist:
        return None


def is_real_name_verified(user) -> bool:
    verification = get_real_name_verification(user)
    return bool(verification and verification.status == RealNameVerification.Status.VERIFIED)


def get_phone_verification(user):
    if not user or not user.is_authenticated:
        return None
    try:
        return user.phone_verification
    except PhoneVerification.DoesNotExist:
        return None


def is_phone_verified(user) -> bool:
    verification = get_phone_verification(user)
    return bool(verification and verification.status == PhoneVerification.Status.VERIFIED)


def is_moment_identity_verified(user) -> bool:
    # Legacy real-name records still count so early test users are not locked out.
    return is_phone_verified(user) or is_real_name_verified(user)


def get_moment_restriction(user):
    if not user or not user.is_authenticated:
        return None
    try:
        return user.moment_restriction
    except MomentUserRestriction.DoesNotExist:
        return None


def user_can_use_moments(user, *, action: str) -> tuple[bool, str]:
    settings_obj = MomentSettings.get_solo()
    if not settings_obj.is_enabled:
        return False, "动态功能当前未开放。"
    if action == "post" and not settings_obj.publishing_enabled:
        return False, "动态发布当前已关闭。"
    if action == "comment" and not settings_obj.commenting_enabled:
        return False, "动态评论当前已关闭。"
    if action in {"like", "favorite"} and not settings_obj.reactions_enabled:
        return False, "动态互动当前已关闭。"
    if action == "favorite" and not settings_obj.favorites_enabled:
        return False, "动态收藏当前已关闭。"
    if not user or not user.is_authenticated or not user.is_active or user.is_banned:
        return False, "请先登录并确保账号状态正常。"
    if settings_obj.require_real_name and not is_moment_identity_verified(user):
        return False, "请先完成手机号验证后再使用动态功能。"
    restriction = get_moment_restriction(user)
    if restriction:
        if restriction.is_muted:
            return False, f"你的动态权限已被临时限制：{restriction.reason or '请联系管理员'}"
        if action == "post" and not restriction.can_post:
            return False, "你的动态发布权限已被限制。"
        if action == "comment" and not restriction.can_comment:
            return False, "你的动态评论权限已被限制。"
        if action in {"like", "favorite"} and not restriction.can_react:
            return False, "你的动态互动权限已被限制。"
    return True, ""


def create_moment_audit(
    *,
    actor=None,
    event_type,
    target=None,
    target_user=None,
    payload=None,
):
    target_type = target.__class__.__name__ if target is not None else ""
    target_id = getattr(target, "pk", None)
    if target_user is None and target is not None:
        target_user = getattr(target, "author", None) or getattr(target, "user", None)
    return MomentAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        target_user=target_user,
        event_type=event_type,
        target_type=target_type,
        target_id=target_id,
        payload=payload or {},
    )


def update_moment_hot_score(moment: Moment):
    settings_obj = MomentSettings.get_solo()
    score = (
        int(moment.like_count or 0) * int(settings_obj.hot_like_weight or 0)
        + int(moment.favorite_count or 0) * int(settings_obj.hot_favorite_weight or 0)
        + int(moment.comment_count or 0) * int(settings_obj.hot_comment_weight or 0)
        - int(moment.report_count or 0) * int(settings_obj.hot_report_penalty or 0)
    )
    Moment.objects.filter(pk=moment.pk).update(hot_score=score)
    moment.hot_score = score
    return score


def approve_moment_images(moment: Moment):
    MomentImage.objects.filter(
        moment=moment, status=MomentImage.Status.PENDING
    ).update(
        status=MomentImage.Status.APPROVED,
        moderation_summary="随动态审核通过。",
        deleted_by=None,
        deleted_at=None,
        delete_after=None,
    )


def refresh_moment_counts(moment_id):
    visible_comments = MomentComment.objects.filter(
        moment_id=moment_id, status=MomentComment.Status.VISIBLE
    ).count()
    values = {
        "like_count": MomentLike.objects.filter(moment_id=moment_id).count(),
        "favorite_count": MomentFavorite.objects.filter(moment_id=moment_id).count(),
        "comment_count": visible_comments,
        "report_count": MomentReport.objects.filter(
            moment_id=moment_id, status=MomentReport.Status.PENDING
        ).count(),
    }
    Moment.objects.filter(pk=moment_id).update(**values)
    moment = Moment.objects.filter(pk=moment_id).first()
    if moment:
        for key, value in values.items():
            setattr(moment, key, value)
        update_moment_hot_score(moment)
    return values


def soft_delete_moment_comment(
    comment: MomentComment,
    operator,
    *,
    reason: str = "",
    archive: bool = True,
    audit: bool = True,
    audit_payload: dict | None = None,
    refresh_parent: bool = True,
) -> bool:
    if comment.status == MomentComment.Status.DELETED:
        return False

    if archive:
        archive_deleted_content(
            instance=comment,
            operator=operator,
            delete_action=DeletedContentArchive.DeleteAction.DELETE,
        )

    was_visible = comment.status == MomentComment.Status.VISIBLE
    comment.status = MomentComment.Status.DELETED
    comment.deleted_by = operator if getattr(operator, "is_authenticated", False) else None
    comment.deleted_at = timezone.now()
    update_fields = ["status", "deleted_by", "deleted_at", "updated_at"]
    normalized_reason = normalize_review_note(reason)
    if normalized_reason:
        comment.review_note = normalized_reason
        update_fields.append("review_note")
    comment.save(update_fields=update_fields)

    if refresh_parent and was_visible:
        refresh_moment_counts(comment.moment_id)

    if audit:
        payload = {"moment_id": comment.moment_id, "action": "delete_moment_comment"}
        payload.update(audit_payload or {})
        create_moment_audit(
            actor=operator,
            target=comment,
            event_type=MomentAuditLog.EventType.DELETE,
            payload=payload,
        )
    return True


def soft_delete_moment(
    moment: Moment,
    operator,
    *,
    reason: str = "",
    archive: bool = True,
    cascade_comments: bool = True,
    audit: bool = True,
    audit_payload: dict | None = None,
) -> bool:
    if moment.status == Moment.Status.DELETED:
        return False

    if archive:
        archive_deleted_content(
            instance=moment,
            operator=operator,
            delete_action=DeletedContentArchive.DeleteAction.DELETE,
        )

    moment.status = Moment.Status.DELETED
    moment.deleted_by = operator if getattr(operator, "is_authenticated", False) else None
    moment.deleted_at = timezone.now()
    moment.allow_hot = False
    moment.is_featured = False
    moment.comments_locked = True
    update_fields = [
        "status",
        "deleted_by",
        "deleted_at",
        "allow_hot",
        "is_featured",
        "comments_locked",
        "updated_at",
    ]
    normalized_reason = normalize_review_note(reason)
    if normalized_reason:
        moment.hidden_reason = normalized_reason
        update_fields.append("hidden_reason")
    moment.save(update_fields=update_fields)

    deleted_comment_count = 0
    if cascade_comments:
        for comment in (
            MomentComment.objects.filter(moment=moment)
            .exclude(status=MomentComment.Status.DELETED)
            .select_related("moment", "author")
        ):
            if soft_delete_moment_comment(
                comment,
                operator,
                reason=f"所属动态 #{moment.id} 已删除。",
                archive=archive,
                audit=audit,
                audit_payload={
                    "moment_id": moment.id,
                    "action": "cascade_delete_with_moment",
                },
                refresh_parent=False,
            ):
                deleted_comment_count += 1

    refresh_moment_counts(moment.id)

    if audit:
        payload = {
            "action": "delete_moment",
            "cascade_deleted_comments": deleted_comment_count,
        }
        payload.update(audit_payload or {})
        create_moment_audit(
            actor=operator,
            target=moment,
            event_type=MomentAuditLog.EventType.DELETE,
            payload=payload,
        )
    return True


def delete_user_dynamic_content_for_account_removal(*, source_user, operator) -> dict:
    if not source_user:
        return {"moments": 0, "comments": 0}

    deleted_moments = 0
    deleted_comments = 0
    reason = "账号已彻底删除，相关动态内容同步删除。"

    for moment in (
        Moment.objects.filter(author=source_user)
        .exclude(status=Moment.Status.DELETED)
        .select_related("author")
        .order_by("id")
    ):
        if soft_delete_moment(
            moment,
            operator,
            reason=reason,
            archive=True,
            cascade_comments=True,
            audit=True,
            audit_payload={"action": "delete_with_user_removal"},
        ):
            deleted_moments += 1

    for comment in (
        MomentComment.objects.filter(author=source_user)
        .exclude(status=MomentComment.Status.DELETED)
        .select_related("moment", "author")
        .order_by("id")
    ):
        if soft_delete_moment_comment(
            comment,
            operator,
            reason=reason,
            archive=True,
            audit=True,
            audit_payload={"action": "delete_with_user_removal"},
        ):
            deleted_comments += 1

    return {"moments": deleted_moments, "comments": deleted_comments}


def should_force_manual_moment_review(user, settings_obj, *, exclude_moment_id=None):
    if not settings_obj.require_manual_review_for_new_users:
        return False
    limit = int(settings_obj.new_user_manual_review_count or 0)
    if limit <= 0:
        return False
    queryset = Moment.objects.filter(author=user).exclude(status=Moment.Status.DELETED)
    if exclude_moment_id is not None:
        queryset = queryset.exclude(pk=exclude_moment_id)
    return queryset.count() < limit


def validate_moment_image_file(uploaded_file, settings_obj):
    original_name = Path(getattr(uploaded_file, "name", "") or "image").name
    suffix = Path(original_name).suffix.lower()
    if suffix not in MOMENT_ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("仅支持 jpg、png 和 webp 图片。")
    content_type = str(getattr(uploaded_file, "content_type", "") or "").lower()
    if content_type and content_type not in MOMENT_ALLOWED_IMAGE_CONTENT_TYPES:
        raise ValueError("图片类型不在允许范围内。")
    max_bytes = int(settings_obj.max_image_size_mb or 5) * 1024 * 1024
    if int(getattr(uploaded_file, "size", 0) or 0) > max_bytes:
        raise ValueError(f"单张图片不能超过 {settings_obj.max_image_size_mb}MB。")


def moment_image_rejected_retention_delta():
    days = max(1, int(getattr(settings, "MOMENT_IMAGE_REJECTED_RETENTION_DAYS", 30)))
    return timedelta(days=days)


def populate_moment_image_files(image: MomentImage, normalized) -> None:
    thumbnail = build_webp_thumbnail(
        normalized.file,
        original_name=normalized.original_name,
        max_side=int(getattr(settings, "MOMENT_IMAGE_THUMBNAIL_MAX_SIDE", 480)),
        max_bytes=int(getattr(settings, "MOMENT_IMAGE_THUMBNAIL_MAX_BYTES", 180 * 1024)),
    )
    image.thumbnail.save(thumbnail.file.name or "thumbnail.webp", thumbnail.file, save=False)
    image.thumbnail_size_bytes = thumbnail.size_bytes
    image.thumbnail_width = thumbnail.width
    image.thumbnail_height = thumbnail.height
    try:
        normalized.file.seek(0)
    except Exception:
        pass
    image.image.save(normalized.file.name or "image.png", normalized.file, save=False)
    image.width = normalized.width
    image.height = normalized.height


def apply_moment_image_moderation(
    image: MomentImage,
    moderation,
    *,
    actor_is_manager: bool,
    actor=None,
    increment_recheck: bool = False,
) -> tuple[str, str]:
    image_status, summary = resolve_moderation_status(
        moderation,
        actor_is_manager=actor_is_manager,
    )
    now = timezone.now()
    image.status = image_status
    image.moderation_summary = str(summary or "")[:300]
    image.moderation_provider = str(getattr(moderation, "provider", "") or "")[:40]
    image.moderation_decision = str(getattr(moderation, "decision", "") or "")[:20]
    image.moderation_risk_level = str(getattr(moderation, "risk_level", "") or "")[:40]
    image.moderation_categories = list(getattr(moderation, "categories", []) or [])[:20]
    image.moderation_raw = getattr(moderation, "raw_response", None) or {}
    image.moderation_error = str(getattr(moderation, "error_message", "") or "")[:300]
    image.last_moderated_at = now
    update_fields = [
        "status",
        "moderation_summary",
        "moderation_provider",
        "moderation_decision",
        "moderation_risk_level",
        "moderation_categories",
        "moderation_raw",
        "moderation_error",
        "last_moderated_at",
        "updated_at",
    ]
    if increment_recheck:
        image.recheck_count = int(image.recheck_count or 0) + 1
        update_fields.append("recheck_count")
    if image_status == MomentImage.Status.REJECTED:
        image.deleted_at = image.deleted_at or now
        image.deleted_by = actor if getattr(actor, "is_authenticated", False) else image.deleted_by
        image.delete_after = now + moment_image_rejected_retention_delta()
        update_fields.extend(["deleted_at", "deleted_by", "delete_after"])
    elif image_status == MomentImage.Status.APPROVED:
        image.deleted_at = None
        image.deleted_by = None
        image.delete_after = None
        update_fields.extend(["deleted_at", "deleted_by", "delete_after"])
    image.save(update_fields=update_fields)
    return image_status, summary


def protect_moment_after_rejected_image(image: MomentImage, operator=None, reason: str = "") -> None:
    if image.status != MomentImage.Status.REJECTED or not image.moment_id:
        return
    moment = image.moment
    note = str(reason or image.moderation_summary or "Image rejected by moderation.")[:300]
    now = timezone.now()
    if moment.status == Moment.Status.PUBLISHED:
        moment.status = Moment.Status.HIDDEN
        moment.hidden_by = operator if getattr(operator, "is_authenticated", False) else None
        moment.hidden_at = now
        moment.hidden_reason = note
        moment.comments_locked = True
        moment.save(
            update_fields=[
                "status",
                "hidden_by",
                "hidden_at",
                "hidden_reason",
                "comments_locked",
                "updated_at",
            ]
        )
    elif moment.status == Moment.Status.PENDING:
        moment.status = Moment.Status.REJECTED
        moment.reviewed_by = operator if getattr(operator, "is_authenticated", False) else None
        moment.reviewed_at = now
        moment.review_note = note
        moment.save(
            update_fields=[
                "status",
                "reviewed_by",
                "reviewed_at",
                "review_note",
                "updated_at",
            ]
        )


def apply_moment_ai_review(instance, target_type):
    if isinstance(instance, Moment) and instance.images.filter(
        status__in=[MomentImage.Status.PENDING, MomentImage.Status.REJECTED]
    ).exists():
        return None
    record = apply_ai_moderation_to_pending(instance, target_type)
    if record and getattr(record, "decision", "") == AIModerationRecord.Decision.APPROVE:
        if isinstance(instance, MomentComment):
            refresh_moment_counts(instance.moment_id)
    elif record and isinstance(instance, (Moment, MomentComment)):
        update_fields = []
        if hasattr(instance, "last_ai_summary"):
            instance.last_ai_summary = record.summary
            update_fields.append("last_ai_summary")
        if hasattr(instance, "last_ai_risk_level"):
            instance.last_ai_risk_level = record.risk_level
            update_fields.append("last_ai_risk_level")
        if update_fields:
            update_fields.append("updated_at")
            instance.save(update_fields=update_fields)
    return record


class HealthCheckView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        request_id = getattr(request, "request_id", "")
        database_ok = False
        storage_ok = False
        media_ok = False
        frontend_ok = False

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            database_ok = True
        except Exception:
            logging.getLogger("django.request").exception(
                "Health check database probe failed request_id=%s", request_id
            )

        try:
            media_root = Path(settings.MEDIA_ROOT).resolve()
            disk_target = (
                media_root if media_root.exists() else Path(settings.BASE_DIR).resolve()
            )
            free_mb = int(shutil.disk_usage(disk_target).free / 1024 / 1024)
            storage_ok = free_mb >= int(
                getattr(settings, "HEALTH_MIN_DISK_FREE_MB", 0)
            )
            media_ok = (
                media_root.exists()
                and media_root.is_dir()
                and os.access(media_root, os.W_OK)
            )
            serve_frontend = bool(getattr(settings, "SERVE_FRONTEND", False))
            frontend_index = (
                Path(getattr(settings, "FRONTEND_DIST_DIR", "")) / "index.html"
            )
            frontend_ok = (not serve_frontend) or frontend_index.is_file()
        except Exception:
            logging.getLogger("django.request").exception(
                "Health check filesystem probe failed request_id=%s", request_id
            )

        is_ready = database_ok and storage_ok and media_ok and frontend_ok
        if not is_ready:
            logging.getLogger("django.request").warning(
                "Health readiness probe failed request_id=%s "
                "database_ok=%s storage_ok=%s media_ok=%s frontend_ok=%s",
                request_id,
                database_ok,
                storage_ok,
                media_ok,
                frontend_ok,
            )
        return Response(
            {"status": "ok" if is_ready else "degraded", "request_id": request_id},
            status=(
                status.HTTP_200_OK
                if is_ready
                else status.HTTP_503_SERVICE_UNAVAILABLE
            ),
        )


class CaptchaPublicConfigView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        return Response(get_public_captcha_config())


GLOBAL_SEARCH_SCOPES = {
    "all",
    "wiki",
    "qa",
    "tricks",
    "competitions",
    "docs",
    "moments",
    "admin",
}
GLOBAL_SEARCH_SCOPE_ALIASES = {
    "article": "wiki",
    "articles": "wiki",
    "question": "qa",
    "questions": "qa",
    "answer": "qa",
    "answers": "qa",
    "trick": "tricks",
    "competition": "competitions",
    "announcement": "docs",
    "announcements": "docs",
    "page": "docs",
    "pages": "docs",
    "moment": "moments",
    "user": "admin",
    "users": "admin",
    "report": "admin",
    "reports": "admin",
    "deleted": "admin",
}


def normalize_global_search_scope(value):
    scope = str(value or "all").strip().lower()
    scope = GLOBAL_SEARCH_SCOPE_ALIASES.get(scope, scope)
    return scope if scope in GLOBAL_SEARCH_SCOPES else "all"


def normalize_global_search_limit(value):
    try:
        limit = int(value)
    except (TypeError, ValueError):
        limit = 6
    return min(max(limit, 1), 12)


def split_global_search_terms(value):
    text = str(value or "").strip()
    if not text:
        return []
    season, text = split_season(text)
    return ([season] if season else []) + [
        term
        for term in re.split(r"[\s\u3000,.;:!?()\[\]{}<>\"'，。；：！？（）【】、/\\|+-]+", text)
        if term
    ]


def build_global_search_query(value, fields, *, id_field="pk"):
    # Keep the number and width of leading-wildcard predicates bounded even if
    # this helper is reused without the API-level validation below.
    terms = [term[:40] for term in split_global_search_terms(value)[:3]]
    if not terms:
        return Q(pk__in=[]) if str(value or "").strip() else Q()

    query = Q()
    for term in terms:
        term_query = Q()
        for field in fields:
            term_query |= Q(**{f"{field}__icontains": term})
        if id_field and term.isdecimal() and len(term) <= 18:
            term_query |= Q(**{id_field: int(term)})
        query &= term_query
    return query


def plain_text_excerpt(value, *, limit=140):
    text = str(value or "")
    if not text:
        return ""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[#>*_`~\-\[\](){}]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return f"{text[:limit].rstrip()}..."


def search_excerpt(summary, body, query):
    """Show the matching passage, not the beginning of a Markdown table."""
    terms = split_global_search_terms(query)[:3]
    short = plain_text_excerpt(summary)
    if short and all(term.casefold() in short.casefold() for term in terms):
        return short
    body = str(body or "")
    for term in sorted(terms, key=len, reverse=True):
        match = re.search(re.escape(term), body, re.IGNORECASE)
        if not match:
            continue
        start = max(body.rfind("\n", 0, match.start()) + 1, match.start() - 44)
        fragment = body[start:match.end() + 180].split("\n", 1)[0]
        excerpt = plain_text_excerpt(" · ".join(part.strip() for part in fragment.split("|") if part.strip()))
        if excerpt:
            return excerpt
    return short or plain_text_excerpt(body)


def public_author_payload(user):
    if not user:
        return None
    return {
        "id": getattr(user, "id", None),
        "username": get_public_username(user),
        "role": getattr(user, "role", ""),
    }


def mask_email_for_search(value):
    email = str(value or "").strip()
    if "@" not in email:
        return email
    name, domain = email.split("@", 1)
    if not name:
        return f"***@{domain}"
    if len(name) <= 2:
        masked_name = f"{name[:1]}***"
    else:
        masked_name = f"{name[:1]}***{name[-1:]}"
    return f"{masked_name}@{domain}"


def build_global_search_item(
    *,
    item_type,
    item_type_label,
    item_id,
    title,
    summary="",
    url="",
    status_value="",
    status_label="",
    author=None,
    created_at=None,
    updated_at=None,
    meta=None,
    location_label="",
):
    return {
        "type": item_type,
        "type_label": item_type_label,
        "id": item_id,
        "title": str(title or "").strip() or f"#{item_id}",
        "summary": plain_text_excerpt(summary),
        "url": url,
        "status": status_value,
        "status_label": status_label or status_value,
        "author": public_author_payload(author),
        "created_at": created_at.isoformat() if created_at else None,
        "updated_at": updated_at.isoformat() if updated_at else None,
        "location_label": location_label,
        "meta": meta or {},
    }


def build_count_summary_item(key, label, count, url="", severity="normal"):
    return {
        "key": key,
        "label": label,
        "count": int(count or 0),
        "url": url,
        "severity": severity,
    }


def summarize_status_counts(queryset, field="status"):
    return {item[field]: item["count"] for item in queryset.values(field).annotate(count=Count("id"))}


def build_profile_summaries(user):
    qa_enabled = is_qa_module_enabled()
    phone = get_phone_verification(user)
    phone_verified = bool(phone and phone.status == PhoneVerification.Status.VERIFIED)

    moment_counts = summarize_status_counts(Moment.objects.filter(author=user))
    moment_comment_counts = summarize_status_counts(MomentComment.objects.filter(author=user))
    trick_counts = summarize_status_counts(TrickEntry.objects.filter(author=user))
    revision_counts = summarize_status_counts(RevisionProposal.objects.filter(proposer=user))
    question_counts = summarize_status_counts(Question.objects.filter(author=user)) if qa_enabled else {}
    answer_counts = summarize_status_counts(Answer.objects.filter(author=user)) if qa_enabled else {}
    practice_counts = summarize_status_counts(CompetitionPracticeLinkProposal.objects.filter(proposer=user))
    notice_counts = summarize_status_counts(CompetitionNotice.objects.filter(created_by=user))
    schedule_counts = summarize_status_counts(CompetitionScheduleEntry.objects.filter(created_by=user))
    article_count = Article.objects.filter(author=user).count()
    article_comment_count = ArticleComment.objects.filter(author=user).count()
    revision_count = sum(revision_counts.values())
    star_count = ArticleStar.objects.filter(user=user).count()
    issue_count = IssueTicket.objects.filter(author=user).count()

    pending_revisions = revision_counts.get(RevisionProposal.Status.PENDING, 0)
    pending_tricks = trick_counts.get(TrickEntry.Status.PENDING, 0)
    pending_questions = question_counts.get(Question.Status.PENDING, 0)
    pending_answers = answer_counts.get(Answer.Status.PENDING, 0)
    pending_moments = moment_counts.get(Moment.Status.PENDING, 0)
    pending_moment_comments = moment_comment_counts.get(MomentComment.Status.PENDING, 0)
    pending_practice = practice_counts.get(CompetitionPracticeLinkProposal.Status.PENDING, 0)
    pending_notices = notice_counts.get(CompetitionNotice.Status.PENDING, 0)

    rejected_content = (
        moment_counts.get(Moment.Status.REJECTED, 0)
        + moment_comment_counts.get(MomentComment.Status.REJECTED, 0)
        + trick_counts.get(TrickEntry.Status.REJECTED, 0)
        + question_counts.get(Question.Status.HIDDEN, 0)
        + answer_counts.get(Answer.Status.HIDDEN, 0)
    )
    rejected_competition = (
        practice_counts.get(CompetitionPracticeLinkProposal.Status.REJECTED, 0)
        + notice_counts.get(CompetitionNotice.Status.REJECTED, 0)
        + schedule_counts.get(CompetitionScheduleEntry.Status.REJECTED, 0)
    )

    todo_items = [
        build_count_summary_item(
            key="phone_verification",
            label="手机号验证",
            count=0 if phone_verified else 1,
            url="/profile/security",
            severity="warning",
        ),
        build_count_summary_item(
            key="pending_moments",
            label="待审核动态",
            count=pending_moments + pending_moment_comments,
            url="/profile/published",
        ),
        build_count_summary_item(
            key="pending_tricks",
            label="待审核 Trick",
            count=pending_tricks,
            url="/profile/published",
        ),
        build_count_summary_item(
            key="pending_revisions",
            label="待审核修订",
            count=pending_revisions,
            url="/profile/wiki",
        ),
        build_count_summary_item(
            key="pending_qa",
            label="待审核问答",
            count=pending_questions + pending_answers,
            url="/profile/published",
        ),
        build_count_summary_item(
            key="pending_competition",
            label="待审核赛事协作",
            count=pending_practice + pending_notices + schedule_counts.get("pending", 0),
            url="/profile/learning",
        ),
        build_count_summary_item(
            key="rejected_competition", label="未通过的赛事投稿", count=rejected_competition,
            url="/profile/learning", severity="warning",
        ),
        build_count_summary_item(
            key="rejected_revisions", label="未通过的修订",
            count=revision_counts.get(RevisionProposal.Status.REJECTED, 0),
            url="/profile/wiki", severity="warning",
        ),
        build_count_summary_item(
            key="rejected_content",
            label="需处理驳回内容",
            count=rejected_content,
            url="/profile/published",
            severity="warning",
        ),
    ]

    creation_groups = [
        {
            "key": "moments",
            "label": "动态与评论",
            "items": [
                build_count_summary_item(key="moments_published", label="已发布动态", count=moment_counts.get(Moment.Status.PUBLISHED, 0), url="/profile/published"),
                build_count_summary_item(key="moments_pending", label="待审核动态", count=pending_moments, url="/profile/published"),
                build_count_summary_item(key="comments_visible", label="可见评论", count=moment_comment_counts.get(MomentComment.Status.VISIBLE, 0), url="/profile/published"),
                build_count_summary_item(key="comments_pending", label="待审核评论", count=pending_moment_comments, url="/profile/published"),
            ],
        },
        {
            "key": "knowledge",
            "label": "知识贡献",
            "items": [
                build_count_summary_item(key="articles", label="Wiki 文章", count=article_count, url="/profile/wiki"),
                build_count_summary_item(key="article_comments", label="文章评论", count=article_comment_count, url="/profile/published"),
                build_count_summary_item(key="tricks_approved", label="已通过 Trick", count=trick_counts.get(TrickEntry.Status.APPROVED, 0), url="/profile/published"),
                build_count_summary_item(key="tricks_pending", label="待审核 Trick", count=pending_tricks, url="/profile/published"),
                build_count_summary_item(key="revisions_total", label="提交修订", count=revision_count, url="/profile/wiki"),
                build_count_summary_item(key="revisions_pending", label="待审核修订", count=pending_revisions, url="/profile/wiki"),
                build_count_summary_item(key="trick_score", label="Trick 贡献值", count=get_trick_contribution_score(user), url="/profile/published"),
            ],
        },
        {
            "key": "qa",
            "label": "问答",
            "items": [
                build_count_summary_item(key="questions_open", label="公开问题", count=question_counts.get(Question.Status.OPEN, 0), url="/profile/published"),
                build_count_summary_item(key="questions_pending", label="待审核问题", count=pending_questions, url="/profile/published"),
                build_count_summary_item(key="answers_visible", label="可见回答", count=answer_counts.get(Answer.Status.VISIBLE, 0), url="/profile/published"),
                build_count_summary_item(key="answers_pending", label="待审核回答", count=pending_answers, url="/profile/published"),
            ],
        },
        {
            "key": "competition",
            "label": "赛事协作",
            "items": [
                build_count_summary_item(key="practice_pending", label="待审赛事资料申请", count=pending_practice, url="/profile/learning"),
                build_count_summary_item(key="practice_approved", label="已通过赛事资料申请", count=practice_counts.get(CompetitionPracticeLinkProposal.Status.APPROVED, 0), url="/profile/learning"),
                build_count_summary_item(key="schedules_pending", label="待审赛程", count=schedule_counts.get("pending", 0), url="/profile/learning"),
                build_count_summary_item(key="schedules_approved", label="已通过赛程", count=schedule_counts.get("approved", 0), url="/profile/learning"),
                build_count_summary_item(key="notices_pending", label="待审公告", count=pending_notices, url="/profile/learning"),
                build_count_summary_item(key="notices_approved", label="已通过公告", count=notice_counts.get(CompetitionNotice.Status.APPROVED, 0), url="/profile/learning"),
            ],
        },
        {
            "key": "collection_feedback",
            "label": "收藏与反馈",
            "items": [
                build_count_summary_item(key="stars", label="收藏条目", count=star_count, url="/profile/stars"),
                build_count_summary_item(key="issues", label="反馈工单", count=issue_count, url="/profile/feedback"),
            ],
        },
    ]
    if not qa_enabled:
        todo_items = [item for item in todo_items if item["key"] != "pending_qa"]
        creation_groups = [group for group in creation_groups if group["key"] != "qa"]

    return {
        "todo_summary": {
            "total": sum(item["count"] for item in todo_items),
            "items": todo_items,
        },
        "creation_summary": {
            "groups": creation_groups,
        },
    }


def build_admin_pending_summary():
    qa_enabled = is_qa_module_enabled()
    trick_pending = TrickEntry.objects.filter(
        Q(status=TrickEntry.Status.PENDING)
        | Q(delete_vote_review_status=TrickEntry.DeleteVoteReviewStatus.PENDING)
    ).count()
    items = [
        build_count_summary_item("revisions", "Wiki 修订", RevisionProposal.objects.filter(status=RevisionProposal.Status.PENDING).count(), "/review", "warning"),
        build_count_summary_item("practice", "赛事资料申请", CompetitionPracticeLinkProposal.objects.filter(status=CompetitionPracticeLinkProposal.Status.PENDING).count(), "/review/practice"),
        build_count_summary_item("notices", "赛事公告", CompetitionNotice.objects.filter(status=CompetitionNotice.Status.PENDING).count(), "/review/notices"),
        build_count_summary_item("schedules", "锦标赛", CompetitionScheduleEntry.objects.filter(status=CompetitionScheduleEntry.Status.PENDING).count(), "/review/schedules"),
        build_count_summary_item("tickets", "工单", IssueTicket.objects.filter(status=IssueTicket.Status.PENDING).count(), "/review/tickets"),
        build_count_summary_item("comments", "文章评论", ArticleComment.objects.filter(status=ArticleComment.Status.PENDING).count(), "/review/comments"),
        build_count_summary_item("moments", "动态帖子", Moment.objects.filter(status=Moment.Status.PENDING).count(), "/review/moments", "warning"),
        build_count_summary_item("moment_comments", "动态评论", MomentComment.objects.filter(status=MomentComment.Status.PENDING).count(), "/review/moment-comments"),
        build_count_summary_item("moment_reports", "动态举报", MomentReport.objects.filter(status=MomentReport.Status.PENDING).count(), "/review/moment-reports", "danger"),
        build_count_summary_item("moment_images", "待审图片", MomentImage.objects.filter(status=MomentImage.Status.PENDING).count(), "/manage/moments", "warning"),
        build_count_summary_item("tricks", "Trick 审核", trick_pending, "/review/tricks", "warning"),
        build_count_summary_item("questions", "问题", Question.objects.filter(status=Question.Status.PENDING).count(), "/review/questions"),
        build_count_summary_item("answers", "回答", Answer.objects.filter(status=Answer.Status.PENDING).count(), "/review/answers"),
        build_count_summary_item("phone", "手机号验证", PhoneVerification.objects.filter(status=PhoneVerification.Status.PENDING).count(), "/manage/moments"),
    ]
    if not qa_enabled:
        items = [item for item in items if item["key"] not in {"questions", "answers"}]
    return {
        "total": sum(item["count"] for item in items),
        "items": items,
    }


# Search summaries need public display fields, not full joined account records.
_SEARCH_BASE = ("id", "created_at", "updated_at")
_SEARCH_AUTHOR = ("author__username", "author__role")
_SEARCH_CREATOR = ("created_by__username", "created_by__role")


class GlobalSearchView(APIView):
    permission_classes = [AllowAny]

    def get_throttles(self):
        if self.request.user and self.request.user.is_authenticated:
            return [GlobalSearchUserRateThrottle()]
        return [GlobalSearchAnonRateThrottle()]

    def _build_group(self, *, key, label, queryset, mapper, limit):
        source, = SEARCH_SOURCES[key]
        results = [mapper(item) for item in queryset[self.window.take(source, limit)]]
        return self.window.payload(key, label, results, limit)

    @staticmethod
    def _quick_answer(query, scope="all"):
        if scope in ("all", "competitions"):
            event = calendar_answer(query)
            if event or scope == "competitions":
                return event
        action = site_direction(query)
        if action:
            return {"kind": "navigation", "title": action.title, "text": action.answer, "url": action.url}
        definition = lookup_definition(query)
        if definition:
            return {
                "kind": "glossary",
                "title": definition.term,
                "text": definition.description,
                "source": definition.title,
                "url": f"/wiki/{definition.article_id}?" + urlencode({"term": definition.term}),
            }
        return None

    def _wiki_group(self, query, limit):
        queryset = (
            Article.objects.select_related("category", "author")
            .only(
                "title", "summary", "content_md", "status", "view_count", "category__name", *_SEARCH_AUTHOR,
                *_SEARCH_BASE,
            )
            .filter(status=Article.Status.PUBLISHED, category__is_visible=True)
            .filter(build_global_search_query(query, ["title", "summary", "content_md"]))
            .order_by("display_order", "id")
        )
        return self._build_group(
            key="wiki",
            label="竞赛 Wiki",
            queryset=queryset,
            limit=limit,
            mapper=lambda item: build_global_search_item(
                item_type="article",
                item_type_label="文章",
                item_id=item.id,
                title=item.title,
                summary=search_excerpt(item.summary, item.content_md, query),
                url=f"/wiki/{item.id}",
                status_value=item.status,
                status_label="已发布",
                author=item.author,
                created_at=item.created_at,
                updated_at=item.updated_at,
                location_label=f"竞赛 Wiki / {getattr(item.category, 'name', '') or '未分类'}",
                meta={
                    "category": getattr(item.category, "name", "") or "",
                    "views": item.view_count,
                },
            ),
        )

    def _qa_group(self, query, limit):
        question_query = build_global_search_query(query, ["title", "content_md"])
        answer_query = build_global_search_query(query, ["content_md"])
        public_question_statuses = [Question.Status.OPEN, Question.Status.CLOSED]
        questions = (
            Question.objects.select_related("author")
            .only("title", "content_md", "status", *_SEARCH_AUTHOR, *_SEARCH_BASE)
            .annotate(answers_count=Count("answers"))
            .filter(status__in=public_question_statuses)
            .filter(question_query)
            .order_by("-updated_at", "-id")[self.window.take("question", limit)]
        )
        answers = (
            Answer.objects.select_related("author", "question")
            .only("question__title", "content_md", "status", *_SEARCH_AUTHOR, *_SEARCH_BASE)
            .filter(
                status=Answer.Status.VISIBLE,
                question__status__in=public_question_statuses,
            )
            .filter(answer_query)
            .order_by("-updated_at", "-id")[self.window.take("answer", limit)]
        )
        results = []
        for item in questions:
            results.append(
                build_global_search_item(
                    item_type="question",
                    item_type_label="问题",
                    item_id=item.id,
                    title=item.title,
                    summary=item.content_md,
                    url=f"/questions?question={item.id}",
                    status_value=item.status,
                    status_label="已开放" if item.status == Question.Status.OPEN else "已关闭",
                    author=item.author,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="问答 / 问题",
                    meta={"answers": getattr(item, "answers_count", 0)},
                )
            )
        for item in answers:
            results.append(
                build_global_search_item(
                    item_type="answer",
                    item_type_label="回答",
                    item_id=item.id,
                    title=f"回答：{getattr(item.question, 'title', '') or f'问题 #{item.question_id}'}",
                    summary=item.content_md,
                    url=f"/questions?question={item.question_id}",
                    status_value=item.status,
                    status_label="可见",
                    author=item.author,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="问答 / 回答",
                    meta={"question_id": item.question_id},
                )
            )
        results.sort(
            key=lambda item: item.get("updated_at") or item.get("created_at") or "",
            reverse=True,
        )
        return self.window.payload(
            key="qa",
            label="问答",
            results=results,
            limit=limit,
        )

    def _tricks_group(self, query, limit):
        queryset = (
            TrickEntry.objects.select_related("author")
            .only("title", "content_md", "status", "keywords_text", *_SEARCH_AUTHOR, *_SEARCH_BASE)
            .prefetch_related("terms")
            .filter(status=TrickEntry.Status.APPROVED)
            .filter(build_global_search_query(query, ["title", "content_md", "keywords_text"]))
            .order_by("-updated_at", "-id")
        )
        return self._build_group(
            key="tricks",
            label="竞赛技巧",
            queryset=queryset,
            limit=limit,
            mapper=lambda item: build_global_search_item(
                item_type="trick",
                item_type_label="技巧",
                item_id=item.id,
                title=item.title,
                summary=search_excerpt("", item.content_md, query),
                url=f"/competitions?tab=tricks&trick={item.id}",
                status_value=item.status,
                status_label="已通过",
                author=item.author,
                created_at=item.created_at,
                updated_at=item.updated_at,
                location_label="赛事资料 / 竞赛技巧",
                meta={
                    "keywords": item.keywords_text,
                    "terms": [term.name for term in item.terms.all()[:4]],
                },
            ),
        )

    def _competitions_group(self, query, limit):
        results = []
        notice_query = build_global_search_query(query, ["title", "content_md"])
        schedule_query = build_global_search_query(
            query,
            [
                "competition_type",
                "location",
                "qq_group",
                "announcement__title",
            ],
        )
        calendar_query = build_global_search_query(
            query,
            ["title", "organizer", "source_id"],
        )

        notices = (
            CompetitionNotice.objects.select_related("created_by")
            .only("title", "content_md", "status", "series", "stage", "year", *_SEARCH_CREATOR, *_SEARCH_BASE)
            .filter(
                is_visible=True,
                status=CompetitionNotice.Status.APPROVED,
                revision_of__isnull=True,
            )
            .filter(notice_query)
            .order_by("-updated_at", "-id")[self.window.take("competition_notice", limit)]
        )
        for item in notices:
            results.append(
                build_global_search_item(
                    item_type="competition_notice",
                    item_type_label="赛事公告",
                    item_id=item.id,
                    title=item.title,
                    summary=item.content_md,
                    url=f"/competitions?tab=notice&notice={item.id}",
                    status_value=item.status,
                    status_label="已通过",
                    author=item.created_by,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="赛事资料 / 赛事公告",
                    meta={"series": item.series, "year": item.year, "stage": item.stage},
                )
            )

        schedules = (
            CompetitionScheduleEntry.objects.select_related("created_by")
            .only(
                "competition_type", "competition_time_range", "location", "status", "event_date", *_SEARCH_CREATOR,
                *_SEARCH_BASE,
            )
            .filter(status=CompetitionScheduleEntry.Status.APPROVED)
            .filter(
                Q(announcement__isnull=True)
                | Q(
                    announcement__is_visible=True,
                    announcement__status=CompetitionNotice.Status.APPROVED,
                )
            )
            .filter(schedule_query)
            .order_by("-updated_at", "-id")[self.window.take("competition_schedule", limit)]
        )
        for item in schedules:
            results.append(
                build_global_search_item(
                    item_type="competition_schedule",
                    item_type_label="赛事日程",
                    item_id=item.id,
                    title=item.competition_type,
                    summary=f"{item.location or ''} {item.competition_time_range or ''}",
                    url=f"/competitions?tab=schedule&schedule={item.id}",
                    status_value=item.status,
                    status_label="已通过",
                    author=item.created_by,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="赛事资料 / 线下赛程",
                    meta={"event_date": item.event_date.isoformat() if item.event_date else ""},
                )
            )

        practices = (
            contest_catalog(CompetitionPracticeLink.objects.select_related("created_by"), query)
            .only(
                "short_name", "official_name", "practice_links_note", "series", "year", "stage",
                "official_url", "event_date", "event_date_text", "organizer", "practice_links",
                "source_key", "source_section", *_SEARCH_CREATOR, *_SEARCH_BASE,
            )
            .order_by("-updated_at", "-id")[self.window.take("practice_link", limit)]
        )
        for item in practices:
            reference = reference_for(item)
            summary = item.official_name.partition("\n")[0] or item.practice_links_note
            if reference:
                summary = reference.get("explanation") or f"{reference['label']} · {summary}"
                if reference["kind"] == "review":
                    summary = f"资料待核对 · {summary}"
            results.append(
                build_global_search_item(
                    item_type="practice_link",
                    item_type_label="赛事资料",
                    item_id=item.id,
                    title=practice_title(item),
                    summary=summary,
                    url=f"/competitions?tab=practice&practice={item.id}",
                    status_value="published",
                    status_label="已发布",
                    author=item.created_by,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="赛事资料 / 历年赛事",
                    meta={"year": item.year, "series": item.series, "stage": item.stage},
                )
            )

        calendar_events = list(
            filter_visible_competition_calendar_events(CompetitionCalendarEvent.objects.all())
            .only("title", "organizer", "source_site", "start_time", "end_time", *_SEARCH_BASE)
            .filter(calendar_query)
            .order_by("-updated_at", "-id")[self.window.take("competition_calendar", limit)]
        )
        calendar = calendar_key() if calendar_events else None
        for item in (calendar_events if calendar else ()):
            results.append(
                build_global_search_item(
                    item_type="competition_calendar",
                    item_type_label="线上赛历",
                    item_id=item.id,
                    title=item.title,
                    summary=item.organizer,
                    url=calendar_url(calendar, item),
                    status_value="visible",
                    status_label="可见",
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="赛事资料 / 线上赛历",
                    meta={
                        "source": item.get_source_site_display(),
                        "start_time": item.start_time.isoformat() if item.start_time else "",
                        "end_time": item.end_time.isoformat() if item.end_time else "",
                    },
                )
            )

        results.sort(
            key=lambda item: item.get("updated_at") or item.get("created_at") or "",
            reverse=True,
        )
        return self.window.payload(
            key="competitions",
            label="赛事资料",
            results=results,
            limit=limit,
        )

    def _docs_group(self, query, limit):
        results = []
        page_query = build_global_search_query(query, ["title", "description", "content_md"])
        announcement_query = build_global_search_query(query, ["title", "content_md"])
        link_query = build_global_search_query(query, ["name", "description", "url"])
        pages = (
            ExtensionPage.objects.only("title", "description", "content_md", "slug", *_SEARCH_BASE).filter(
                is_enabled=True,
                access_level=ExtensionPage.AccessLevel.PUBLIC,
            )
            .filter(page_query)
            .order_by("-updated_at", "-id")[self.window.take("page", limit)]
        )
        for item in pages:
            results.append(
                build_global_search_item(
                    item_type="page",
                    item_type_label="文档页",
                    item_id=item.id,
                    title=item.title,
                    summary=item.description or item.content_md,
                    url=f"/extra/{item.slug}",
                    status_value="enabled",
                    status_label="已启用",
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="文档页",
                    meta={"slug": item.slug},
                )
            )

        announcements = (
            Announcement.objects.active()
            .select_related("created_by")
            .only("title", "content_md", "priority", *_SEARCH_CREATOR, *_SEARCH_BASE)
            .filter(target_audience=Announcement.TargetAudience.ALL)
            .filter(announcement_query)
            .order_by("-updated_at", "-id")[self.window.take("announcement", limit)]
        )
        for item in announcements:
            results.append(
                build_global_search_item(
                    item_type="announcement",
                    item_type_label="公告",
                    item_id=item.id,
                    title=item.title,
                    summary=item.content_md,
                    url=f"/announcements?announcement={item.id}",
                    status_value="published",
                    status_label="已发布",
                    author=item.created_by,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="文档与公告 / 站内公告",
                    meta={"priority": item.priority},
                )
            )

        friendly_links = (
            FriendlyLink.objects.select_related("created_by")
            .only("name", "description", "url", *_SEARCH_CREATOR, *_SEARCH_BASE)
            .filter(is_enabled=True)
            .filter(link_query)
            .order_by("-updated_at", "-id")[self.window.take("friendly_link", limit)]
        )
        for item in friendly_links:
            results.append(
                build_global_search_item(
                    item_type="friendly_link",
                    item_type_label="友情链接",
                    item_id=item.id,
                    title=item.name,
                    summary=item.description,
                    url="/extra/about?doc=friendly-links",
                    status_value="enabled",
                    status_label="已启用",
                    author=item.created_by,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="文档 / 友情链接",
                    meta={"url": item.url},
                )
            )

        results.sort(
            key=lambda item: item.get("updated_at") or item.get("created_at") or "",
            reverse=True,
        )
        return self.window.payload(
            key="docs",
            label="文档与公告",
            results=results,
            limit=limit,
        )

    def _moments_group(self, query, limit):
        queryset = (
            Moment.objects.select_related("author")
            .only(
                "content", "status", "like_count", "comment_count", "is_featured", *_SEARCH_AUTHOR,
                *_SEARCH_BASE,
            )
            .filter(status=Moment.Status.PUBLISHED)
            .filter(build_global_search_query(query, ["content", "author__username"]))
            .order_by("-published_at", "-created_at", "-id")
        )
        return self._build_group(
            key="moments",
            label="动态",
            queryset=queryset,
            limit=limit,
            mapper=lambda item: build_global_search_item(
                item_type="moment",
                item_type_label="动态",
                item_id=item.id,
                title=f"动态 #{item.id}",
                summary=item.content,
                url=f"/moments?moment={item.id}",
                status_value=item.status,
                status_label="已发布",
                author=item.author,
                created_at=item.created_at,
                updated_at=item.updated_at,
                location_label="动态 / 动态详情",
                meta={
                    "likes": item.like_count,
                    "comments": item.comment_count,
                    "featured": item.is_featured,
                },
            ),
        )

    def _admin_group(self, query, limit):
        results = []
        user_query = build_global_search_query(
            query,
            [
                "username",
                "email",
                "school_name",
                "phone_verification__phone_masked",
                "phone_verification__phone_last4",
            ],
        )
        report_query = build_global_search_query(
            query,
            [
                "description",
                "reporter__username",
                "target_author__username",
                "moment__content",
                "comment__content",
            ],
        )
        archive_query = build_global_search_query(
            query,
            [
                "title",
                "summary",
                "content_md",
                "original_author_name",
                "deleted_by_name",
            ],
        )

        users = (
            User.objects.select_related("phone_verification")
            .only(
                "id", "username", "email", "role", "school_name", "date_joined",
                "last_login", "is_active", "is_banned", "phone_verification__phone_masked",
            )
            .exclude(username=DELETED_USER_PLACEHOLDER_USERNAME)
            .filter(user_query)
            .order_by(Coalesce("last_login", "date_joined").desc(), "-id")[self.window.take("user", limit)]
        )
        for item in users:
            phone = getattr(getattr(item, "phone_verification", None), "phone_masked", "") or ""
            results.append(
                build_global_search_item(
                    item_type="user",
                    item_type_label="用户",
                    item_id=item.id,
                    title=item.username,
                    summary=" / ".join(
                        part
                        for part in [
                            mask_email_for_search(item.email),
                            item.school_name,
                            phone,
                        ]
                        if part
                    ),
                    url=f"/manage/users?user={item.id}",
                    status_value="active" if item.is_active else "inactive",
                    status_label="可登录" if item.is_active else "已禁用",
                    created_at=item.date_joined,
                    updated_at=getattr(item, "last_login", None),
                    location_label="管理台 / 用户管理",
                    meta={
                        "role": item.role,
                        "is_banned": item.is_banned,
                        "phone": phone,
                    },
                )
            )

        reports = (
            MomentReport.objects.select_related("reporter", "moment", "comment")
            .only(
                "reason", "description", "status", "target_type", "reporter__username", "reporter__role",
                "moment__content", "comment__content", *_SEARCH_BASE,
            )
            .filter(report_query)
            .order_by("-updated_at", "-id")[self.window.take("moment_report", limit)]
        )
        for item in reports:
            target_id = item.moment_id or item.comment_id or item.id
            results.append(
                build_global_search_item(
                    item_type="moment_report",
                    item_type_label="动态举报",
                    item_id=item.id,
                    title=f"举报 #{item.id} · {item.get_reason_display()}",
                    summary=item.description
                    or getattr(item.moment, "content", "")
                    or getattr(item.comment, "content", ""),
                    url=f"/review/moment-reports?report={item.id}",
                    status_value=item.status,
                    status_label=item.get_status_display(),
                    author=item.reporter,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="审核台 / 动态举报",
                    meta={"target_type": item.target_type, "target_id": target_id},
                )
            )

        archives = (
            DeletedContentArchive.objects.select_related("original_author")
            .only(
                "title", "summary", "content_md", "target_type", "target_id", "delete_action",
                "deleted_by_name", "original_author__username", "original_author__role",
                *_SEARCH_BASE,
            )
            .filter(archive_query)
            .order_by("-updated_at", "-id")[self.window.take("deleted_archive", limit)]
        )
        for item in archives:
            results.append(
                build_global_search_item(
                    item_type="deleted_archive",
                    item_type_label="删除归档",
                    item_id=item.id,
                    title=item.title or item.summary or f"{item.target_type} #{item.target_id or '-'}",
                    summary=item.summary or item.content_md,
                    url=f"/manage/deleted-content?archive={item.id}",
                    status_value=item.delete_action,
                    status_label=item.get_delete_action_display(),
                    author=item.original_author,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    location_label="管理台 / 删除内容归档",
                    meta={
                        "target_type": item.target_type,
                        "target_id": item.target_id,
                        "deleted_by": item.deleted_by_name,
                    },
                )
            )

        results.sort(
            key=lambda item: item.get("updated_at") or item.get("created_at") or "",
            reverse=True,
        )
        return self.window.payload(
            key="admin",
            label="管理内容",
            results=results,
            limit=limit,
        )

    def get(self, request):
        query = str(
            request.query_params.get("q")
            or request.query_params.get("search")
            or ""
        ).strip()
        if len(query) > 120:
            return Response(
                {"detail": "Search query is too long."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        scope = normalize_global_search_scope(request.query_params.get("scope"))
        limit = normalize_global_search_limit(request.query_params.get("limit"))

        self.window = SearchWindow(scope, request.query_params.get("cursor", ""))
        groups = []
        quick_answer = None
        query_terms = split_global_search_terms(query)
        if query_terms and scope in ("all", "wiki", "competitions") and not self.window.offsets:
            quick_answer = self._quick_answer(query, scope)
        if quick_answer and quick_answer["kind"] == "calendar" and (
            time_question(query) or not quick_answer["events"]
        ):
            # Full-text substring results could suggest ABC 491 for a missing ABC 49.
            query_terms = []
        if len(query_terms) > 3 or any(len(term) > 40 for term in query_terms):
            # An exact public lookup can be answered without full-text scans.
            # Do not run the user's long text against any full-text groups.
            if not quick_answer or quick_answer["kind"] not in ("glossary", "calendar"):
                return Response(
                    {"detail": "Search query is too complex."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            query_terms = []
        if query_terms:
            public_scopes = ["wiki", "tricks", "competitions", "docs"]
            if is_qa_module_enabled():
                public_scopes.insert(1, "qa")
            allowed_scopes = set(public_scopes)
            if request.user and request.user.is_authenticated:
                allowed_scopes.add("moments")
            if is_manager(request.user):
                allowed_scopes.add("admin")

            if scope == "all":
                requested_scopes = [item for item in public_scopes if item in allowed_scopes]
                if "moments" in allowed_scopes:
                    requested_scopes.append("moments")
                if "admin" in allowed_scopes:
                    requested_scopes.append("admin")
            elif scope in allowed_scopes:
                requested_scopes = [scope]
            else:
                requested_scopes = []

            builders = {
                "wiki": self._wiki_group,
                "tricks": self._tricks_group,
                "competitions": self._competitions_group,
                "docs": self._docs_group,
                "moments": self._moments_group,
                "admin": self._admin_group,
            }
            if is_qa_module_enabled():
                builders["qa"] = self._qa_group
            seen = set()
            for key in requested_scopes:
                if key in seen or key not in builders:
                    continue
                seen.add(key)
                groups.append(builders[key](query, limit))

        return Response(
            {
                "query": query,
                "scope": scope,
                "limit": limit,
                "is_manager": is_manager(request.user),
                "groups": groups,
                "quick_answer": quick_answer,
                "total": sum(group.get("count", 0) for group in groups),
                "total_is_lower_bound": any(
                    group.get("count_is_lower_bound", False) for group in groups
                ),
            }
        )


def image_upload_limit_response(exc: ImageUploadRateLimitError):
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else {}
    return Response(
        {"code": "image_upload_limited", "detail": exc.public_detail},
        status=status.HTTP_429_TOO_MANY_REQUESTS,
        headers=headers,
    )


class ImageUploadView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    # Keep SVG disabled to reduce XSS surface.
    allowed_content_types = {
        "image/jpeg",
        "image/png",
        "image/webp",
    }
    allowed_extensions = {".jpg", ".jpeg", ".png", ".webp"}
    max_bytes = 8 * 1024 * 1024

    def post(self, request):
        if not is_manager(request.user):
            return Response(
                {
                    "detail": "Only admins can upload images to the server. Please use external Markdown image links."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        data = verified_business_data(
            request,
            scene="upload_image",
            target=captcha_target("user", getattr(request.user, "id", "")),
        )

        serializer = ImageUploadSerializer(
            data=data,
            context={
                "max_bytes": self.max_bytes,
                "allowed_extensions": self.allowed_extensions,
                "allowed_content_types": self.allowed_content_types,
            },
        )
        serializer.is_valid(raise_exception=True)

        image = serializer.validated_data["image"]
        try:
            enforce_image_upload_rate_limit(
                request=request,
                user=request.user,
                purpose="admin-image-upload",
                upload_count=1,
                upload_bytes=int(getattr(image, "size", 0) or 0),
            )
        except ImageUploadRateLimitError as exc:
            return image_upload_limit_response(exc)
        except ValueError:
            return Response({"detail": "图片上传受限，请稍后再试。"}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        try:
            normalized = normalize_uploaded_image(
                image,
                allowed_extensions=self.allowed_extensions,
                allowed_content_types=self.allowed_content_types,
                max_bytes=self.max_bytes,
                max_pixels=int(getattr(settings, "IMAGE_UPLOAD_MAX_PIXELS", 12 * 1024 * 1024)),
                max_width=int(getattr(settings, "IMAGE_UPLOAD_MAX_WIDTH", 4096)),
                max_height=int(getattr(settings, "IMAGE_UPLOAD_MAX_HEIGHT", 4096)),
            )
        except ImageUploadValidationError as exc:
            return Response({"detail": exc.public_detail}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError:
            return Response({"detail": "图片文件损坏或无法处理。"}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        filename = f"{now:%Y%m%d_%H%M%S}_{uuid4().hex[:10]}{normalized.extension}"
        relative_dir = Path("wiki-uploads") / f"{now:%Y}" / f"{now:%m}"
        storage = FileSystemStorage(
            location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL
        )
        stored_name = storage.save(str(relative_dir / filename), normalized.file)
        public_url = request.build_absolute_uri(storage.url(stored_name))

        moderation = moderate_image_url(public_url, data_id=stored_name)
        if moderation.decision == "reject":
            delete_media_file(stored_name)
            return Response(
                {"detail": moderation.summary or "图片未通过审核。"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        markdown = f"![{Path(image.name or 'image').stem}]({public_url})"
        return Response(
            {
                "url": public_url,
                "markdown": markdown,
                "path": stored_name.replace("\\", "/"),
                "name": Path(image.name or filename).name,
                "size": normalized.size_bytes,
                "moderation_status": moderation.decision,
                "moderation_summary": moderation.summary,
            },
            status=status.HTTP_201_CREATED,
        )


GALLERY_ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}
GALLERY_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
GALLERY_MAX_BYTES = 12 * 1024 * 1024
GALLERY_RECYCLE_RETENTION = timedelta(days=7)


def normalize_media_name(name: str) -> str:
    normalized = str(name or "").replace("\\", "/").strip("/")
    path = PurePosixPath(normalized)
    if not normalized or path.is_absolute() or ".." in path.parts:
        raise ValueError("Invalid media path.")
    return str(path)


def resolve_media_path(name: str) -> tuple[Path, str]:
    relative_name = normalize_media_name(name)
    root = Path(settings.MEDIA_ROOT).resolve()
    target = (root / relative_name).resolve()
    if target != root and root not in target.parents:
        raise ValueError("Invalid media path.")
    return target, relative_name


def unique_media_name(candidate: str) -> str:
    storage = FileSystemStorage(location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL)
    candidate = normalize_media_name(candidate)
    if not storage.exists(candidate):
        return candidate
    path = PurePosixPath(candidate)
    suffix = path.suffix
    stem = path.stem
    parent = str(path.parent).strip(".")
    for _index in range(30):
        next_name = f"{stem}-{uuid4().hex[:8]}{suffix}"
        next_candidate = f"{parent}/{next_name}" if parent else next_name
        if not storage.exists(next_candidate):
            return next_candidate
    return f"{parent}/{uuid4().hex}{suffix}" if parent else f"{uuid4().hex}{suffix}"


def move_media_file(source_name: str, target_name: str) -> str:
    source_path, _source_relative = resolve_media_path(source_name)
    target_relative = unique_media_name(target_name)
    target_path, target_relative = resolve_media_path(target_relative)
    if not source_path.exists():
        raise FileNotFoundError(source_name)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source_path), str(target_path))
    return target_relative.replace("\\", "/")


def delete_media_file(name: str) -> None:
    if not name:
        return
    try:
        target_path, _relative = resolve_media_path(name)
    except ValueError:
        return
    if target_path.exists() and target_path.is_file():
        target_path.unlink()


def purge_expired_gallery_images() -> int:
    expired = list(
        GalleryImage.objects.filter(
            status=GalleryImage.Status.RECYCLED,
            delete_after__isnull=False,
            delete_after__lte=timezone.now(),
        )
    )
    for item in expired:
        delete_media_file(item.image.name)
        item.delete()
    return len(expired)


def build_gallery_folder_slug(name: str) -> str:
    base = slugify(name) or f"gallery-{uuid4().hex[:8]}"
    candidate = base[:120]
    while GalleryImageFolder.objects.filter(slug=candidate).exists():
        candidate = f"{base[:108]}-{uuid4().hex[:8]}"
    return candidate


def get_default_gallery_folder() -> GalleryImageFolder:
    folder, _created = GalleryImageFolder.objects.get_or_create(
        slug="general",
        defaults={
            "name": "默认图库",
            "description": "管理员上传图片的默认目录。",
            "display_order": 100,
            "is_visible": True,
        },
    )
    return folder


def resolve_gallery_upload_folder(folder, folder_name: str = "") -> GalleryImageFolder:
    if folder is not None:
        return folder
    clean_name = str(folder_name or "").strip()
    if not clean_name:
        return get_default_gallery_folder()
    folder, _created = GalleryImageFolder.objects.get_or_create(
        name=clean_name[:120],
        defaults={
            "slug": build_gallery_folder_slug(clean_name),
            "description": "",
            "display_order": 200,
            "is_visible": True,
        },
    )
    return folder


class GalleryImageFolderViewSet(viewsets.ModelViewSet):
    serializer_class = GalleryImageFolderSerializer
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        purge_expired_gallery_images()
        return (
            GalleryImageFolder.objects.annotate(
                active_count=Count(
                    "images",
                    filter=Q(images__status=GalleryImage.Status.ACTIVE),
                    distinct=True,
                ),
                recycled_count=Count(
                    "images",
                    filter=Q(images__status=GalleryImage.Status.RECYCLED),
                    distinct=True,
                ),
            )
            .all()
            .order_by("display_order", "id")
        )


class GalleryImageViewSet(
    ActionThrottleMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = GalleryImageSerializer
    queryset = GalleryImage.objects.select_related("folder", "uploaded_by", "deleted_by").all()
    permission_classes = [AdminOrSuperAdmin]
    throttle_action_classes = {
        "upload": [ContentCreateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
        "bulk_delete": [ContentDeleteRateThrottle],
        "restore": [ContentUpdateRateThrottle],
    }

    def get_queryset(self):
        purge_expired_gallery_images()
        queryset = super().get_queryset()

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(GalleryImage.Status.choices):
            queryset = queryset.filter(status=status_filter)
        elif status_filter != "all" and self.action not in {"destroy", "restore"}:
            queryset = queryset.filter(status=GalleryImage.Status.ACTIVE)

        folder_id = self.request.query_params.get("folder")
        if isinstance(folder_id, str) and folder_id.strip() and folder_id != "all":
            try:
                queryset = queryset.filter(folder_id=int(folder_id))
            except (TypeError, ValueError):
                queryset = queryset.none()

        folder_slug = self.request.query_params.get("folder_slug")
        if folder_slug:
            queryset = queryset.filter(folder__slug=folder_slug.strip())

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(original_name__icontains=token)
                | Q(folder__name__icontains=token)
                | Q(image__icontains=token)
            )

        return queryset.order_by("-created_at", "-id")

    @action(detail=False, methods=["post"], url_path="upload")
    def upload(self, request):
        data = verified_business_data(
            request,
            scene="upload_image",
            target=captcha_target("user", getattr(request.user, "id", "")),
        )
        serializer = GalleryImageUploadSerializer(
            data=data,
            context={
                "max_bytes": GALLERY_MAX_BYTES,
                "allowed_extensions": GALLERY_ALLOWED_EXTENSIONS,
                "allowed_content_types": GALLERY_ALLOWED_CONTENT_TYPES,
            },
        )
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["image"]
        try:
            enforce_image_upload_rate_limit(
                request=request,
                user=request.user,
                purpose="gallery-image-upload",
                upload_count=1,
                upload_bytes=int(getattr(uploaded_file, "size", 0) or 0),
                model_cls=GalleryImage,
            )
        except ImageUploadRateLimitError as exc:
            return image_upload_limit_response(exc)
        except ValueError:
            return Response({"detail": "图片上传受限，请稍后再试。"}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        try:
            normalized = normalize_uploaded_image(
                uploaded_file,
                allowed_extensions=GALLERY_ALLOWED_EXTENSIONS,
                allowed_content_types=GALLERY_ALLOWED_CONTENT_TYPES,
                max_bytes=GALLERY_MAX_BYTES,
                max_pixels=int(getattr(settings, "IMAGE_UPLOAD_MAX_PIXELS", 12 * 1024 * 1024)),
                max_width=int(getattr(settings, "IMAGE_UPLOAD_MAX_WIDTH", 4096)),
                max_height=int(getattr(settings, "IMAGE_UPLOAD_MAX_HEIGHT", 4096)),
            )
        except ImageUploadValidationError as exc:
            return Response({"detail": exc.public_detail}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError:
            return Response({"detail": "图片文件损坏或无法处理。"}, status=status.HTTP_400_BAD_REQUEST)

        folder = resolve_gallery_upload_folder(
            serializer.validated_data.get("folder"),
            serializer.validated_data.get("folder_name", ""),
        )
        item = GalleryImage(
            folder=folder,
            original_name=normalized.original_name,
            content_type=normalized.content_type[:120],
            size_bytes=normalized.size_bytes,
            uploaded_by=request.user,
            status=GalleryImage.Status.ACTIVE,
        )
        item.image.save(normalized.file.name or "image.png", normalized.file, save=True)
        item.original_path = item.image.name
        item.save(update_fields=["original_path", "updated_at"])

        public_url = request.build_absolute_uri(item.image.url)
        moderation = moderate_image_url(public_url, data_id=item.image.name)
        if moderation.decision == "reject":
            delete_media_file(item.image.name)
            item.delete()
            return Response(
                {"detail": moderation.summary or "图片未通过审核。"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            item,
            {"action": "upload_gallery_image", "folder": folder.slug},
        )
        return Response(self.get_serializer(item).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="bulk-delete")
    def bulk_delete(self, request):
        ids = request.data.get("ids")
        if not isinstance(ids, list):
            return Response(
                {"detail": "ids must be a list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        deleted = 0
        for item in self.get_queryset().filter(
            id__in=[value for value in ids if isinstance(value, int) or str(value).isdigit()],
            status=GalleryImage.Status.ACTIVE,
        ):
            self._move_to_recycle(item, request.user)
            deleted += 1
        return Response({"deleted": deleted})

    def destroy(self, request, *args, **kwargs):
        item = self.get_object()
        if item.status == GalleryImage.Status.RECYCLED:
            delete_media_file(item.image.name)
            item_id = item.id
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                item,
                {"action": "purge_gallery_image", "image_id": item_id},
            )
            item.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        self._move_to_recycle(item, request.user)
        return Response(self.get_serializer(item).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        item = self.get_object()
        if item.status != GalleryImage.Status.RECYCLED:
            return Response(
                {"detail": "Only recycled images can be restored."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if item.delete_after and item.delete_after <= timezone.now():
            purge_expired_gallery_images()
            return Response(
                {"detail": "This image has expired and cannot be restored."},
                status=status.HTTP_404_NOT_FOUND,
            )

        target_name = item.original_path or f"gallery/restored/{Path(item.image.name).name}"
        try:
            restored_path = move_media_file(item.image.name, target_name)
        except FileNotFoundError:
            return Response(
                {"detail": "Recycled file is missing."},
                status=status.HTTP_404_NOT_FOUND,
            )

        item.image.name = restored_path
        item.original_path = restored_path
        item.recycled_path = ""
        item.status = GalleryImage.Status.ACTIVE
        item.deleted_at = None
        item.delete_after = None
        item.deleted_by = None
        item.save(
            update_fields=[
                "image",
                "original_path",
                "recycled_path",
                "status",
                "deleted_at",
                "delete_after",
                "deleted_by",
                "updated_at",
            ]
        )
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            item,
            {"action": "restore_gallery_image"},
        )
        return Response(self.get_serializer(item).data)

    @action(detail=False, methods=["post"], url_path="purge-expired")
    def purge_expired(self, request):
        count = purge_expired_gallery_images()
        return Response({"purged": count})

    def _move_to_recycle(self, item: GalleryImage, operator: User) -> GalleryImage:
        now = timezone.now()
        source_name = item.image.name
        suffix = Path(source_name or item.original_name or "").suffix.lower() or ".png"
        recycle_name = f"gallery-recycle/{now:%Y/%m/%d}/{uuid4().hex}{suffix}"
        try:
            recycled_path = move_media_file(source_name, recycle_name)
        except FileNotFoundError:
            recycled_path = unique_media_name(recycle_name)
        item.original_path = item.original_path or source_name
        item.recycled_path = recycled_path
        item.image.name = recycled_path
        item.status = GalleryImage.Status.RECYCLED
        item.deleted_at = now
        item.delete_after = now + GALLERY_RECYCLE_RETENTION
        item.deleted_by = operator
        item.save(
            update_fields=[
                "image",
                "original_path",
                "recycled_path",
                "status",
                "deleted_at",
                "delete_after",
                "deleted_by",
                "updated_at",
            ]
        )
        log_event(
            operator,
            ContributionEvent.EventType.ADMIN,
            item,
            {"action": "recycle_gallery_image"},
        )
        return item


class MomentSettingsViewSet(viewsets.ModelViewSet):
    serializer_class = MomentSettingsSerializer
    queryset = MomentSettings.objects.select_related("updated_by").all()

    def get_permissions(self):
        if self.action in {"list", "retrieve", "current"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def list(self, request, *args, **kwargs):
        settings_obj = MomentSettings.get_solo()
        return Response(self.get_serializer([settings_obj], many=True).data)

    @action(detail=False, methods=["get", "patch"], url_path="current")
    def current(self, request):
        settings_obj = MomentSettings.get_solo()
        if request.method.lower() == "patch":
            if not is_manager(request.user):
                return Response({"detail": "Admin role required."}, status=status.HTTP_403_FORBIDDEN)
            serializer = self.get_serializer(settings_obj, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save(updated_by=request.user)
            create_moment_audit(
                actor=request.user,
                event_type=MomentAuditLog.EventType.CONFIG,
                target=settings_obj,
                payload={"action": "update_moment_settings"},
            )
            return Response(serializer.data)
        return Response(self.get_serializer(settings_obj).data)


class RealNameVerificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RealNameVerificationSerializer
    queryset = RealNameVerification.objects.select_related("user", "reviewer").all()

    def get_permissions(self):
        if self.action == "callback":
            return [AllowAny()]
        if self.action in {"me", "check"}:
            return [IsAuthenticated()]
        if self.action == "approve":
            return [SuperAdminOnly()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        if status_filter in dict(RealNameVerification.Status.choices):
            queryset = queryset.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(user__username__icontains=token)
                | Q(real_name_masked__icontains=token)
                | Q(id_number_last4__icontains=token)
                | Q(provider_trace_id__icontains=token)
                | Q(provider_order_no__icontains=token)
                | Q(provider_certify_id__icontains=token)
            )
        return queryset.order_by("-updated_at", "-id")

    @action(detail=False, methods=["get", "post"], url_path="me")
    def me(self, request):
        if request.method.lower() == "post":
            data = verified_business_data(
                request,
                scene="real_name_start",
                target=captcha_target("user", getattr(request.user, "id", "")),
            )
            serializer = RealNameStartSerializer(data=data)
            serializer.is_valid(raise_exception=True)
            current, _ = RealNameVerification.objects.get_or_create(user=request.user)
            if current.status == RealNameVerification.Status.VERIFIED:
                return Response(
                    {
                        "detail": "你已经完成实名认证。",
                        "verification": self.get_serializer(current).data,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                instance, provider_payload = start_aliyun_real_name_verification(
                    user=request.user,
                    real_name=serializer.validated_data["real_name"],
                    id_number=serializer.validated_data["id_number"],
                    meta_info=serializer.validated_data["meta_info"],
                    certify_url_type=serializer.validated_data.get("certify_url_type", "H5"),
                    request=request,
                )
            except RealNameProviderError as exc:
                return Response({"detail": exc.message}, status=exc.status_code)
            create_moment_audit(
                actor=request.user,
                target=instance,
                event_type=MomentAuditLog.EventType.VERIFY,
                payload={"action": "start_aliyun_real_name_verification"},
            )
            return Response(
                {
                    "verification": self.get_serializer(instance).data,
                    **provider_payload,
                },
                status=status.HTTP_201_CREATED,
            )
        instance, _ = RealNameVerification.objects.get_or_create(user=request.user)
        return Response(self.get_serializer(instance).data)

    @action(detail=False, methods=["post"], url_path="check")
    def check(self, request):
        serializer = RealNameCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance, _ = RealNameVerification.objects.get_or_create(user=request.user)
        certify_id = serializer.validated_data.get("certify_id") or ""
        if certify_id and certify_id not in {
            instance.provider_certify_id,
            instance.provider_trace_id,
        }:
            return Response({"detail": "认证流水不匹配。"}, status=status.HTTP_400_BAD_REQUEST)
        if instance.status == RealNameVerification.Status.VERIFIED:
            return Response(self.get_serializer(instance).data)
        try:
            instance = sync_aliyun_real_name_verification(instance)
        except RealNameProviderError as exc:
            return Response({"detail": exc.message}, status=exc.status_code)
        create_moment_audit(
            actor=request.user,
            target=instance,
            event_type=MomentAuditLog.EventType.VERIFY,
            payload={"action": "sync_aliyun_real_name_verification"},
        )
        return Response(self.get_serializer(instance).data)

    @action(
        detail=False,
        methods=["get", "post"],
        url_path="aliyun-callback",
        authentication_classes=[],
        permission_classes=[AllowAny],
        throttle_classes=[RealNameCallbackRateThrottle],
    )
    def callback(self, request):
        payload = request.data if request.method.lower() == "post" else request.query_params
        certify_id = str(
            payload.get("certifyId")
            or payload.get("CertifyId")
            or payload.get("certify_id")
            or payload.get("certifyID")
            or ""
        ).strip()
        if not certify_id:
            return Response(
                {"detail": "certify_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        callback_token = str(
            payload.get("callbackToken")
            or payload.get("CallbackToken")
            or payload.get("callback_token")
            or ""
        ).strip()
        instance = RealNameVerification.objects.filter(
            provider="aliyun",
            provider_certify_id=certify_id,
        ).first()
        if not instance:
            return Response({"detail": "Verification not found."}, status=status.HTTP_404_NOT_FOUND)
        expected_token = str(instance.provider_callback_token or "").strip()
        if (
            not expected_token
            or not callback_token
            or not secrets.compare_digest(callback_token, expected_token)
        ):
            return Response({"detail": "Invalid callback token."}, status=status.HTTP_403_FORBIDDEN)
        try:
            instance = sync_aliyun_real_name_verification(instance)
        except RealNameProviderError as exc:
            return Response({"detail": exc.message}, status=exc.status_code)
        create_moment_audit(
            actor=None,
            target=instance,
            event_type=MomentAuditLog.EventType.VERIFY,
            payload={"action": "aliyun_callback_sync"},
        )
        return Response({"status": instance.status})

    @action(detail=True, methods=["post"], url_path="sync-provider")
    def sync_provider(self, request, pk=None):
        instance = self.get_object()
        try:
            instance = sync_aliyun_real_name_verification(instance)
        except RealNameProviderError as exc:
            return Response({"detail": exc.message}, status=exc.status_code)
        create_moment_audit(
            actor=request.user,
            target=instance,
            event_type=MomentAuditLog.EventType.VERIFY,
            payload={"action": "admin_sync_aliyun_real_name_verification"},
        )
        return Response(self.get_serializer(instance).data)

    def _review(self, request, instance, next_status):
        note = str(request.data.get("review_note") or "").strip()[:300]
        now = timezone.now()
        instance.status = next_status
        instance.reviewer = request.user
        instance.review_note = note
        if next_status == RealNameVerification.Status.VERIFIED:
            instance.provider = "manual_override"
            instance.provider_status_message = "Superadmin manual override."
            instance.verified_at = now
            instance.revoked_at = None
        elif next_status == RealNameVerification.Status.REJECTED:
            instance.verified_at = None
            instance.revoked_at = None
        elif next_status == RealNameVerification.Status.REVOKED:
            instance.revoked_at = now
            instance.verified_at = None
        instance.save(
            update_fields=[
                "status",
                "provider",
                "provider_status_message",
                "reviewer",
                "review_note",
                "verified_at",
                "revoked_at",
                "updated_at",
            ]
        )
        create_moment_audit(
            actor=request.user,
            target=instance,
            event_type=MomentAuditLog.EventType.VERIFY,
            payload={"action": f"real_name_{next_status}", "note": note},
        )
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        if request.data.get("manual_override") != "CONFIRM":
            return Response(
                {"detail": "手动通过实名认证需要超级管理员提交 manual_override=CONFIRM。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return self._review(request, self.get_object(), RealNameVerification.Status.VERIFIED)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        return self._review(request, self.get_object(), RealNameVerification.Status.REJECTED)

    @action(detail=True, methods=["post"], url_path="revoke")
    def revoke(self, request, pk=None):
        return self._review(request, self.get_object(), RealNameVerification.Status.REVOKED)


class PhoneVerificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PhoneVerificationSerializer
    queryset = PhoneVerification.objects.select_related("user", "reviewer").all()

    def get_permissions(self):
        if self.action in {"me", "check"}:
            return [IsAuthenticated()]
        if self.action == "approve":
            return [SuperAdminOnly()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        if status_filter in dict(PhoneVerification.Status.choices):
            queryset = queryset.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(user__username__icontains=token)
                | Q(phone_masked__icontains=token)
                | Q(phone_last4__icontains=token)
                | Q(provider_out_id__icontains=token)
                | Q(provider_biz_id__icontains=token)
                | Q(provider_request_id__icontains=token)
            )
        return queryset.order_by("-updated_at", "-id")

    @action(detail=False, methods=["get", "post"], url_path="me")
    def me(self, request):
        if request.method.lower() == "post":
            data = verified_business_data(
                request,
                scene="send_sms_code",
                target=extract_phone_target(request.data),
            )
            serializer = PhoneVerificationStartSerializer(data=data)
            serializer.is_valid(raise_exception=True)
            current, _ = PhoneVerification.objects.get_or_create(user=request.user)
            if current.status == PhoneVerification.Status.VERIFIED and current.get_phone_number():
                return Response(
                    {
                        "detail": "你已经完成手机号验证。",
                        "verification": self.get_serializer(current).data,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                instance, ticket, provider_payload = start_aliyun_phone_verification(
                    user=request.user,
                    phone_number=serializer.validated_data["phone_number"],
                    country_code=serializer.validated_data["country_code"],
                    request=request,
                )
            except PhoneVerificationProviderError as exc:
                return Response({"detail": exc.message}, status=exc.status_code)
            create_moment_audit(
                actor=request.user,
                target=instance,
                event_type=MomentAuditLog.EventType.VERIFY,
                payload={
                    "action": "start_phone_verification",
                    "ticket_id": getattr(ticket, "id", None),
                },
            )
            return Response(
                {
                    "verification": self.get_serializer(instance).data,
                    **provider_payload,
                },
                status=status.HTTP_201_CREATED,
            )
        instance, _ = PhoneVerification.objects.get_or_create(user=request.user)
        return Response(self.get_serializer(instance).data)

    @action(detail=False, methods=["post"], url_path="check")
    def check(self, request):
        serializer = PhoneVerificationCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = load_phone_ticket_from_token(serializer.validated_data["ticket_token"])
        if ticket.user_id != request.user.id:
            return Response({"detail": "Verification session does not belong to this user."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            instance = check_aliyun_phone_verification(
                ticket=ticket,
                phone_number=serializer.validated_data["phone_number"],
                verify_code=serializer.validated_data["verify_code"],
            )
        except PhoneVerificationProviderError as exc:
            return Response({"detail": exc.message}, status=exc.status_code)
        create_moment_audit(
            actor=request.user,
            target=instance,
            event_type=MomentAuditLog.EventType.VERIFY,
            payload={"action": "check_phone_verification", "ticket_id": ticket.id},
        )
        if instance.status == PhoneVerification.Status.VERIFIED:
            activate_invitation_for_user(invitee=request.user, actor=request.user)
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"], url_path="sync-provider")
    def sync_provider(self, request, pk=None):
        return Response(
            {"detail": "短信验证结果由用户验证码提交时实时校验，不支持后台同步。"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    def _review(self, request, instance, next_status):
        note = str(request.data.get("review_note") or "").strip()[:300]
        now = timezone.now()
        if next_status == PhoneVerification.Status.VERIFIED and not instance.phone_digest:
            return Response({"detail": "该记录没有可确认的手机号。"}, status=status.HTTP_400_BAD_REQUEST)
        instance.status = next_status
        instance.reviewer = request.user
        instance.review_note = note
        if next_status == PhoneVerification.Status.VERIFIED:
            instance.provider = "manual_override"
            instance.provider_status_message = "Superadmin manual override."
            instance.verified_at = now
            instance.revoked_at = None
        elif next_status == PhoneVerification.Status.REJECTED:
            instance.verified_at = None
            instance.revoked_at = None
        elif next_status == PhoneVerification.Status.REVOKED:
            instance.revoked_at = now
            instance.verified_at = None
        instance.save(
            update_fields=[
                "status",
                "provider",
                "provider_status_message",
                "reviewer",
                "review_note",
                "verified_at",
                "revoked_at",
                "updated_at",
            ]
        )
        create_moment_audit(
            actor=request.user,
            target=instance,
            event_type=MomentAuditLog.EventType.VERIFY,
            payload={"action": f"phone_verification_{next_status}", "note": note},
        )
        if next_status == PhoneVerification.Status.VERIFIED:
            activate_invitation_for_user(invitee=instance.user, actor=request.user)
        elif next_status == PhoneVerification.Status.REVOKED:
            rollback_invitation_for_user(
                invitee=instance.user,
                actor=request.user,
                note=note or "phone verification revoked",
            )
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        if request.data.get("manual_override") != "CONFIRM":
            return Response(
                {"detail": "手动通过手机号验证需要超级管理员提交 manual_override=CONFIRM。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return self._review(request, self.get_object(), PhoneVerification.Status.VERIFIED)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        return self._review(request, self.get_object(), PhoneVerification.Status.REJECTED)

    @action(detail=True, methods=["post"], url_path="revoke")
    def revoke(self, request, pk=None):
        return self._review(request, self.get_object(), PhoneVerification.Status.REVOKED)


class MeInvitationView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def get(self, request):
        code = get_or_create_invitation_code(request.user)
        records = (
            InvitationRecord.objects.select_related("inviter", "invitee", "reviewed_by")
            .filter(inviter=request.user)
            .order_by("-created_at", "-id")
        )
        events = (
            InvitationContributionEvent.objects.select_related("actor", "invitation_record")
            .filter(user=request.user)
            .order_by("-created_at", "-id")[:20]
        )
        base_url = request.build_absolute_uri("/").rstrip("/")
        invite_url = f"{base_url}/auth?mode=register&invite={code.code}"
        return Response(
            {
                "code": InvitationCodeSerializer(code, context={"request": request}).data,
                "invite_url": invite_url,
                "invitation_score": request.user.invitation_score,
                "summary": {
                    "total": records.count(),
                    "pending": records.filter(status=InvitationRecord.Status.PENDING).count(),
                    "effective": records.filter(status=InvitationRecord.Status.EFFECTIVE).count(),
                    "rolled_back": records.filter(status=InvitationRecord.Status.ROLLED_BACK).count(),
                    "rejected": records.filter(status=InvitationRecord.Status.REJECTED).count(),
                },
                "records": InvitationRecordSerializer(
                    records[:20], many=True, context={"request": request}
                ).data,
                "events": InvitationContributionEventSerializer(
                    events, many=True, context={"request": request}
                ).data,
            }
        )


class InvitationRecordViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = InvitationRecordSerializer
    queryset = InvitationRecord.objects.select_related(
        "inviter", "invitee", "invitation_code", "reviewed_by"
    ).all()
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        if status_filter in dict(InvitationRecord.Status.choices):
            queryset = queryset.filter(status=status_filter)
        inviter_id = self.request.query_params.get("inviter")
        if inviter_id and str(inviter_id).isdigit():
            queryset = queryset.filter(inviter_id=int(inviter_id))
        invitee_id = self.request.query_params.get("invitee")
        if invitee_id and str(invitee_id).isdigit():
            queryset = queryset.filter(invitee_id=int(invitee_id))
        search = str(self.request.query_params.get("search") or "").strip()
        if search:
            query = (
                Q(inviter__username__icontains=search)
                | Q(invitee__username__icontains=search)
                | Q(inviter__school_name__icontains=search)
                | Q(invitee__school_name__icontains=search)
                | Q(code_snapshot__icontains=search)
            )
            if search.isdigit():
                query |= Q(inviter_id=int(search)) | Q(invitee_id=int(search))
            queryset = queryset.filter(query)
        return queryset.order_by("-created_at", "-id")

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        record = self.get_object()
        activated = activate_invitation_for_user(invitee=record.invitee, actor=request.user)
        if activated is None:
            return Response({"detail": "Invitation record not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(activated).data)

    @action(detail=True, methods=["post"], url_path="rollback")
    def rollback(self, request, pk=None):
        note = str(request.data.get("review_note") or "").strip()
        record = rollback_invitation_record(
            record=self.get_object(),
            actor=request.user,
            note=note or "admin rollback",
            status=InvitationRecord.Status.ROLLED_BACK,
        )
        return Response(self.get_serializer(record).data)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        note = str(request.data.get("review_note") or "").strip()
        record = rollback_invitation_record(
            record=self.get_object(),
            actor=request.user,
            note=note or "admin rejected",
            status=InvitationRecord.Status.REJECTED,
        )
        return Response(self.get_serializer(record).data)


class ContributionRankingView(APIView):
    permission_classes = [AllowAny]
    VALID_TYPES = {"trick", "wiki", "competition", "community"}

    def get(self, request):
        ranking_type = str(request.query_params.get("type") or "trick").strip().lower()
        if ranking_type not in self.VALID_TYPES:
            ranking_type = "trick"
        limit = min(max(int(request.query_params.get("limit") or 30), 1), 100)

        queryset = (
            User.objects.filter(is_active=True)
            .exclude(username=DELETED_USER_PLACEHOLDER_USERNAME)
            .annotate(
                community_contribution_score=F("invitation_score"),
            )
        )
        if ranking_type == "trick":
            queryset = queryset.order_by("-trick_contribution_score", "date_joined", "id")
        elif ranking_type == "wiki":
            queryset = queryset.order_by("-wiki_contribution_score", "date_joined", "id")
        elif ranking_type == "competition":
            queryset = queryset.order_by("-competition_contribution_score", "date_joined", "id")
        elif ranking_type == "community":
            queryset = queryset.order_by("-community_contribution_score", "date_joined", "id")
        users = list(queryset[:limit])
        return Response(
            {
                "type": ranking_type,
                "results": ContributionRankUserSerializer(
                    users, many=True, context={"request": request, "allow_public_avatar": True}
                ).data,
            }
        )


class MomentViewSet(ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = MomentSerializer
    queryset = Moment.objects.select_related("author", "reviewed_by", "hidden_by", "deleted_by").prefetch_related("images")
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
        "like": [CommunityReactionRateThrottle],
        "favorite": [CommunityReactionRateThrottle],
        "report": [ContentCreateRateThrottle],
    }

    def get_permissions(self):
        if self.action in {"list", "retrieve", "comments"}:
            return [IsAuthenticated()]
        if self.action in {
            "approve",
            "reject",
            "hide",
            "restore",
            "set_hot",
            "lock_comments",
            "admin_action",
            "append_review_note",
        }:
            return [AdminOrSuperAdmin()]
        return [AuthenticatedAndNotBanned()]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["allow_public_avatar"] = True
        return context

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if self.action == "list" and user.is_authenticated:
            queryset = queryset.annotate(
                liked_by_me=Exists(MomentLike.objects.filter(moment_id=OuterRef("pk"), user=user)),
                saved_by_me=Exists(MomentFavorite.objects.filter(moment_id=OuterRef("pk"), user=user)),
            )
        settings_obj = MomentSettings.get_solo()
        mine_only = self.request.query_params.get("mine") == "1"
        if mine_only:
            queryset = queryset.filter(author=user)
            status_filter = self.request.query_params.get("status")
            if status_filter in dict(Moment.Status.choices):
                queryset = queryset.filter(status=status_filter)
            moment_id = self.request.query_params.get("id") or self.request.query_params.get("moment_id")
            if moment_id and str(moment_id).isdigit():
                queryset = queryset.filter(pk=int(moment_id))
            search = self.request.query_params.get("search")
            if search:
                token = search.strip()
                query = Q(content__icontains=token) | Q(author__username__icontains=token)
                if token.isdigit():
                    query |= Q(pk=int(token))
                queryset = queryset.filter(query)
            return queryset.order_by("-created_at", "-id")

        include_all = is_manager(user) and (
            self.request.query_params.get("include_all") == "1"
            or getattr(self, "action", "") in {
                "approve",
                "reject",
                "hide",
                "restore",
                "set_hot",
                "lock_comments",
                "destroy",
                "update",
                "partial_update",
                "append_review_note",
            }
        )
        if not include_all:
            if not settings_obj.is_enabled:
                return queryset.none()
            if getattr(self, "action", "") in {"retrieve", "destroy", "update", "partial_update"} and user.is_authenticated:
                queryset = queryset.filter(
                    Q(status=Moment.Status.PUBLISHED) | Q(author=user)
                )
                queryset = queryset.exclude(status=Moment.Status.DELETED)
            else:
                queryset = queryset.filter(status=Moment.Status.PUBLISHED)

        feed = self.request.query_params.get("feed")
        if feed == "favorites":
            if not settings_obj.is_enabled or not settings_obj.favorites_enabled or not user.is_authenticated:
                return queryset.none()
            queryset = queryset.filter(status=Moment.Status.PUBLISHED, favorites__user=user)
        if feed == "hot":
            if not settings_obj.hot_list_enabled:
                return queryset.none()
            cutoff = timezone.now() - timedelta(days=int(settings_obj.hot_window_days or 7))
            queryset = queryset.filter(
                allow_hot=True,
                published_at__gte=cutoff,
                report_count__lt=int(settings_obj.auto_hide_report_threshold or 3),
            ).order_by("-hot_score", "-published_at", "-id")[: int(settings_obj.hot_limit or 10)]
            return queryset
        if feed == "featured":
            if not settings_obj.featured_feed_enabled:
                return queryset.none()
            queryset = queryset.filter(is_featured=True).order_by(
                "-is_featured", "-hot_score", "-published_at", "-id"
            )

        status_filter = self.request.query_params.get("status")
        if include_all and status_filter in dict(Moment.Status.choices):
            queryset = queryset.filter(status=status_filter)
        moment_id = self.request.query_params.get("id") or self.request.query_params.get("moment_id")
        if moment_id and str(moment_id).isdigit():
            queryset = queryset.filter(pk=int(moment_id))
        author = self.request.query_params.get("author")
        if author:
            token = author.strip()
            if token.isdigit():
                queryset = queryset.filter(author_id=int(token))
            else:
                queryset = queryset.filter(author__username__icontains=token)
        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            query = Q(content__icontains=token) | Q(author__username__icontains=token)
            if token.isdigit():
                query |= Q(pk=int(token))
            queryset = queryset.filter(query)
        if feed == "favorites":
            return queryset.order_by("-favorites__created_at", "-id")
        return queryset.order_by("-published_at", "-created_at", "-id")

    def _daily_count_exceeded(self, user, settings_obj):
        day_start = timezone.make_aware(
            datetime.combine(timezone.localdate(), time.min),
            timezone.get_current_timezone(),
        )
        return (
            Moment.objects.filter(author=user, created_at__gte=day_start)
            .exclude(status=Moment.Status.DELETED)
            .count()
            >= int(settings_obj.daily_post_limit or 20)
        )

    def create(self, request, *args, **kwargs):
        allowed, detail = user_can_use_moments(request.user, action="post")
        if not allowed:
            return Response({"detail": detail}, status=status.HTTP_403_FORBIDDEN)

        settings_obj = MomentSettings.get_solo()
        if self._daily_count_exceeded(request.user, settings_obj):
            return Response({"detail": "今日动态发布数量已达上限。"}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        files = request.FILES.getlist("images")
        if len(files) > int(settings_obj.max_images_per_post or 9):
            return Response({"detail": "图片数量超过限制。"}, status=status.HTTP_400_BAD_REQUEST)
        total_upload_bytes = sum(int(getattr(item, "size", 0) or 0) for item in files)
        max_request_bytes = int(getattr(settings, "IMAGE_UPLOAD_MAX_REQUEST_BYTES", 20 * 1024 * 1024))
        if files and max_request_bytes > 0 and total_upload_bytes > max_request_bytes:
            limit_mb = max_request_bytes / 1024 / 1024
            return Response(
                {"detail": f"Total image upload size cannot exceed {limit_mb:.1f}MB."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        restriction = get_moment_restriction(request.user)
        if files and restriction and not restriction.can_upload_images:
            return Response({"detail": "你的图片上传权限已被限制。"}, status=status.HTTP_403_FORBIDDEN)

        normalized_images = []
        if files:
            CaptchaService().verify_or_raise(
                request=request,
                captcha=extract_captcha_payload(request.data),
                scene="upload_image",
                target=captcha_target("user", getattr(request.user, "id", "")),
            )
            try:
                enforce_image_upload_rate_limit(
                    request=request,
                    user=request.user,
                    purpose="moment-image-upload",
                    upload_count=len(files),
                    upload_bytes=total_upload_bytes,
                    model_cls=MomentImage,
                    burst_limit=max(
                        int(settings_obj.max_images_per_post or 9),
                        int(getattr(settings, "IMAGE_UPLOAD_BURST_LIMIT", 3)),
                    ),
                )
            except ImageUploadRateLimitError as exc:
                return image_upload_limit_response(exc)
            except ValueError:
                return Response({"detail": "图片上传受限，请稍后再试。"}, status=status.HTTP_429_TOO_MANY_REQUESTS)

            max_bytes = int(settings_obj.max_image_size_mb or 5) * 1024 * 1024
            for uploaded_file in files:
                try:
                    normalized_images.append(
                        normalize_uploaded_image(
                            uploaded_file,
                            allowed_extensions=MOMENT_ALLOWED_IMAGE_EXTENSIONS,
                            allowed_content_types=MOMENT_ALLOWED_IMAGE_CONTENT_TYPES,
                            max_bytes=max_bytes,
                            max_pixels=int(getattr(settings, "IMAGE_UPLOAD_MAX_PIXELS", 12 * 1024 * 1024)),
                            max_width=int(getattr(settings, "IMAGE_UPLOAD_MAX_WIDTH", 4096)),
                            max_height=int(getattr(settings, "IMAGE_UPLOAD_MAX_HEIGHT", 4096)),
                        )
                    )
                except ImageUploadValidationError as exc:
                    return Response({"detail": exc.public_detail}, status=status.HTTP_400_BAD_REQUEST)
                except ValueError:
                    return Response({"detail": "图片文件损坏或无法处理。"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        actor_is_manager = is_manager(request.user)
        force_manual = not actor_is_manager and should_force_manual_moment_review(
            request.user, settings_obj
        )
        moment = serializer.save(author=request.user, status=Moment.Status.PENDING)
        image_reviews = []
        has_pending_image = False
        has_rejected_image = False
        for index, normalized in enumerate(normalized_images):
            image = MomentImage(
                moment=moment,
                original_name=normalized.original_name,
                content_type=normalized.content_type[:120],
                size_bytes=normalized.size_bytes,
                width=normalized.width,
                height=normalized.height,
                display_order=index,
                uploaded_by=request.user,
                status=MomentImage.Status.PENDING,
                moderation_summary="等待人工图片审核。",
            )
            try:
                populate_moment_image_files(image, normalized)
            except ImageUploadValidationError as exc:
                delete_media_file(getattr(image.image, "name", ""))
                delete_media_file(getattr(image.thumbnail, "name", ""))
                return Response({"detail": exc.public_detail}, status=status.HTTP_400_BAD_REQUEST)
            except ValueError:
                delete_media_file(getattr(image.image, "name", ""))
                delete_media_file(getattr(image.thumbnail, "name", ""))
                return Response({"detail": "图片缩略图无法处理。"}, status=status.HTTP_400_BAD_REQUEST)
            image.save()
            moderation = moderate_image_url(
                request.build_absolute_uri(image.image.url),
                data_id=image.image.name,
            )
            image_status, summary = apply_moment_image_moderation(
                image,
                moderation,
                actor_is_manager=actor_is_manager,
                actor=request.user,
            )
            has_pending_image = has_pending_image or image_status == MomentImage.Status.PENDING
            has_rejected_image = has_rejected_image or image_status == MomentImage.Status.REJECTED
            image_reviews.append(
                {
                    "image_id": image.id,
                    "status": image_status,
                    "provider": moderation.provider,
                    "decision": moderation.decision,
                    "summary": summary,
                }
            )

        if has_rejected_image:
            moment.status = Moment.Status.REJECTED
            moment.reviewed_by = request.user if actor_is_manager else None
            moment.reviewed_at = timezone.now()
            moment.review_note = "图片未通过审核。"
            moment.save(
                update_fields=[
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "review_note",
                    "updated_at",
                ]
            )
        else:
            force_manual = force_manual or (not actor_is_manager and has_pending_image)

        create_moment_audit(
            actor=request.user,
            target=moment,
            event_type=MomentAuditLog.EventType.CREATE,
            payload={
                "image_count": len(normalized_images),
                "force_manual": force_manual,
                "image_reviews": image_reviews,
            },
        )
        if not force_manual and not has_rejected_image:
            apply_moment_ai_review(moment, AIModerationRecord.TargetType.MOMENT)

        moment.refresh_from_db()
        return Response(self.get_serializer(moment).data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        instance = self.get_object()
        user = self.request.user
        actor_is_manager = is_manager(user)
        if not (actor_is_manager or instance.author_id == user.id):
            raise PermissionDenied("Cannot edit this moment.")
        if not actor_is_manager:
            allowed, detail = user_can_use_moments(user, action="post")
            if not allowed:
                raise PermissionDenied(detail)
            if instance.status in {Moment.Status.HIDDEN, Moment.Status.DELETED}:
                raise PermissionDenied("当前状态的动态不支持编辑。")

        settings_obj = MomentSettings.get_solo()
        has_pending_image = instance.images.filter(
            status=MomentImage.Status.PENDING
        ).exists()
        has_rejected_image = instance.images.filter(
            status=MomentImage.Status.REJECTED
        ).exists()
        force_manual = has_rejected_image or (
            not actor_is_manager
            and (
                should_force_manual_moment_review(
                    user, settings_obj, exclude_moment_id=instance.pk
                )
                or has_pending_image
            )
        )
        moment = serializer.save(status=Moment.Status.PENDING, published_at=None)
        create_moment_audit(
            actor=user,
            target=moment,
            event_type=MomentAuditLog.EventType.UPDATE,
            payload={
                "action": "update_moment",
                "force_manual": force_manual,
                "has_pending_image": has_pending_image,
                "has_rejected_image": has_rejected_image,
            },
        )
        if not force_manual:
            apply_moment_ai_review(moment, AIModerationRecord.TargetType.MOMENT)

    def destroy(self, request, *args, **kwargs):
        moment = self.get_object()
        if not (is_manager(request.user) or moment.author_id == request.user.id):
            return Response({"detail": "No permission."}, status=status.HTTP_403_FORBIDDEN)
        soft_delete_moment(moment, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _review_moment(self, request, next_status):
        moment = self.get_object()
        note = normalize_review_note(request.data.get("review_note"))
        now = timezone.now()
        moment.status = next_status
        moment.reviewed_by = request.user
        moment.reviewed_at = now
        moment.review_note = note
        update_fields = ["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"]
        if next_status == Moment.Status.PUBLISHED:
            moment.published_at = moment.published_at or now
            update_fields.append("published_at")
            approve_moment_images(moment)
        moment.save(update_fields=update_fields)
        update_moment_hot_score(moment)
        create_moment_audit(
            actor=request.user,
            target=moment,
            event_type=MomentAuditLog.EventType.APPROVE
            if next_status == Moment.Status.PUBLISHED
            else MomentAuditLog.EventType.REJECT,
            payload={"review_note": note},
        )
        return Response(self.get_serializer(moment).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        return self._review_moment(request, Moment.Status.PUBLISHED)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        return self._review_moment(request, Moment.Status.REJECTED)

    @action(detail=True, methods=["post"], url_path="hide")
    def hide(self, request, pk=None):
        moment = self.get_object()
        reason = str(request.data.get("reason") or "").strip()[:300]
        moment.status = Moment.Status.HIDDEN
        moment.hidden_by = request.user
        moment.hidden_at = timezone.now()
        moment.hidden_reason = reason
        moment.save(
            update_fields=["status", "hidden_by", "hidden_at", "hidden_reason", "updated_at"]
        )
        create_moment_audit(
            actor=request.user,
            target=moment,
            event_type=MomentAuditLog.EventType.HIDE,
            payload={"reason": reason},
        )
        return Response(self.get_serializer(moment).data)

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        moment = self.get_object()
        moment.status = Moment.Status.PENDING
        moment.hidden_by = None
        moment.hidden_at = None
        moment.hidden_reason = ""
        moment.deleted_by = None
        moment.deleted_at = None
        moment.allow_hot = True
        moment.is_featured = False
        moment.comments_locked = False
        moment.save(
            update_fields=[
                "status",
                "hidden_by",
                "hidden_at",
                "hidden_reason",
                "deleted_by",
                "deleted_at",
                "allow_hot",
                "is_featured",
                "comments_locked",
                "updated_at",
            ]
        )
        create_moment_audit(
            actor=request.user,
            target=moment,
            event_type=MomentAuditLog.EventType.RESTORE,
            payload={"action": "restore_moment_to_pending"},
        )
        return Response(self.get_serializer(moment).data)

    @action(detail=True, methods=["post"], url_path="set-hot")
    def set_hot(self, request, pk=None):
        moment = self.get_object()
        allow_hot = request.data.get("allow_hot")
        is_featured = request.data.get("is_featured")
        update_fields = ["updated_at"]
        if allow_hot is not None:
            moment.allow_hot = bool(allow_hot)
            update_fields.append("allow_hot")
        if is_featured is not None:
            moment.is_featured = bool(is_featured)
            update_fields.append("is_featured")
        moment.save(update_fields=update_fields)
        create_moment_audit(
            actor=request.user,
            target=moment,
            event_type=MomentAuditLog.EventType.HOT,
            payload={"allow_hot": moment.allow_hot, "is_featured": moment.is_featured},
        )
        return Response(self.get_serializer(moment).data)

    @action(detail=True, methods=["post"], url_path="lock-comments")
    def lock_comments(self, request, pk=None):
        moment = self.get_object()
        moment.comments_locked = bool(request.data.get("locked", True))
        moment.save(update_fields=["comments_locked", "updated_at"])
        create_moment_audit(
            actor=request.user,
            target=moment,
            event_type=MomentAuditLog.EventType.UPDATE,
            payload={"comments_locked": moment.comments_locked},
        )
        return Response(self.get_serializer(moment).data)

    @action(detail=True, methods=["post"], url_path="like")
    def like(self, request, pk=None):
        allowed, detail = user_can_use_moments(request.user, action="like")
        if not allowed:
            return Response({"detail": detail}, status=status.HTTP_403_FORBIDDEN)
        moment = self.get_object()
        item, created = MomentLike.objects.get_or_create(moment=moment, user=request.user)
        liked = created
        if not created:
            item.delete()
            liked = False
        refresh_moment_counts(moment.id)
        moment.refresh_from_db()
        return Response({"liked": liked, "moment": self.get_serializer(moment).data})

    @action(detail=True, methods=["post"], url_path="favorite")
    def favorite(self, request, pk=None):
        allowed, detail = user_can_use_moments(request.user, action="favorite")
        if not allowed:
            return Response({"detail": detail}, status=status.HTTP_403_FORBIDDEN)
        moment = self.get_object()
        item, created = MomentFavorite.objects.get_or_create(moment=moment, user=request.user)
        favorited = created
        if not created:
            item.delete()
            favorited = False
        refresh_moment_counts(moment.id)
        moment.refresh_from_db()
        return Response({"favorited": favorited, "moment": self.get_serializer(moment).data})

    @action(detail=True, methods=["post"], url_path="report")
    def report(self, request, pk=None):
        moment = self.get_object()
        reason = request.data.get("reason")
        if reason not in dict(MomentReport.Reason.choices):
            reason = MomentReport.Reason.OTHER
        description = str(request.data.get("description") or "").strip()[:500]
        with transaction.atomic():
            moment = Moment.objects.select_for_update().get(pk=moment.pk)
            report, created = MomentReport.objects.get_or_create(
                target_type=MomentReport.TargetType.MOMENT,
                moment=moment,
                reporter=request.user,
                defaults={
                    "target_author": moment.author,
                    "reason": reason,
                    "description": description,
                    "status": MomentReport.Status.PENDING,
                },
            )
            if not created:
                report.reason = reason
                report.description = description
                report.target_author = moment.author
                report.status = MomentReport.Status.PENDING
                report.handled_by = None
                report.handled_at = None
                report.resolution_action = ""
                report.resolution_note = ""
                report.save(
                    update_fields=[
                        "reason",
                        "description",
                        "target_author",
                        "status",
                        "handled_by",
                        "handled_at",
                        "resolution_action",
                        "resolution_note",
                        "updated_at",
                    ]
                )
            refresh_moment_counts(moment.id)
            settings_obj = MomentSettings.get_solo()
            moment.refresh_from_db()
            if moment.report_count >= int(settings_obj.auto_hide_report_threshold or 3):
                moment.status = Moment.Status.HIDDEN
                moment.hidden_reason = "举报达到阈值，系统已自动隐藏并等待人工复核。"
                moment.hidden_at = timezone.now()
                moment.save(update_fields=["status", "hidden_reason", "hidden_at", "updated_at"])
        create_moment_audit(
            actor=request.user,
            target=moment,
            event_type=MomentAuditLog.EventType.REPORT,
            payload={"report_id": report.id, "reason": reason, "created": created},
        )
        return Response({"detail": "举报已提交。"}, status=status.HTTP_201_CREATED)


class MomentImageViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MomentImageSerializer
    permission_classes = [AdminOrSuperAdmin]
    queryset = MomentImage.objects.select_related("moment", "uploaded_by", "deleted_by").all()

    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        if status_filter in dict(MomentImage.Status.choices):
            queryset = queryset.filter(status=status_filter)
        moment_id = self.request.query_params.get("moment")
        if moment_id and str(moment_id).isdigit():
            queryset = queryset.filter(moment_id=int(moment_id))
        uploader = self.request.query_params.get("uploaded_by")
        if uploader and str(uploader).isdigit():
            queryset = queryset.filter(uploaded_by_id=int(uploader))
        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            query = (
                Q(original_name__icontains=token)
                | Q(image__icontains=token)
                | Q(moderation_summary__icontains=token)
                | Q(uploaded_by__username__icontains=token)
                | Q(moment__content__icontains=token)
            )
            if token.isdigit():
                query |= Q(pk=int(token)) | Q(moment_id=int(token))
            queryset = queryset.filter(query)
        return queryset.order_by("-created_at", "-id")

    def _set_status(self, image: MomentImage, next_status: str, *, note: str = ""):
        now = timezone.now()
        note = str(note or "").strip()[:300]
        image.status = next_status
        if note:
            image.moderation_summary = note
        update_fields = [
            "status",
            "moderation_summary",
            "deleted_by",
            "deleted_at",
            "delete_after",
            "updated_at",
        ]
        if next_status in {MomentImage.Status.REJECTED, MomentImage.Status.HIDDEN}:
            image.deleted_by = self.request.user
            image.deleted_at = now
            image.delete_after = now + moment_image_rejected_retention_delta()
        else:
            image.deleted_by = None
            image.deleted_at = None
            image.delete_after = None
        image.save(update_fields=update_fields)
        if next_status == MomentImage.Status.REJECTED:
            protect_moment_after_rejected_image(image, self.request.user, reason=note)
        create_moment_audit(
            actor=self.request.user,
            target=image,
            target_user=image.uploaded_by or getattr(image.moment, "author", None),
            event_type=MomentAuditLog.EventType.UPDATE,
            payload={
                "action": f"image_{next_status}",
                "moment_id": image.moment_id,
                "note": note,
            },
        )
        return Response(self.get_serializer(image).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        image = self.get_object()
        return self._set_status(
            image,
            MomentImage.Status.APPROVED,
            note=request.data.get("review_note") or "Image approved by admin.",
        )

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        image = self.get_object()
        return self._set_status(
            image,
            MomentImage.Status.REJECTED,
            note=request.data.get("review_note") or "Image rejected by admin.",
        )

    @action(detail=True, methods=["post"], url_path="hide")
    def hide(self, request, pk=None):
        image = self.get_object()
        return self._set_status(
            image,
            MomentImage.Status.HIDDEN,
            note=request.data.get("review_note") or request.data.get("reason") or "Image hidden by admin.",
        )

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        image = self.get_object()
        return self._set_status(
            image,
            MomentImage.Status.PENDING,
            note=request.data.get("review_note") or "Image restored to pending review.",
        )

    @action(detail=True, methods=["post"], url_path="remoderate")
    def remoderate(self, request, pk=None):
        image = self.get_object()
        if not image.url:
            return Response({"detail": "Image file is missing."}, status=status.HTTP_400_BAD_REQUEST)
        moderation = moderate_image_url(
            request.build_absolute_uri(image.url),
            data_id=image.image.name,
        )
        image_status, summary = apply_moment_image_moderation(
            image,
            moderation,
            actor_is_manager=False,
            actor=request.user,
            increment_recheck=True,
        )
        if image_status == MomentImage.Status.REJECTED:
            protect_moment_after_rejected_image(image, request.user, reason=summary)
        create_moment_audit(
            actor=request.user,
            target=image,
            target_user=image.uploaded_by or getattr(image.moment, "author", None),
            event_type=MomentAuditLog.EventType.UPDATE,
            payload={
                "action": "image_remoderate",
                "moment_id": image.moment_id,
                "provider": moderation.provider,
                "decision": moderation.decision,
                "status": image_status,
                "summary": summary,
            },
        )
        return Response(self.get_serializer(image).data)


class MomentCommentViewSet(
    ReviewNoteActionMixin,
    ActionThrottleMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    http_method_names = ["get", "post", "delete", "head", "options"]
    serializer_class = MomentCommentSerializer
    queryset = MomentComment.objects.select_related("moment", "author", "reviewed_by").all()
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
        "report": [ContentCreateRateThrottle],
    }

    def get_permissions(self):
        if self.action in {"approve", "reject", "hide", "restore", "append_review_note"}:
            return [AdminOrSuperAdmin()]
        if self.action in {"list", "retrieve"}:
            return [IsAuthenticated()]
        return [AuthenticatedAndNotBanned()]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["allow_public_avatar"] = True
        return context

    def get_queryset(self):
        queryset = super().get_queryset()
        moment_id = self.request.query_params.get("moment")
        if moment_id:
            queryset = queryset.filter(moment_id=moment_id)
        mine_only = self.request.query_params.get("mine") == "1"
        if mine_only:
            queryset = queryset.filter(author=self.request.user)
            status_filter = self.request.query_params.get("status")
            if status_filter in dict(MomentComment.Status.choices):
                queryset = queryset.filter(status=status_filter)
            author = self.request.query_params.get("author")
            if author:
                token = author.strip()
                if token.isdigit():
                    queryset = queryset.filter(author_id=int(token))
                else:
                    queryset = queryset.filter(author__username__icontains=token)
            search = self.request.query_params.get("search")
            if search:
                token = search.strip()
                query = (
                    Q(content__icontains=token)
                    | Q(author__username__icontains=token)
                    | Q(moment__content__icontains=token)
                )
                if token.isdigit():
                    query |= Q(pk=int(token)) | Q(moment_id=int(token))
                queryset = queryset.filter(query)
            return queryset.order_by("-created_at", "-id")

        include_all = is_manager(self.request.user) and (
            self.request.query_params.get("include_all") == "1"
            or getattr(self, "action", "") in {
                "approve",
                "reject",
                "hide",
                "restore",
                "destroy",
                "append_review_note",
            }
        )
        if not include_all:
            settings_obj = MomentSettings.get_solo()
            if not settings_obj.is_enabled:
                return queryset.none()
            if getattr(self, "action", "") in {"retrieve", "destroy"} and self.request.user.is_authenticated:
                queryset = queryset.filter(
                    Q(status=MomentComment.Status.VISIBLE, moment__status=Moment.Status.PUBLISHED)
                    | Q(author=self.request.user)
                )
                queryset = queryset.exclude(status=MomentComment.Status.DELETED)
                queryset = queryset.exclude(moment__status=Moment.Status.DELETED)
            else:
                queryset = queryset.filter(
                    status=MomentComment.Status.VISIBLE,
                    moment__status=Moment.Status.PUBLISHED,
                )
        else:
            status_filter = self.request.query_params.get("status")
            if status_filter in dict(MomentComment.Status.choices):
                queryset = queryset.filter(status=status_filter)
            author = self.request.query_params.get("author")
            if author:
                token = author.strip()
                if token.isdigit():
                    queryset = queryset.filter(author_id=int(token))
                else:
                    queryset = queryset.filter(author__username__icontains=token)
            search = self.request.query_params.get("search")
            if search:
                token = search.strip()
                query = (
                    Q(content__icontains=token)
                    | Q(author__username__icontains=token)
                    | Q(moment__content__icontains=token)
                )
                if token.isdigit():
                    query |= Q(pk=int(token)) | Q(moment_id=int(token))
                queryset = queryset.filter(query)
        return queryset.order_by("created_at", "id")

    def _daily_count_exceeded(self, user, settings_obj):
        day_start = timezone.make_aware(
            datetime.combine(timezone.localdate(), time.min),
            timezone.get_current_timezone(),
        )
        return (
            MomentComment.objects.filter(author=user, created_at__gte=day_start)
            .exclude(status=MomentComment.Status.DELETED)
            .count()
            >= int(settings_obj.daily_comment_limit or 80)
        )

    def create(self, request, *args, **kwargs):
        allowed, detail = user_can_use_moments(request.user, action="comment")
        if not allowed:
            return Response({"detail": detail}, status=status.HTTP_403_FORBIDDEN)
        settings_obj = MomentSettings.get_solo()
        if self._daily_count_exceeded(request.user, settings_obj):
            return Response({"detail": "今日评论数量已达上限。"}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        moment_id = request.data.get("moment") or request.query_params.get("moment")
        moment = Moment.objects.filter(pk=moment_id, status=Moment.Status.PUBLISHED).first()
        if not moment:
            return Response({"detail": "动态不存在或不可评论。"}, status=status.HTTP_404_NOT_FOUND)
        if moment.comments_locked:
            return Response({"detail": "该动态评论已锁定。"}, status=status.HTTP_400_BAD_REQUEST)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.save(moment=moment, author=request.user, status=MomentComment.Status.PENDING)
        create_moment_audit(
            actor=request.user,
            target=comment,
            event_type=MomentAuditLog.EventType.CREATE,
            payload={"moment_id": moment.id},
        )
        apply_moment_ai_review(comment, AIModerationRecord.TargetType.MOMENT_COMMENT)
        comment.refresh_from_db()
        return Response(self.get_serializer(comment).data, status=status.HTTP_201_CREATED)

    def destroy(self, request, *args, **kwargs):
        comment = self.get_object()
        if not (is_manager(request.user) or comment.author_id == request.user.id):
            return Response({"detail": "No permission."}, status=status.HTTP_403_FORBIDDEN)
        soft_delete_moment_comment(comment, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _review_comment(self, request, next_status):
        comment = self.get_object()
        note = normalize_review_note(request.data.get("review_note"))
        was_visible = comment.status == MomentComment.Status.VISIBLE
        comment.status = next_status
        comment.reviewed_by = request.user
        comment.reviewed_at = timezone.now()
        comment.review_note = note
        update_fields = ["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"]
        if next_status == MomentComment.Status.PENDING:
            comment.deleted_by = None
            comment.deleted_at = None
            update_fields.extend(["deleted_by", "deleted_at"])
        comment.save(update_fields=update_fields)
        if was_visible or next_status == MomentComment.Status.VISIBLE:
            refresh_moment_counts(comment.moment_id)
        create_moment_audit(
            actor=request.user,
            target=comment,
            event_type=MomentAuditLog.EventType.APPROVE
            if next_status == MomentComment.Status.VISIBLE
            else MomentAuditLog.EventType.REJECT,
            payload={"review_note": note},
        )
        return Response(self.get_serializer(comment).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        return self._review_comment(request, MomentComment.Status.VISIBLE)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        return self._review_comment(request, MomentComment.Status.REJECTED)

    @action(detail=True, methods=["post"], url_path="hide")
    def hide(self, request, pk=None):
        return self._review_comment(request, MomentComment.Status.HIDDEN)

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        return self._review_comment(request, MomentComment.Status.PENDING)

    @action(detail=True, methods=["post"], url_path="report")
    def report(self, request, pk=None):
        comment = self.get_object()
        reason = request.data.get("reason")
        if reason not in dict(MomentReport.Reason.choices):
            reason = MomentReport.Reason.OTHER
        description = str(request.data.get("description") or "").strip()[:500]
        with transaction.atomic():
            comment = MomentComment.objects.select_for_update().get(pk=comment.pk)
            report, created = MomentReport.objects.get_or_create(
                target_type=MomentReport.TargetType.COMMENT,
                comment=comment,
                moment=comment.moment,
                reporter=request.user,
                defaults={
                    "target_author": comment.author,
                    "reason": reason,
                    "description": description,
                    "status": MomentReport.Status.PENDING,
                },
            )
            if not created:
                report.reason = reason
                report.description = description
                report.target_author = comment.author
                report.status = MomentReport.Status.PENDING
                report.handled_by = None
                report.handled_at = None
                report.resolution_action = ""
                report.resolution_note = ""
                report.save(
                    update_fields=[
                        "reason",
                        "description",
                        "target_author",
                        "status",
                        "handled_by",
                        "handled_at",
                        "resolution_action",
                        "resolution_note",
                        "updated_at",
                    ]
                )
            comment.report_count = MomentReport.objects.filter(
                comment=comment, status=MomentReport.Status.PENDING
            ).count()
            update_fields = ["report_count", "updated_at"]
            settings_obj = MomentSettings.get_solo()
            was_visible = comment.status == MomentComment.Status.VISIBLE
            if (
                comment.report_count >= int(settings_obj.auto_hide_report_threshold or 3)
                and comment.status not in {MomentComment.Status.DELETED, MomentComment.Status.REJECTED}
            ):
                comment.status = MomentComment.Status.HIDDEN
                comment.review_note = "举报达到阈值，系统已自动隐藏并等待人工复核。"
                update_fields.extend(["status", "review_note"])
            comment.save(update_fields=update_fields)
        if was_visible and comment.status != MomentComment.Status.VISIBLE:
            refresh_moment_counts(comment.moment_id)
        create_moment_audit(
            actor=request.user,
            target=comment,
            event_type=MomentAuditLog.EventType.REPORT,
            payload={"report_id": report.id, "reason": reason, "created": created},
        )
        return Response({"detail": "举报已提交。"}, status=status.HTTP_201_CREATED)


class MomentReportViewSet(ReviewNoteActionMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = MomentReportSerializer
    review_note_field_name = "resolution_note"
    queryset = MomentReport.objects.select_related(
        "moment", "comment", "reporter", "target_author", "handled_by"
    ).all()
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        if status_filter in dict(MomentReport.Status.choices):
            queryset = queryset.filter(status=status_filter)
        report_id = self.request.query_params.get("id") or self.request.query_params.get("report")
        if report_id and str(report_id).isdigit():
            queryset = queryset.filter(pk=int(report_id))
        reason = self.request.query_params.get("reason")
        if reason in dict(MomentReport.Reason.choices):
            queryset = queryset.filter(reason=reason)
        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            query = (
                Q(description__icontains=token)
                | Q(reporter__username__icontains=token)
                | Q(target_author__username__icontains=token)
                | Q(moment__content__icontains=token)
                | Q(comment__content__icontains=token)
            )
            if token.isdigit():
                query |= Q(pk=int(token))
            queryset = queryset.filter(query)
        return queryset.order_by("-created_at", "-id")

    @action(detail=True, methods=["post"], url_path="resolve")
    def resolve(self, request, pk=None):
        with transaction.atomic():
            report = self.get_object()
            note = str(request.data.get("resolution_note") or "").strip()[:300]
            target_reason = note or "举报处理通过，内容已由管理员删除。"
            target_deleted = False
            target_action = "target_missing"

            if report.target_type == MomentReport.TargetType.COMMENT and report.comment_id:
                target_action = "delete_comment"
                target_deleted = soft_delete_moment_comment(
                    report.comment,
                    request.user,
                    reason=target_reason,
                    audit_payload={"report_id": report.id, "action": "report_resolve_delete_comment"},
                )
            elif report.moment_id:
                target_action = "delete_moment"
                target_deleted = soft_delete_moment(
                    report.moment,
                    request.user,
                    reason=target_reason,
                    audit_payload={"report_id": report.id, "action": "report_resolve_delete_moment"},
                )

            action_name = target_action if target_deleted else f"{target_action}_already_done"
            report.status = MomentReport.Status.RESOLVED
            report.handled_by = request.user
            report.handled_at = timezone.now()
            report.resolution_action = action_name[:80]
            report.resolution_note = note
            report.save(
                update_fields=[
                    "status",
                    "handled_by",
                    "handled_at",
                    "resolution_action",
                    "resolution_note",
                    "updated_at",
                ]
            )
            if report.moment_id:
                refresh_moment_counts(report.moment_id)
            create_moment_audit(
                actor=request.user,
                target=report,
                event_type=MomentAuditLog.EventType.REPORT,
                payload={
                    "action": action_name,
                    "note": note,
                    "target_deleted": target_deleted,
                },
            )
        return Response(self.get_serializer(report).data)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        report = self.get_object()
        report.status = MomentReport.Status.REJECTED
        report.handled_by = request.user
        report.handled_at = timezone.now()
        report.resolution_note = str(request.data.get("resolution_note") or "").strip()[:300]
        report.save(
            update_fields=["status", "handled_by", "handled_at", "resolution_note", "updated_at"]
        )
        return Response(self.get_serializer(report).data)


class MomentUserRestrictionViewSet(viewsets.ModelViewSet):
    serializer_class = MomentUserRestrictionSerializer
    queryset = MomentUserRestriction.objects.select_related("user", "updated_by").all()
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        user_id = self.request.query_params.get("user")
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(user__username__icontains=search.strip())
        return queryset.order_by("user__username", "id")

    def perform_update(self, serializer):
        restriction = serializer.save(updated_by=self.request.user)
        create_moment_audit(
            actor=self.request.user,
            target=restriction,
            target_user=restriction.user,
            event_type=MomentAuditLog.EventType.RESTRICT,
            payload={"action": "update_restriction"},
        )

    @action(detail=False, methods=["post"], url_path="for-user")
    def for_user(self, request):
        user_id = request.data.get("user")
        username = str(request.data.get("username") or "").strip()
        target_user = None
        if user_id:
            target_user = User.objects.filter(pk=user_id).first()
        if not target_user and username:
            target_user = (
                User.objects.filter(username__iexact=username).first()
                or User.objects.filter(username__icontains=username).order_by("username").first()
            )
        if not target_user:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        restriction, _ = MomentUserRestriction.objects.get_or_create(user=target_user)
        serializer = self.get_serializer(restriction, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)


class MomentAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MomentAuditLogSerializer
    queryset = MomentAuditLog.objects.select_related("actor", "target_user").all()
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        event_type = self.request.query_params.get("event_type")
        if event_type in dict(MomentAuditLog.EventType.choices):
            queryset = queryset.filter(event_type=event_type)
        target_type = self.request.query_params.get("target_type")
        if target_type:
            queryset = queryset.filter(target_type=target_type.strip())
        return queryset.order_by("-created_at", "-id")


class MomentOverviewView(APIView):
    permission_classes = [AdminOrSuperAdmin]

    def get(self, request):
        now = timezone.now()
        day_start = now - timedelta(hours=24)
        settings_obj = MomentSettings.get_solo()
        return Response(
            {
                "settings": MomentSettingsSerializer(settings_obj, context={"request": request}).data,
                "last_24h": {
                    "moments": Moment.objects.filter(created_at__gte=day_start).count(),
                    "published": Moment.objects.filter(
                        created_at__gte=day_start, status=Moment.Status.PUBLISHED
                    ).count(),
                    "pending": Moment.objects.filter(status=Moment.Status.PENDING).count(),
                    "images": MomentImage.objects.filter(created_at__gte=day_start).count(),
                    "images_pending": MomentImage.objects.filter(
                        status=MomentImage.Status.PENDING
                    ).count(),
                    "comments": MomentComment.objects.filter(created_at__gte=day_start).count(),
                    "reports": MomentReport.objects.filter(
                        created_at__gte=day_start, status=MomentReport.Status.PENDING
                    ).count(),
                },
                "totals": {
                    "moments": Moment.objects.count(),
                    "pending": Moment.objects.filter(status=Moment.Status.PENDING).count(),
                    "hidden": Moment.objects.filter(status=Moment.Status.HIDDEN).count(),
                    "published": Moment.objects.filter(status=Moment.Status.PUBLISHED).count(),
                    "images": MomentImage.objects.count(),
                    "images_pending": MomentImage.objects.filter(
                        status=MomentImage.Status.PENDING
                    ).count(),
                    "images_approved": MomentImage.objects.filter(
                        status=MomentImage.Status.APPROVED
                    ).count(),
                    "images_rejected": MomentImage.objects.filter(
                        status=MomentImage.Status.REJECTED
                    ).count(),
                    "images_hidden": MomentImage.objects.filter(
                        status=MomentImage.Status.HIDDEN
                    ).count(),
                    "image_bytes": MomentImage.objects.aggregate(total=Sum("size_bytes"))["total"] or 0,
                    "thumbnail_bytes": MomentImage.objects.aggregate(total=Sum("thumbnail_size_bytes"))["total"] or 0,
                    "comments": MomentComment.objects.count(),
                    "comments_pending": MomentComment.objects.filter(
                        status=MomentComment.Status.PENDING
                    ).count(),
                    "comments_hidden": MomentComment.objects.filter(
                        status=MomentComment.Status.HIDDEN
                    ).count(),
                    "reports_pending": MomentReport.objects.filter(status=MomentReport.Status.PENDING).count(),
                    "phone_pending": PhoneVerification.objects.filter(
                        status=PhoneVerification.Status.PENDING
                    ).count(),
                    "phone_verified": PhoneVerification.objects.filter(
                        status=PhoneVerification.Status.VERIFIED
                    ).count(),
                    "real_name_pending": RealNameVerification.objects.filter(
                        status=RealNameVerification.Status.PENDING
                    ).count(),
                    "real_name_verified": RealNameVerification.objects.filter(
                        status=RealNameVerification.Status.VERIFIED
                    ).count(),
                },
            }
        )


class RegisterPhoneCodeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    def post(self, request):
        data = verified_business_data(
            request,
            scene="send_sms_code",
            target=extract_phone_target(request.data),
        )
        serializer = RegisterPhoneCodeSerializer(
            data=data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        record_security_event(
            event_type=SecurityAuditLog.EventType.REGISTER_CODE_SENT,
            request=request,
            username=str(request.data.get("username", "")).strip(),
            success=True,
            detail="registration code sent",
        )
        return Response(payload, status=status.HTTP_200_OK)


RegisterEmailCodeView = RegisterPhoneCodeView


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    throttle_classes = [RegisterVerifyRateThrottle]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        user = payload["user"]
        token = payload["token"]
        record_security_event(
            event_type=SecurityAuditLog.EventType.REGISTER_SUCCESS,
            request=request,
            user=user,
            username=user.username,
            success=True,
            detail="user registered",
        )
        return Response(
            {
                "token": token,
                "user": UserPublicSerializer(
                    user,
                    context={"request": request, "include_private_profile": True},
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


class PasswordResetCodeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetRequestRateThrottle]

    def post(self, request):
        data = verified_business_data(
            request,
            scene="password_reset",
            target=extract_email_target(request.data),
        )
        serializer = PasswordResetCodeSerializer(
            data=data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        record_security_event(
            event_type=SecurityAuditLog.EventType.PASSWORD_RESET_REQUESTED,
            request=request,
            success=True,
            detail="password reset code requested",
        )
        return Response(
            {
                **payload,
                "detail": "If the email exists, a verification code has been sent.",
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetConfirmRateThrottle]

    def post(self, request):
        serializer = PasswordResetSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        user = payload["user"]
        token = payload["token"]
        record_security_event(
            event_type=SecurityAuditLog.EventType.PASSWORD_RESET_COMPLETED,
            request=request,
            user=user,
            username=user.username,
            success=True,
            detail="password reset completed",
        )
        return Response(
            {
                "detail": "Password reset successfully.",
                "token": token,
                "user": UserPublicSerializer(
                    user,
                    context={"request": request, "include_private_profile": True},
                ).data,
            },
            status=status.HTTP_200_OK,
        )


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        return Response(
            {
                "token": payload["token"],
                "user": UserPublicSerializer(
                    payload["user"],
                    context={"request": request, "include_private_profile": True},
                ).data,
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        username = user.username
        Token.objects.filter(user=user).delete()
        django_logout(request)
        record_security_event(
            event_type=SecurityAuditLog.EventType.LOGOUT,
            request=request,
            user=user,
            username=username,
            success=True,
            detail="logout success",
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def get_throttles(self):
        if self.request.method.upper() == "PATCH":
            return [ProfileUpdateRateThrottle()]
        return super().get_throttles()

    def get(self, request):
        try:
            user = request.user
            identity = UserPublicSerializer(
                user, context={"request": request, "include_private_profile": True},
            ).data
            view = request.query_params.get("view")
            headers = {"Cache-Control": "private, no-store"}
            if view == "session":
                return Response({"user": identity}, headers=headers)
            profile = {
                "user": identity,
                "profile_settings": UserProfileSettingsSerializer(user).data,
                "phone_verification": PhoneVerificationSerializer(
                    get_phone_verification(user) or PhoneVerification(user=user),
                    context={"request": request},
                ).data,
                **build_profile_summaries(user),
            }
            if view == "profile":
                return Response(profile, headers=headers)

            qa_enabled = is_qa_module_enabled()
            stats = {
                "star_count": ArticleStar.objects.filter(user=user).count(),
                "comment_count": ArticleComment.objects.filter(author=user).count(),
                "revision_count": RevisionProposal.objects.filter(
                    proposer=user
                ).count(),
                "issue_count": IssueTicket.objects.filter(author=user).count(),
                "question_count": Question.objects.filter(author=user).count()
                if qa_enabled
                else 0,
                "answer_count": Answer.objects.filter(author=user).count()
                if qa_enabled
                else 0,
                "article_count": Article.objects.filter(author=user).count(),
            }

            recent_events = exclude_qa_module_events(
                ContributionEvent.objects.filter(user=user)
            )[:20]
            starred_articles = filter_articles_visible_to(
                Article.objects.filter(stargazers__user=user), user,
            ).select_related("category", "author")[:10]

            return Response(
                {
                    **profile,
                    "stats": stats,
                    "recent_events": ContributionEventSerializer(
                        recent_events, many=True
                    ).data,
                    "starred_articles": ArticleSerializer(
                        starred_articles,
                        many=True,
                        context={"request": request},
                    ).data,
                },
                headers=headers,
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def patch(self, request):
        data = request.data
        if request.FILES.get("avatar_image"):
            data = verified_business_data(
                request,
                scene="upload_image",
                target=captcha_target("user", getattr(request.user, "id", "")),
            )
        serializer = UserProfileUpdateSerializer(
            request.user, data=data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "user": UserPublicSerializer(
                    request.user,
                    context={"request": request, "include_private_profile": True},
                ).data,
                "profile_settings": UserProfileSettingsSerializer(request.user).data,
            }
        )


class MeAccountCancellationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = verified_business_data(
            request,
            scene="account_cancel",
            target=captcha_target("user", getattr(request.user, "id", "")),
        )
        serializer = AccountCancellationSerializer(
            data=data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        target_id = user.id
        target_username = user.username
        placeholder = get_deleted_user_placeholder()

        with transaction.atomic():
            rollback_invitation_for_user(
                invitee=user,
                actor=user,
                note="account cancelled by invitee",
            )
            Token.objects.filter(user=user).delete()
            dynamic_cleanup = delete_user_dynamic_content_for_account_removal(
                source_user=user,
                operator=user,
            )
            reassign_deleted_user_display_relations(
                source_user=user,
                placeholder_user=placeholder,
            )
            reassign_protected_user_relations(
                source_user=user,
                placeholder_user=placeholder,
            )
            user.delete()

        record_security_event(
            event_type=SecurityAuditLog.EventType.USER_HARD_DELETED,
            request=request,
            user=None,
            username=target_username,
            success=True,
            detail=f"self-cancelled account #{target_id}",
            metadata={
                "target_user_id": target_id,
                "target_username": target_username,
                "dynamic_cleanup": dynamic_cleanup,
            },
        )

        return Response(
            {
                "detail": "Account cancelled successfully.",
                "id": target_id,
                "username": target_username,
            },
            status=status.HTTP_200_OK,
        )


class EmailChangeCodeView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]
    throttle_classes = [EmailChangeRequestRateThrottle]

    def post(self, request):
        data = verified_business_data(
            request,
            scene="bind_email",
            target=extract_email_target(request.data),
        )
        serializer = EmailChangeCodeSerializer(
            data=data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        record_security_event(
            event_type=SecurityAuditLog.EventType.EMAIL_CHANGE_REQUESTED,
            request=request,
            user=request.user,
            username=request.user.username,
            success=True,
            detail="email verification code sent",
            metadata={"target_email": str(request.data.get("email", "")).strip()},
        )
        return Response(payload, status=status.HTTP_200_OK)


class EmailChangeView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]
    throttle_classes = [EmailChangeConfirmRateThrottle]

    def post(self, request):
        serializer = EmailChangeSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        user = payload["user"]
        record_security_event(
            event_type=SecurityAuditLog.EventType.EMAIL_CHANGED,
            request=request,
            user=user,
            username=user.username,
            success=True,
            detail="email changed",
            metadata={"old_email": payload["old_email"], "new_email": user.email},
        )
        return Response(
            {
                "detail": "Email updated successfully.",
                "user": UserPublicSerializer(
                    user,
                    context={"request": request, "include_private_profile": True},
                ).data,
                "profile_settings": UserProfileSettingsSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class MeEventListView(generics.ListAPIView):
    serializer_class = ContributionEventSerializer
    permission_classes = [AuthenticatedAndNotBanned]

    def get_queryset(self):
        queryset = ContributionEvent.objects.filter(
            user=self.request.user
        ).select_related("user")
        queryset = exclude_qa_module_events(queryset)
        event_type = self.request.query_params.get("event_type")
        if event_type in dict(ContributionEvent.EventType.choices):
            queryset = queryset.filter(event_type=event_type)
        return queryset.order_by("-created_at")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class MeTrickListView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def get(self, request):
        try:
            current_entries = list(
                TrickEntry.objects.filter(author=request.user)
                .select_related("author", "reviewer")
                .prefetch_related("terms")
                .annotate(
                    like_count=Count("like_records", distinct=True),
                    downvote_count=Count("downvote_records", distinct=True),
                    is_liked=Exists(
                        TrickEntryLike.objects.filter(
                            user=request.user,
                            trick_entry_id=OuterRef("pk"),
                        )
                    ),
                    is_downvoted=Exists(
                        TrickEntryDownvote.objects.filter(
                            user=request.user,
                            trick_entry_id=OuterRef("pk"),
                        )
                    ),
                    is_mastered=Exists(
                        TrickEntryMastery.objects.filter(
                            user=request.user,
                            trick_entry_id=OuterRef("pk"),
                        )
                    ),
                )
                .order_by("-updated_at", "-id")
            )
            current_payload = TrickEntrySerializer(
                current_entries, many=True, context={"request": request}
            ).data

            records = []
            for item in current_payload:
                records.append(
                    {
                        **item,
                        "record_id": f"entry-{item['id']}",
                        "source": "entry",
                        "entry_id": item["id"],
                        "archive_id": None,
                        "term_ids": [term["id"] for term in item.get("terms") or []],
                        "previous_status": item.get("status") or "",
                        "deleted_at": None,
                    }
                )

            archive_queryset = DeletedContentArchive.objects.filter(
                target_type=TrickEntry.__name__,
                original_author=request.user,
            ).order_by("-created_at", "-id")

            archive_term_ids = set()
            for archive in archive_queryset:
                snapshot = archive.snapshot if isinstance(archive.snapshot, dict) else {}
                for term in snapshot.get("terms") or []:
                    term_id = term.get("id")
                    if isinstance(term_id, int):
                        archive_term_ids.add(term_id)

            archive_term_map = {
                term.id: term
                for term in TrickTerm.objects.filter(id__in=archive_term_ids)
            }

            for archive in archive_queryset:
                snapshot = archive.snapshot if isinstance(archive.snapshot, dict) else {}
                raw_terms = snapshot.get("terms") or []
                terms = []
                valid_term_ids = []
                for raw_term in raw_terms:
                    if not isinstance(raw_term, dict):
                        continue
                    term_id = raw_term.get("id")
                    term_label = str(raw_term.get("label") or "").strip()
                    term = archive_term_map.get(term_id)
                    if term is not None:
                        term_label = str(term.name or "").strip() or term_label
                        if (
                            term.is_active
                            and term.is_builtin
                            and term.slug in FIXED_TRICK_TERM_SLUGS
                        ):
                            valid_term_ids.append(term.id)
                    if term_id or term_label:
                        terms.append(
                            {
                                "id": term_id,
                                "name": term_label or f"词条 #{term_id}",
                                "slug": getattr(term, "slug", "") or "",
                            }
                        )

                keywords_text = str(snapshot.get("keywords_text") or "").strip()

                title = str(snapshot.get("title") or "").strip() or archive.title
                content_md = (
                    str(snapshot.get("content_md") or "").strip() or archive.content_md
                )
                previous_status = str(snapshot.get("status") or "").strip()
                review_note = str(snapshot.get("review_note") or "").strip()

                records.append(
                    {
                        "id": None,
                        "record_id": f"archive-{archive.id}",
                        "source": "deleted_archive",
                        "entry_id": None,
                        "archive_id": archive.id,
                        "target_id": archive.target_id,
                        "title": title,
                        "content_md": content_md,
                        "keywords_text": keywords_text,
                        "keywords": [item for item in keywords_text.split() if item],
                        "author": UserPublicSerializer(
                            request.user,
                            context={
                                "request": request,
                                "include_private_profile": True,
                            },
                        ).data,
                        "terms": terms,
                        "term_ids": valid_term_ids,
                        "like_count": 0,
                        "is_liked": False,
                        "downvote_count": 0,
                        "is_downvoted": False,
                        "status": "deleted",
                        "previous_status": previous_status,
                        "reviewer": None,
                        "review_note": review_note,
                        "reviewed_at": snapshot.get("reviewed_at"),
                        "contributors": [],
                        "created_at": snapshot.get("created_at") or archive.created_at,
                        "updated_at": snapshot.get("updated_at") or archive.updated_at,
                        "deleted_at": archive.created_at,
                    }
                )

            def _sort_key(item):
                return (
                    str(item.get("deleted_at") or item.get("updated_at") or ""),
                    str(item.get("record_id") or ""),
                )

            records.sort(key=_sort_key, reverse=True)
            return Response({"count": len(records), "results": records})
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class MeTrickResubmitDeletedView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def post(self, request):
        try:
            archive_id = request.data.get("archive_id")
            try:
                archive_id = int(archive_id)
            except (TypeError, ValueError):
                return Response(
                    {"archive_id": ["请选择要重新提交的已删除 trick。"]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            archive = DeletedContentArchive.objects.filter(
                id=archive_id,
                target_type=TrickEntry.__name__,
                original_author=request.user,
            ).first()
            if archive is None:
                return Response(
                    {"detail": "未找到对应的已删除 trick 记录。"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            payload = {
                "title": request.data.get("title", ""),
                "content_md": request.data.get("content_md", ""),
                "keywords_text": request.data.get("keywords_text", ""),
            }
            if "term_ids" in request.data:
                payload["term_ids"] = request.data.get("term_ids")
            else:
                snapshot = archive.snapshot if isinstance(archive.snapshot, dict) else {}
                payload["term_ids"] = [
                    item.get("id")
                    for item in (snapshot.get("terms") or [])
                    if isinstance(item, dict) and item.get("id")
                ]

            serializer = TrickEntrySerializer(data=payload, context={"request": request})
            serializer.is_valid(raise_exception=True)

            is_direct_publish = is_manager(request.user)
            next_status = (
                TrickEntry.Status.APPROVED
                if is_direct_publish
                else TrickEntry.Status.PENDING
            )
            entry = serializer.save(
                author=request.user,
                status=next_status,
                reviewer=request.user if is_direct_publish else None,
                review_note="manager_direct_publish" if is_direct_publish else "",
                reviewed_at=timezone.now() if is_direct_publish else None,
            )
            _approval_event, approval_created = award_trick_approval_if_needed(
                entry, actor=request.user
            )
            log_event(
                request.user,
                (
                    ContributionEvent.EventType.ADMIN
                    if is_direct_publish
                    else ContributionEvent.EventType.ISSUE
                ),
                entry,
                {
                    "action": (
                        "resubmit_deleted_trick_entry_direct_publish"
                        if is_direct_publish
                        else "resubmit_deleted_trick_entry"
                    ),
                    "source_archive_id": archive.id,
                    "status": next_status,
                },
            )
            return Response(
                self._serialize_entry(entry, request),
                status=status.HTTP_201_CREATED,
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def _serialize_entry(self, entry, request):
        entry = (
            TrickEntry.objects.select_related("author", "reviewer")
            .prefetch_related("terms")
            .annotate(
                like_count=Count("like_records", distinct=True),
                downvote_count=Count("downvote_records", distinct=True),
                is_liked=Exists(
                    TrickEntryLike.objects.filter(
                        user=request.user,
                        trick_entry_id=OuterRef("pk"),
                    )
                ),
                is_downvoted=Exists(
                    TrickEntryDownvote.objects.filter(
                        user=request.user,
                        trick_entry_id=OuterRef("pk"),
                    )
                ),
            )
            .get(pk=entry.pk)
        )
        return TrickEntrySerializer(entry, context={"request": request}).data


class MeTrickContributionView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]
    page_size = 10

    def get(self, request):
        try:
            queryset = (
                TrickContributionEvent.objects.filter(user=request.user)
                .select_related("actor", "trick_entry")
                .order_by("-created_at", "-id")
            )
            try:
                page = int(request.query_params.get("page", 1))
            except (TypeError, ValueError):
                page = 1
            page = max(1, page)
            count = queryset.count()
            total_pages = max(1, (count + self.page_size - 1) // self.page_size)
            page = min(page, total_pages)
            start = (page - 1) * self.page_size
            end = start + self.page_size
            events = TrickContributionEventSerializer(
                queryset[start:end], many=True, context={"request": request}
            ).data
            return Response(
                {
                    "score": get_trick_contribution_score(request.user),
                    "like_threshold": TRICK_LIKE_MIN_SCORE,
                    "downvote_threshold": TRICK_DOWNVOTE_MIN_SCORE,
                    "delete_review_threshold": TRICK_DELETE_REVIEW_THRESHOLD,
                    "can_like": get_trick_contribution_score(request.user)
                    >= TRICK_LIKE_MIN_SCORE,
                    "can_downvote": get_trick_contribution_score(request.user)
                    >= TRICK_DOWNVOTE_MIN_SCORE,
                    "count": count,
                    "page": page,
                    "page_size": self.page_size,
                    "total_pages": total_pages,
                    "next": page + 1 if page < total_pages else None,
                    "previous": page - 1 if page > 1 else None,
                    "results": events,
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class MeSecurityEventListView(generics.ListAPIView):
    serializer_class = SelfSecurityAuditLogSerializer
    permission_classes = [AuthenticatedAndNotBanned]

    def get_queryset(self):
        user = self.request.user
        queryset = SecurityAuditLog.objects.filter(user=user)

        event_type = self.request.query_params.get("event_type")
        if event_type in dict(SecurityAuditLog.EventType.choices):
            queryset = queryset.filter(event_type=event_type)

        success = self.request.query_params.get("success")
        if success == "1":
            queryset = queryset.filter(success=True)
        elif success == "0":
            queryset = queryset.filter(success=False)

        return queryset.order_by("-created_at")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class MeSecuritySummaryView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def get(self, request):
        try:
            try:
                window_hours = int(request.query_params.get("window_hours", 24))
            except (TypeError, ValueError):
                window_hours = 24
            window_hours = min(max(window_hours, 1), 168)

            user = request.user
            cutoff = timezone.now() - timedelta(hours=window_hours)
            queryset = SecurityAuditLog.objects.filter(
                user=user,
                created_at__gte=cutoff,
            )

            login_failures = queryset.filter(
                event_type__in=[
                    SecurityAuditLog.EventType.LOGIN_FAILED,
                    SecurityAuditLog.EventType.LOGIN_LOCKED,
                    SecurityAuditLog.EventType.LOGIN_DENIED,
                ]
            )
            top_failed_ips = (
                login_failures.exclude(ip_address__isnull=True)
                .exclude(ip_address="")
                .values("ip_address")
                .annotate(count=Count("id"))
                .order_by("-count", "ip_address")[:5]
            )

            return Response(
                {
                    "window_hours": window_hours,
                    "since": timezone.localtime(cutoff).isoformat(),
                    "totals": {
                        "events": queryset.count(),
                        "login_failed": queryset.filter(
                            event_type=SecurityAuditLog.EventType.LOGIN_FAILED
                        ).count(),
                        "login_locked": queryset.filter(
                            event_type=SecurityAuditLog.EventType.LOGIN_LOCKED
                        ).count(),
                        "login_denied": queryset.filter(
                            event_type=SecurityAuditLog.EventType.LOGIN_DENIED
                        ).count(),
                        "password_changed": queryset.filter(
                            event_type=SecurityAuditLog.EventType.PASSWORD_CHANGED
                        ).count(),
                    },
                    "top_failed_ips": list(top_failed_ips),
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class MeCompetitionNoticeListView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def get(self, request):
        try:
            queryset = (
                CompetitionNotice.objects.filter(created_by=request.user)
                .select_related("created_by", "updated_by", "reviewer", "revision_of")
                .order_by("-updated_at", "-id")
            )
            data = CompetitionNoticeSerializer(
                queryset, many=True, context={"request": request}
            ).data
            return Response({"count": len(data), "results": data})
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class MeCompetitionPracticeProposalListView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def get(self, request):
        try:
            queryset = (
                CompetitionPracticeLinkProposal.objects.filter(proposer=request.user)
                .select_related("target_entry", "proposer", "reviewer")
                .order_by("-created_at", "-id")
            )
            data = CompetitionPracticeLinkProposalSerializer(
                queryset, many=True, context={"request": request}
            ).data
            return Response({"count": len(data), "results": data})
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class ChangePasswordCodeView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]
    throttle_classes = [PasswordChangeRequestRateThrottle]

    def post(self, request):
        data = verified_business_data(
            request,
            scene="change_password_code",
            target=captcha_target("user", getattr(request.user, "id", "")),
        )
        serializer = PasswordChangeCodeSerializer(
            data=data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        record_security_event(
            event_type=SecurityAuditLog.EventType.PASSWORD_CHANGE_REQUESTED,
            request=request,
            user=request.user,
            username=request.user.username,
            success=True,
            detail="password change code sent",
        )
        return Response(payload, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    permission_classes = [AuthenticatedAndNotBanned]
    throttle_classes = [PasswordChangeConfirmRateThrottle]

    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        payload = serializer.save()
        user = payload["user"]
        token = payload["token"]
        record_security_event(
            event_type=SecurityAuditLog.EventType.PASSWORD_CHANGED,
            request=request,
            user=user,
            username=user.username,
            success=True,
            detail="password changed",
        )
        return Response({"detail": "Password changed successfully.", "token": token})


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    queryset = Category.objects.select_related("parent").all()

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        include_hidden = self.request.query_params.get("include_hidden") == "1"

        can_access_hidden = can_access_non_public_items(
            user=user,
            action=getattr(self, "action", ""),
            explicit_include=include_hidden,
            permission_check=is_manager,
        )
        if not can_access_hidden:
            queryset = queryset.filter(is_visible=True)

        if self.request.query_params.get("top_level") == "1":
            queryset = queryset.filter(parent__isnull=True)

        parent = self.request.query_params.get("parent")
        if parent:
            queryset = queryset.filter(parent_id=parent)

        return queryset.order_by("order", "name")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parent = serializer.validated_data.get("parent")
        save_kwargs = {}
        if request.data.get("order", None) in {"", None}:
            save_kwargs["order"] = get_next_order_value(
                Category.objects.filter(parent=parent), "order"
            )
        category = serializer.save(**save_kwargs)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            category,
            {"action": "create_category"},
        )
        headers = self.get_success_headers(serializer.data)
        return Response(
            serializer.data, status=status.HTTP_201_CREATED, headers=headers
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        category = self.get_object()
        serializer = self.get_serializer(category, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            category,
            {"action": "update_category"},
        )
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            category,
            {"action": "delete_category"},
        )
        return super().destroy(request, *args, **kwargs)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="move",
    )
    def move(self, request, pk=None):
        category = self.get_object()
        direction = parse_move_direction(request)
        if not direction:
            return Response(
                {"detail": "direction must be up or down."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        moved = move_ordered_instance(
            instance=category,
            queryset=Category.objects.filter(parent=category.parent),
            order_field="order",
            direction=direction,
        )
        if not moved:
            return Response(
                {"detail": "Category is already at the edge."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        category.refresh_from_db()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            category,
            {"action": f"move_category_{direction}"},
        )
        return Response(self.get_serializer(category).data)


class CatalogPagination(PageNumberPagination):
    page_size_query_param = "page_size"
    max_page_size = 100


class ArticleViewSet(ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = ArticleSerializer
    pagination_class = CatalogPagination
    queryset = Article.objects.select_related("category", "author", "last_editor").all()
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def get_permissions(self):
        if self.action in {
            "list",
            "retrieve",
            "export_markdown_bundle",
            "export_pdf",
            "export_collection_markdown_bundle",
            "export_collection_pdf",
        }:
            return [AllowAny()]
        if self.action in {"star", "unstar", "mine", "starred"}:
            return [AuthenticatedAndNotBanned()]
        if self.action in {"publish", "bulk_moderate"}:
            return [AuthenticatedAndNotBanned()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ArticleDetailSerializer
        return super().get_serializer_class()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["allow_public_avatar"] = True
        return context

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "retrieve" or (
            self.action in {"list", "mine", "starred"}
            and self.request.query_params.get("view") != "outline"
        ):
            # Separate counts avoid a comments × stars join and keep the
            # global star total intact when filtering to a user's bookmarks.
            def article_count(model):
                counts = (
                    model.objects.filter(article_id=OuterRef("pk"))
                    .order_by().values("article_id").annotate(total=Count("pk")).values("total")
                )
                return Coalesce(Subquery(counts, output_field=IntegerField()), 0)

            user = self.request.user
            queryset = queryset.annotate(
                total_stars=article_count(ArticleStar),
                total_comments=article_count(ArticleComment),
                starred_by_me=(
                    Exists(ArticleStar.objects.filter(article_id=OuterRef("pk"), user=user))
                    if user.is_authenticated else Value(False)
                ),
            )
        if self.action == "retrieve":
            queryset = queryset.prefetch_related(
                Prefetch(
                    "revision_proposals",
                    queryset=RevisionProposal.objects.filter(
                        status=RevisionProposal.Status.APPROVED
                    ).select_related("proposer"),
                    to_attr="approved_revision_proposals",
                )
            )
        user = self.request.user
        manager = is_manager(user)
        queryset = filter_articles_visible_to(queryset, user)

        category = self.request.query_params.get("category")
        if category:
            category = category.strip()
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__slug=category)

        if manager:
            status_filter = self.request.query_params.get("status")
            if status_filter in dict(Article.Status.choices):
                queryset = queryset.filter(status=status_filter)

            author_filter = self.request.query_params.get("author")
            if author_filter:
                author_filter = author_filter.strip()
                if author_filter.isdigit():
                    queryset = queryset.filter(author_id=int(author_filter))
                else:
                    queryset = queryset.filter(
                        author__username__icontains=author_filter
                    )

        search = self.request.query_params.get("search")
        if search:
            search = search.strip()
            tokens = [
                token
                for token in re.split(r"[\s\u3000\.,，。:：/\\-]+", search)
                if token
            ]
            if tokens:
                try:
                    token_query = Q()
                    for token in tokens:
                        token_query &= Q(title__icontains=token) | Q(
                            summary__icontains=token
                        )
                    queryset = queryset.filter(token_query)
                except DatabaseError:
                    queryset = self._python_search_fallback(queryset, tokens)

        featured_only = self.request.query_params.get("featured") == "1"
        if featured_only:
            queryset = queryset.filter(is_featured=True)

        order = self.request.query_params.get("order")
        if order == "oldest":
            return queryset.order_by("updated_at")
        if order == "created_oldest":
            return queryset.order_by("created_at")
        if order == "created_newest":
            return queryset.order_by("-created_at")
        if order == "updated_newest":
            return queryset.order_by("-updated_at")
        if order == "updated_oldest":
            return queryset.order_by("updated_at")
        return queryset.order_by("display_order", "id")

    def list(self, request, *args, **kwargs):
        try:
            if request.query_params.get("view") == "outline":
                rows = self.filter_queryset(self.get_queryset()).values(
                    "id", "title", "category", "display_order"
                )
                return self.get_paginated_response(self.paginate_queryset(rows))
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def _python_search_fallback(self, queryset, tokens):
        matched_ids = []
        for article in queryset.only("id", "title", "summary"):
            text = f"{article.title or ''}\n{article.summary or ''}".lower()
            if all(token.lower() in text for token in tokens):
                matched_ids.append(article.id)
        return queryset.filter(id__in=matched_ids)

    def retrieve(self, request, *args, **kwargs):
        article = self.get_object()
        user = request.user
        is_owner = user.is_authenticated and article.author_id == user.id
        if article.status != Article.Status.PUBLISHED and not (
            is_owner or can_moderate_category(user, article.category)
        ):
            return Response(
                {"detail": "Article is not visible."}, status=status.HTTP_404_NOT_FOUND
            )

        Article.objects.filter(pk=article.pk).update(view_count=F("view_count") + 1)
        article.refresh_from_db(fields=["view_count"])
        serializer = self.get_serializer(article)
        return Response(serializer.data)

    @action(
        detail=True,
        methods=["get"],
        permission_classes=[AllowAny],
        url_path="export-markdown-bundle",
    )
    def export_markdown_bundle(self, request, pk=None):
        return export_feature_disabled_response()
        article = self.get_object()
        user = request.user
        is_owner = user.is_authenticated and article.author_id == user.id
        if article.status != Article.Status.PUBLISHED and not (
            is_owner or can_moderate_category(user, article.category)
        ):
            return Response(
                {"detail": "Article is not visible."}, status=status.HTTP_404_NOT_FOUND
            )

        markdown_content = article.content_md or ""
        markdown_name = f"{sanitize_export_filename(article.title, fallback=f'article-{article.id}')}.md"

        buffer = io.BytesIO()
        with zipfile.ZipFile(
            buffer, mode="w", compression=zipfile.ZIP_DEFLATED
        ) as zip_file:
            zip_file.writestr(markdown_name, markdown_content.encode("utf-8"))
            # Keep a stable assets directory in package even when no image is found.
            zip_file.writestr("assets/", b"")

            assets_root = resolve_wiki_assets_root()
            if assets_root:
                added_paths = set()
                for image_src in extract_markdown_image_sources(markdown_content):
                    relative_path = normalize_markdown_asset_path(image_src)
                    if not relative_path or relative_path in added_paths:
                        continue
                    source_path = (assets_root / relative_path).resolve()
                    try:
                        source_path.relative_to(assets_root.resolve())
                    except ValueError:
                        continue
                    if not source_path.exists() or not source_path.is_file():
                        continue
                    zip_file.write(source_path, arcname=f"assets/{relative_path}")
                    added_paths.add(relative_path)

        buffer.seek(0)
        export_name = sanitize_export_filename(
            article.title, fallback=f"article-{article.id}"
        )
        response = HttpResponse(buffer.getvalue(), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{export_name}.zip"'
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    @action(
        detail=True,
        methods=["get"],
        permission_classes=[AllowAny],
        url_path="export-pdf",
    )
    def export_pdf(self, request, pk=None):
        return export_feature_disabled_response()
        article = self.get_object()
        user = request.user
        is_owner = user.is_authenticated and article.author_id == user.id
        if article.status != Article.Status.PUBLISHED and not (
            is_owner or can_moderate_category(user, article.category)
        ):
            return Response(
                {"detail": "Article is not visible."}, status=status.HTTP_404_NOT_FOUND
            )

        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
            from reportlab.platypus import Image as PdfImage
            from reportlab.platypus import (
                Paragraph,
                Preformatted,
                SimpleDocTemplate,
                Spacer,
            )
        except Exception as exc:
            return Response(
                {
                    "detail": "PDF 导出依赖缺失，请执行 `venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt`。",
                    "error": str(exc),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        from xml.sax.saxutils import escape

        try:
            pdfmetrics.getFont("STSong-Light")
        except KeyError:
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

        page_width, _page_height = A4
        content_width = page_width - (18 * mm) * 2

        title_style = ParagraphStyle(
            "ArticlePdfTitle",
            fontName="STSong-Light",
            fontSize=24,
            leading=30,
            spaceAfter=6,
        )
        meta_style = ParagraphStyle(
            "ArticlePdfMeta",
            fontName="STSong-Light",
            fontSize=10,
            textColor="#6b7280",
            leading=14,
            spaceAfter=10,
        )
        heading_style_map = {
            1: ParagraphStyle(
                "ArticlePdfH1",
                fontName="STSong-Light",
                fontSize=21,
                leading=28,
                spaceBefore=8,
                spaceAfter=4,
            ),
            2: ParagraphStyle(
                "ArticlePdfH2",
                fontName="STSong-Light",
                fontSize=18,
                leading=24,
                spaceBefore=8,
                spaceAfter=4,
            ),
            3: ParagraphStyle(
                "ArticlePdfH3",
                fontName="STSong-Light",
                fontSize=15,
                leading=21,
                spaceBefore=6,
                spaceAfter=3,
            ),
            4: ParagraphStyle(
                "ArticlePdfH4",
                fontName="STSong-Light",
                fontSize=13,
                leading=18,
                spaceBefore=5,
                spaceAfter=3,
            ),
            5: ParagraphStyle(
                "ArticlePdfH5",
                fontName="STSong-Light",
                fontSize=12,
                leading=17,
                spaceBefore=4,
                spaceAfter=2,
            ),
            6: ParagraphStyle(
                "ArticlePdfH6",
                fontName="STSong-Light",
                fontSize=11,
                leading=16,
                spaceBefore=4,
                spaceAfter=2,
            ),
        }
        body_style = ParagraphStyle(
            "ArticlePdfBody",
            fontName="STSong-Light",
            fontSize=11,
            leading=18,
            spaceAfter=4,
        )
        quote_style = ParagraphStyle(
            "ArticlePdfQuote",
            parent=body_style,
            leftIndent=10,
            textColor="#425466",
        )
        code_style = ParagraphStyle(
            "ArticlePdfCode",
            fontName="Courier",
            fontSize=9.6,
            leading=13,
            backColor="#f3f4f6",
            borderPadding=6,
            leftIndent=4,
            rightIndent=4,
            spaceBefore=3,
            spaceAfter=6,
        )

        story = [
            Paragraph(escape(article.title or f"Article {article.id}"), title_style),
            Paragraph(
                escape(
                    f"作者 {get_public_username(article.author)} · 更新于 {timezone.localtime(article.updated_at).strftime('%Y-%m-%d %H:%M')}"
                ),
                meta_style,
            ),
            Spacer(1, 2),
        ]

        code_lines = []
        in_code_block = False
        image_buffers = []

        for raw_line in (article.content_md or "").splitlines():
            line = raw_line.rstrip("\n")
            stripped = line.strip()

            if stripped.startswith("```"):
                if in_code_block:
                    if code_lines:
                        story.append(Preformatted("\n".join(code_lines), code_style))
                        code_lines = []
                in_code_block = not in_code_block
                continue

            if in_code_block:
                code_lines.append(line)
                continue

            if not stripped:
                story.append(Spacer(1, 4))
                continue

            image_sources = extract_markdown_image_sources(stripped)
            if image_sources:
                image_path = resolve_markdown_image_file(image_sources[0])
                if image_path:
                    try:
                        # Downscale large source images to reduce export size and avoid blank rendering in some viewers.
                        from PIL import Image as PilImage, ImageOps

                        with PilImage.open(image_path) as source_img:
                            source_img = ImageOps.exif_transpose(source_img)
                            source_img.thumbnail((1800, 1800))
                            optimized_buffer = io.BytesIO()
                            if source_img.mode in {"RGB", "L"}:
                                source_img.save(
                                    optimized_buffer,
                                    format="JPEG",
                                    quality=86,
                                    optimize=True,
                                    progressive=True,
                                )
                            else:
                                source_img.save(
                                    optimized_buffer, format="PNG", optimize=True
                                )
                            optimized_buffer.seek(0)
                            image_buffers.append(optimized_buffer)
                            image = PdfImage(optimized_buffer)
                        image._restrictSize(content_width, 150 * mm)
                        story.append(image)
                        story.append(Spacer(1, 5))
                        continue
                    except Exception:
                        # Fall back to plain text below if image decoding fails.
                        pass

            if stripped.startswith("#"):
                level = len(stripped) - len(stripped.lstrip("#"))
                level = max(1, min(6, level))
                heading_text = markdown_line_to_plain_text(stripped[level:])
                if heading_text:
                    story.append(
                        Paragraph(escape(heading_text), heading_style_map[level])
                    )
                continue

            if re.match(r"^[-*+]\s+", stripped):
                bullet_text = markdown_line_to_plain_text(
                    re.sub(r"^[-*+]\s+", "", stripped, count=1)
                )
                if bullet_text:
                    story.append(Paragraph(f"• {escape(bullet_text)}", body_style))
                continue

            if re.match(r"^\d+\.\s+", stripped):
                story.append(
                    Paragraph(escape(markdown_line_to_plain_text(stripped)), body_style)
                )
                continue

            if stripped.startswith(">"):
                quote_text = markdown_line_to_plain_text(stripped[1:])
                if quote_text:
                    story.append(Paragraph(escape(quote_text), quote_style))
                continue

            normal_text = markdown_line_to_plain_text(stripped)
            if normal_text:
                story.append(Paragraph(escape(normal_text), body_style))

        if code_lines:
            story.append(Preformatted("\n".join(code_lines), code_style))

        if len(story) <= 3:
            story.append(Paragraph("（正文为空）", body_style))

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=article.title,
            author=get_public_username(article.author),
        )
        doc.build(story)
        buffer.seek(0)

        export_name = sanitize_export_filename(
            article.title, fallback=f"article-{article.id}"
        )
        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{export_name}.pdf"'
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    def _export_queryset_for_collection(self):
        queryset = self.get_queryset().select_related("category", "author")
        return queryset.order_by("category__order", "category__name", "id")

    def _export_collection_name(self):
        category_param = (self.request.query_params.get("category") or "").strip()
        search_param = (self.request.query_params.get("search") or "").strip()

        if category_param:
            category = None
            if category_param.isdigit():
                category = Category.objects.filter(id=int(category_param)).first()
            else:
                category = Category.objects.filter(slug=category_param).first()
            if category:
                return sanitize_export_filename(category.name, fallback="wiki")

        if search_param:
            return sanitize_export_filename(search_param, fallback="wiki-search")
        return "wiki-export"

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AllowAny],
        url_path="export-collection-markdown-bundle",
    )
    def export_collection_markdown_bundle(self, request):
        return export_feature_disabled_response()
        articles = list(self._export_queryset_for_collection())
        if not articles:
            return Response(
                {"detail": "No articles to export."}, status=status.HTTP_404_NOT_FOUND
            )

        markdown_parts = []
        for index, article in enumerate(articles, start=1):
            markdown_parts.append(f"# {article.title or f'Article {article.id}'}")
            if article.summary:
                markdown_parts.append(f"> {article.summary}")
            markdown_parts.append(article.content_md or "")
            if index != len(articles):
                markdown_parts.append("\n---\n")
        markdown_content = "\n\n".join(markdown_parts).strip() + "\n"

        export_name = self._export_collection_name()
        markdown_name = f"{export_name}.md"

        buffer = io.BytesIO()
        with zipfile.ZipFile(
            buffer, mode="w", compression=zipfile.ZIP_DEFLATED
        ) as zip_file:
            zip_file.writestr(markdown_name, markdown_content.encode("utf-8"))
            zip_file.writestr("assets/", b"")

            assets_root = resolve_wiki_assets_root()
            if assets_root:
                assets_root_resolved = assets_root.resolve()
                added_paths = set()
                for article in articles:
                    for image_src in extract_markdown_image_sources(
                        article.content_md or ""
                    ):
                        relative_path = normalize_markdown_asset_path(image_src)
                        if not relative_path or relative_path in added_paths:
                            continue
                        source_path = (assets_root_resolved / relative_path).resolve()
                        try:
                            source_path.relative_to(assets_root_resolved)
                        except ValueError:
                            continue
                        if not source_path.exists() or not source_path.is_file():
                            continue
                        zip_file.write(source_path, arcname=f"assets/{relative_path}")
                        added_paths.add(relative_path)

        buffer.seek(0)
        response = HttpResponse(buffer.getvalue(), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{export_name}.zip"'
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AllowAny],
        url_path="export-collection-pdf",
    )
    def export_collection_pdf(self, request):
        return export_feature_disabled_response()
        articles = list(self._export_queryset_for_collection())
        if not articles:
            return Response(
                {"detail": "No articles to export."}, status=status.HTTP_404_NOT_FOUND
            )

        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.units import mm
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
            from reportlab.platypus import (
                Image as PdfImage,
                Paragraph,
                Preformatted,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
        except Exception as exc:
            return Response(
                {
                    "detail": "PDF 导出依赖缺失，请执行 `venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt`。",
                    "error": str(exc),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        from xml.sax.saxutils import escape

        try:
            pdfmetrics.getFont("STSong-Light")
        except KeyError:
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

        table_separator_pattern = re.compile(
            r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$"
        )

        def split_table_row(line: str):
            text = (line or "").strip()
            if text.startswith("|"):
                text = text[1:]
            if text.endswith("|"):
                text = text[:-1]
            return [cell.strip() for cell in text.split("|")]

        page_width, _page_height = A4
        content_width = page_width - (18 * mm) * 2

        title_style = ParagraphStyle(
            "CollectionPdfTitle",
            fontName="STSong-Light",
            fontSize=24,
            leading=30,
            spaceAfter=8,
        )
        article_title_style = ParagraphStyle(
            "CollectionPdfArticleTitle",
            fontName="STSong-Light",
            fontSize=19,
            leading=26,
            spaceBefore=8,
            spaceAfter=5,
        )
        meta_style = ParagraphStyle(
            "CollectionPdfMeta",
            fontName="STSong-Light",
            fontSize=10,
            textColor="#6b7280",
            leading=14,
            spaceAfter=8,
        )
        heading_style_map = {
            1: ParagraphStyle(
                "CollectionPdfH1",
                fontName="STSong-Light",
                fontSize=20,
                leading=27,
                spaceBefore=8,
                spaceAfter=4,
            ),
            2: ParagraphStyle(
                "CollectionPdfH2",
                fontName="STSong-Light",
                fontSize=17,
                leading=23,
                spaceBefore=7,
                spaceAfter=4,
            ),
            3: ParagraphStyle(
                "CollectionPdfH3",
                fontName="STSong-Light",
                fontSize=15,
                leading=20,
                spaceBefore=6,
                spaceAfter=3,
            ),
            4: ParagraphStyle(
                "CollectionPdfH4",
                fontName="STSong-Light",
                fontSize=13,
                leading=18,
                spaceBefore=5,
                spaceAfter=3,
            ),
            5: ParagraphStyle(
                "CollectionPdfH5",
                fontName="STSong-Light",
                fontSize=12,
                leading=17,
                spaceBefore=4,
                spaceAfter=2,
            ),
            6: ParagraphStyle(
                "CollectionPdfH6",
                fontName="STSong-Light",
                fontSize=11,
                leading=16,
                spaceBefore=4,
                spaceAfter=2,
            ),
        }
        body_style = ParagraphStyle(
            "CollectionPdfBody",
            fontName="STSong-Light",
            fontSize=11,
            leading=18,
            spaceAfter=4,
        )
        quote_style = ParagraphStyle(
            "CollectionPdfQuote",
            parent=body_style,
            leftIndent=10,
            textColor="#425466",
        )
        code_style = ParagraphStyle(
            "CollectionPdfCode",
            fontName="Courier",
            fontSize=9.5,
            leading=13,
            backColor="#f3f4f6",
            borderPadding=6,
            leftIndent=4,
            rightIndent=4,
            spaceBefore=3,
            spaceAfter=6,
        )

        story = [Paragraph(escape("AlgoWiki 内容导出"), title_style)]
        image_buffers = []

        for article in articles:
            story.append(
                Paragraph(
                    escape(article.title or f"Article {article.id}"),
                    article_title_style,
                )
            )
            story.append(
                Paragraph(
                    escape(
                        f"作者 {get_public_username(article.author)} · 更新于 {timezone.localtime(article.updated_at).strftime('%Y-%m-%d %H:%M')}"
                    ),
                    meta_style,
                )
            )
            if article.summary:
                summary_text = markdown_line_to_plain_text(article.summary)
                if summary_text:
                    story.append(Paragraph(escape(summary_text), body_style))
                    story.append(Spacer(1, 2))

            code_lines = []
            in_code_block = False
            lines = (article.content_md or "").splitlines()
            line_index = 0

            while line_index < len(lines):
                line = lines[line_index].rstrip("\n")
                stripped = line.strip()

                if stripped.startswith("```"):
                    if in_code_block and code_lines:
                        story.append(Preformatted("\n".join(code_lines), code_style))
                        code_lines = []
                    in_code_block = not in_code_block
                    line_index += 1
                    continue

                if in_code_block:
                    code_lines.append(line)
                    line_index += 1
                    continue

                if not stripped:
                    story.append(Spacer(1, 4))
                    line_index += 1
                    continue

                if (
                    "|" in stripped
                    and line_index + 1 < len(lines)
                    and table_separator_pattern.match(lines[line_index + 1].strip())
                ):
                    header_cells = split_table_row(stripped)
                    rows = []
                    line_index += 2
                    while line_index < len(lines):
                        candidate = lines[line_index].strip()
                        if not candidate or "|" not in candidate:
                            break
                        rows.append(split_table_row(candidate))
                        line_index += 1

                    col_count = max(
                        [len(header_cells)] + [len(row) for row in rows] + [1]
                    )

                    def normalize_cells(cells):
                        normalized = [
                            markdown_line_to_plain_text(cell)
                            for cell in cells[:col_count]
                        ]
                        while len(normalized) < col_count:
                            normalized.append("")
                        return normalized

                    table_data = [normalize_cells(header_cells)] + [
                        normalize_cells(row) for row in rows
                    ]
                    if table_data:
                        table = Table(table_data, hAlign="LEFT")
                        table.setStyle(
                            TableStyle(
                                [
                                    (
                                        "GRID",
                                        (0, 0),
                                        (-1, -1),
                                        0.6,
                                        colors.HexColor("#c7cfdc"),
                                    ),
                                    (
                                        "BACKGROUND",
                                        (0, 0),
                                        (-1, 0),
                                        colors.HexColor("#eef3fb"),
                                    ),
                                    ("FONTNAME", (0, 0), (-1, -1), "STSong-Light"),
                                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                                ]
                            )
                        )
                        story.append(table)
                        story.append(Spacer(1, 6))
                    continue

                image_sources = extract_markdown_image_sources(stripped)
                if image_sources:
                    image_path = resolve_markdown_image_file(image_sources[0])
                    if image_path:
                        try:
                            from PIL import Image as PilImage, ImageOps

                            with PilImage.open(image_path) as source_img:
                                source_img = ImageOps.exif_transpose(source_img)
                                source_img.thumbnail((1800, 1800))
                                optimized_buffer = io.BytesIO()
                                if source_img.mode in {"RGB", "L"}:
                                    source_img.save(
                                        optimized_buffer,
                                        format="JPEG",
                                        quality=86,
                                        optimize=True,
                                        progressive=True,
                                    )
                                else:
                                    source_img.save(
                                        optimized_buffer, format="PNG", optimize=True
                                    )
                                optimized_buffer.seek(0)
                                image_buffers.append(optimized_buffer)
                                image = PdfImage(optimized_buffer)
                            image._restrictSize(content_width, 150 * mm)
                            story.append(image)
                            story.append(Spacer(1, 6))
                            line_index += 1
                            continue
                        except Exception:
                            pass

                if stripped.startswith("#"):
                    level = len(stripped) - len(stripped.lstrip("#"))
                    level = max(1, min(6, level))
                    heading_text = markdown_line_to_plain_text(stripped[level:])
                    if heading_text:
                        story.append(
                            Paragraph(escape(heading_text), heading_style_map[level])
                        )
                    line_index += 1
                    continue

                if re.match(r"^[-*+]\s+", stripped):
                    bullet_text = markdown_line_to_plain_text(
                        re.sub(r"^[-*+]\s+", "", stripped, count=1)
                    )
                    if bullet_text:
                        story.append(Paragraph(f"• {escape(bullet_text)}", body_style))
                    line_index += 1
                    continue

                if re.match(r"^\d+\.\s+", stripped):
                    ordered_text = markdown_line_to_plain_text(stripped)
                    if ordered_text:
                        story.append(Paragraph(escape(ordered_text), body_style))
                    line_index += 1
                    continue

                if stripped.startswith(">"):
                    quote_text = markdown_line_to_plain_text(stripped[1:])
                    if quote_text:
                        story.append(Paragraph(escape(quote_text), quote_style))
                    line_index += 1
                    continue

                normal_text = markdown_line_to_plain_text(stripped)
                if normal_text:
                    story.append(Paragraph(escape(normal_text), body_style))
                line_index += 1

            if code_lines:
                story.append(Preformatted("\n".join(code_lines), code_style))

            story.append(Spacer(1, 10))

        buffer = io.BytesIO()
        export_name = self._export_collection_name()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=export_name,
            author="AlgoWiki",
        )
        doc.build(story)
        buffer.seek(0)

        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{export_name}.pdf"'
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    def create(self, request, *args, **kwargs):
        if request.user.is_banned:
            return Response(
                {"detail": "Banned users cannot create content."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = serializer.validated_data["category"]
        if not can_moderate_category(request.user, category):
            return Response(
                {"detail": "You cannot publish in this category."},
                status=status.HTTP_403_FORBIDDEN,
            )

        save_kwargs = {"author": request.user, "last_editor": request.user}
        if request.data.get("display_order", None) in {"", None}:
            save_kwargs["display_order"] = get_next_order_value(
                Article.objects.filter(category=category),
                "display_order",
            )

        article = serializer.save(**save_kwargs)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            article,
            {"action": "create_article"},
        )
        return Response(
            self.get_serializer(article).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        article = self.get_object()
        if not can_moderate_category(request.user, article.category):
            return Response(
                {"detail": "No permission to edit this article."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if article.is_locked and not is_manager(request.user):
            return Response(
                {"detail": "This article is locked."}, status=status.HTTP_403_FORBIDDEN
            )

        serializer = self.get_serializer(article, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        next_category = serializer.validated_data.get("category", article.category)
        if not can_moderate_category(request.user, next_category):
            return Response(
                {"detail": "You cannot move this article to the target category."},
                status=status.HTTP_403_FORBIDDEN,
            )
        save_kwargs = {"last_editor": request.user}
        if next_category != article.category and request.data.get(
            "display_order", None
        ) in {"", None}:
            save_kwargs["display_order"] = get_next_order_value(
                Article.objects.filter(category=next_category).exclude(pk=article.pk),
                "display_order",
            )
        serializer.save(**save_kwargs)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            article,
            {"action": "update_article"},
        )
        return Response(serializer.data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="move",
    )
    def move(self, request, pk=None):
        article = self.get_object()
        if not can_moderate_category(request.user, article.category):
            return Response(
                {"detail": "No permission to move this article."},
                status=status.HTTP_403_FORBIDDEN,
            )

        direction = parse_move_direction(request)
        if not direction:
            return Response(
                {"detail": "direction must be up or down."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        moved = move_ordered_instance(
            instance=article,
            queryset=Article.objects.filter(category=article.category),
            order_field="display_order",
            direction=direction,
        )
        if not moved:
            return Response(
                {"detail": "Article is already at the edge."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        article.refresh_from_db()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            article,
            {"action": f"move_article_{direction}"},
        )
        return Response(self.get_serializer(article).data)

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def star(self, request, pk=None):
        article = self.get_object()
        star, created = ArticleStar.objects.get_or_create(
            user=request.user, article=article
        )
        if created:
            log_event(request.user, ContributionEvent.EventType.STAR, article)
        return Response({"starred": True, "id": star.id})

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def unstar(self, request, pk=None):
        article = self.get_object()
        ArticleStar.objects.filter(user=request.user, article=article).delete()
        return Response({"starred": False})

    @action(
        detail=False, methods=["get"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def mine(self, request):
        queryset = self.get_queryset().filter(author=request.user)
        if request.query_params.get("view") == "outline":
            rows = queryset.values("id", "title", "status", "updated_at")
            return self.get_paginated_response(self.paginate_queryset(rows))
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(
        detail=False, methods=["get"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def starred(self, request):
        queryset = (
            self.get_queryset()
            .filter(stargazers__user=request.user)
            .order_by("-stargazers__created_at", "-updated_at")
        )
        if request.query_params.get("view") == "outline":
            return self.get_paginated_response(self.paginate_queryset(queryset.values("id", "title")))
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def _apply_article_moderation(self, article, operator, action):
        action = (action or "").strip().lower()

        if action == "publish":
            if not can_moderate_category(operator, article.category):
                return (
                    False,
                    status.HTTP_403_FORBIDDEN,
                    "No permission to moderate this article.",
                )
            article.status = Article.Status.PUBLISHED
            article.published_at = timezone.now()
            article.save(update_fields=["status", "published_at", "updated_at"])
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                article,
                {"action": "publish_article"},
            )
            return True, status.HTTP_200_OK, None

        if action == "hide":
            if not can_moderate_category(operator, article.category):
                return (
                    False,
                    status.HTTP_403_FORBIDDEN,
                    "No permission to moderate this article.",
                )
            article.status = Article.Status.HIDDEN
            article.save(update_fields=["status", "updated_at"])
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                article,
                {"action": "hide_article"},
            )
            return True, status.HTTP_200_OK, None

        if action == "delete":
            if not is_manager(operator):
                return (
                    False,
                    status.HTTP_403_FORBIDDEN,
                    "Only admins can delete articles.",
                )
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                article,
                {"action": "delete_article"},
            )
            rollback_wiki_article_rewards(article, actor=operator)
            article.delete()
            return True, status.HTTP_200_OK, None

        return False, status.HTTP_400_BAD_REQUEST, "Invalid moderation action."

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def publish(self, request, pk=None):
        article = self.get_object()
        ok, error_status, detail = self._apply_article_moderation(
            article, request.user, "publish"
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response({"status": article.status})

    def destroy(self, request, *args, **kwargs):
        article = self.get_object()
        ok, error_status, detail = self._apply_article_moderation(
            article, request.user, "delete"
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="bulk-moderate",
    )
    def bulk_moderate(self, request):
        raw_ids = request.data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                article_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if article_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if article_id not in ids:
                ids.append(article_id)

        action_name = str(request.data.get("action", "")).strip().lower()
        if action_name not in {"publish", "hide", "delete"}:
            return Response(
                {"detail": "action must be publish, hide or delete."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        article_map = {
            item.id: item
            for item in self.get_queryset()
            .filter(id__in=ids)
            .select_related("category", "author", "last_editor")
        }

        results = []
        success_count = 0
        for article_id in ids:
            article = article_map.get(article_id)
            if not article:
                results.append(
                    {
                        "id": article_id,
                        "success": False,
                        "detail": "Article not found or inaccessible.",
                    }
                )
                continue

            ok, _, detail = self._apply_article_moderation(
                article, request.user, action_name
            )
            if ok:
                success_count += 1
                status_value = (
                    action_name if action_name == "delete" else article.status
                )
                results.append(
                    {"id": article_id, "success": True, "status": status_value}
                )
            else:
                results.append({"id": article_id, "success": False, "detail": detail})

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )


class ArticleCommentViewSet(ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = ArticleCommentSerializer
    queryset = ArticleComment.objects.select_related(
        "article", "author", "parent", "reviewer"
    ).all()
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def get_permissions(self):
        if self.action == "bulk_hide":
            return [AdminOrSuperAdmin()]
        if self.action in {"approve", "reject", "bulk_review", "append_review_note"}:
            return [AdminOrSuperAdmin()]
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [AuthenticatedAndNotBanned()]

    def get_queryset(self):
        queryset = super().get_queryset()
        article_id = self.request.query_params.get("article")
        if article_id:
            queryset = queryset.filter(article_id=article_id)

        user = self.request.user
        status_filter = self.request.query_params.get("status")
        status_filter = status_filter.strip() if isinstance(status_filter, str) else ""

        if is_manager(user):
            if status_filter in dict(ArticleComment.Status.choices):
                queryset = queryset.filter(status=status_filter)
            elif self.action != "append_review_note":
                queryset = queryset.exclude(status=ArticleComment.Status.HIDDEN)
        else:
            queryset = queryset.filter(article__status=Article.Status.PUBLISHED)
            if (
                user
                and user.is_authenticated
                and user.is_active
                and not user.is_banned
                and user.role == User.Role.SCHOOL
            ):
                review_scope = Q(
                    article__category__moderation_scope=Category.ModerationScope.SCHOOL
                ) | Q(author=user)
                if self.action in {"approve", "reject", "bulk_review"}:
                    queryset = queryset.filter(review_scope)
                    if status_filter in dict(ArticleComment.Status.choices):
                        queryset = queryset.filter(status=status_filter)
                    return queryset
                if status_filter in dict(ArticleComment.Status.choices):
                    if status_filter == ArticleComment.Status.VISIBLE:
                        queryset = queryset.filter(status=ArticleComment.Status.VISIBLE)
                    else:
                        queryset = queryset.filter(status=status_filter).filter(
                            review_scope
                        )
                else:
                    queryset = queryset.filter(
                        Q(status=ArticleComment.Status.VISIBLE)
                        | Q(author=user, status=ArticleComment.Status.PENDING)
                    )
            elif user and user.is_authenticated:
                queryset = queryset.filter(
                    Q(status=ArticleComment.Status.VISIBLE)
                    | Q(author=user, status=ArticleComment.Status.PENDING)
                )
            else:
                queryset = queryset.filter(status=ArticleComment.Status.VISIBLE)

        author_filter = self.request.query_params.get("author")
        if author_filter:
            author_filter = author_filter.strip()
            if author_filter.isdigit():
                queryset = queryset.filter(author_id=int(author_filter))
            else:
                queryset = queryset.filter(author__username__icontains=author_filter)

        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(content__icontains=search.strip())

        return queryset

    @action(
        detail=False, methods=["get"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def mine(self, request):
        queryset = (
            ArticleComment.objects.filter(author=request.user)
            .select_related("article", "author", "parent")
            .order_by("-created_at")
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        article = serializer.validated_data["article"]

        if article.status != Article.Status.PUBLISHED and not can_moderate_category(
            request.user, article.category
        ):
            return Response(
                {"detail": "Article not available for commenting."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not article.allow_comments:
            return Response(
                {"detail": "Comments are disabled for this article."},
                status=status.HTTP_403_FORBIDDEN,
            )

        is_reviewer = can_moderate_category(request.user, article.category)
        comment_status = (
            ArticleComment.Status.VISIBLE
            if is_reviewer
            else ArticleComment.Status.PENDING
        )
        comment = serializer.save(author=request.user, status=comment_status)
        log_event(
            request.user,
            ContributionEvent.EventType.COMMENT,
            comment,
            {"article_id": article.id},
        )
        if comment.status == ArticleComment.Status.PENDING:
            apply_ai_moderation_to_pending(
                comment, AIModerationRecord.TargetType.COMMENT
            )
        if (
            comment.status == ArticleComment.Status.VISIBLE
            and article.author_id != request.user.id
        ):
            create_notification(
                user=article.author,
                actor=request.user,
                target=comment,
                title=f"条目收到新评论：{article.title}",
                content=comment.content[:120],
                link=f"/wiki/{article.id}",
            )
        return Response(
            self.get_serializer(comment).data, status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        comment_id = self.get_object().pk
        partial = kwargs.pop("partial", False)
        manager = is_manager(request.user)
        with transaction.atomic():
            comment = (
                ArticleComment.objects.select_for_update()
                .select_related("article", "author", "parent")
                .get(pk=comment_id)
            )
            if comment.author_id != request.user.id and not manager:
                return Response(
                    {"detail": "You cannot edit this comment."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if not manager and comment.status == ArticleComment.Status.PENDING:
                return Response(
                    {
                        "detail": (
                            "Pending comments are immutable until review. "
                            "Delete and resubmit to change the content."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            serializer = self.get_serializer(
                comment, data=request.data, partial=partial
            )
            serializer.is_valid(raise_exception=True)
            next_status = comment.status if manager else ArticleComment.Status.PENDING
            comment = serializer.save(article=comment.article, status=next_status)
        log_event(
            request.user,
            (
                ContributionEvent.EventType.ADMIN
                if manager
                else ContributionEvent.EventType.COMMENT
            ),
            comment,
            {
                "action": "update_comment",
                "status": next_status,
                "article_id": comment.article_id,
            },
        )
        if not manager and comment.status == ArticleComment.Status.PENDING:
            apply_ai_moderation_to_pending(
                comment, AIModerationRecord.TargetType.COMMENT
            )
        return Response(self.get_serializer(comment).data)

    def destroy(self, request, *args, **kwargs):
        comment_id = self.get_object().pk
        manager = is_manager(request.user)
        with transaction.atomic():
            comment = ArticleComment.objects.select_for_update().get(pk=comment_id)
            if comment.author_id != request.user.id and not manager:
                return Response(
                    {"detail": "You cannot remove this comment."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            comment.status = ArticleComment.Status.HIDDEN
            update_fields = ["status", "updated_at"]
            if manager:
                comment.reviewer = request.user
                comment.review_note = ""
                comment.reviewed_at = timezone.now()
                update_fields.extend(["reviewer", "review_note", "reviewed_at"])
            comment.save(update_fields=update_fields)
        if manager:
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                comment,
                {"action": "hide_comment", "article_id": comment.article_id},
            )
        else:
            log_event(
                request.user,
                ContributionEvent.EventType.COMMENT,
                comment,
                {"action": "hide_own_comment", "article_id": comment.article_id},
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _can_review_comment(self, reviewer, comment) -> bool:
        return is_manager(reviewer)

    def _apply_review_action(
        self,
        *,
        comment,
        reviewer,
        action,
        review_note="",
        _locked=False,
    ):
        if not _locked:
            with transaction.atomic():
                locked_comment = (
                    ArticleComment.objects.select_for_update()
                    .select_related("article", "article__author", "author")
                    .get(pk=comment.pk)
                )
                result = self._apply_review_action(
                    comment=locked_comment,
                    reviewer=reviewer,
                    action=action,
                    review_note=review_note,
                    _locked=True,
                )
                if result[0]:
                    comment.refresh_from_db()
                return result
        if not self._can_review_comment(reviewer, comment):
            return (
                False,
                status.HTTP_403_FORBIDDEN,
                "No permission to review this comment.",
            )
        if comment.status != ArticleComment.Status.PENDING:
            return False, status.HTTP_400_BAD_REQUEST, "Comment is not pending review."

        review_note = normalize_review_note(review_note)
        if action == "approve":
            comment.status = ArticleComment.Status.VISIBLE
            action_name = "approve_comment"
        elif action == "reject":
            comment.status = ArticleComment.Status.HIDDEN
            action_name = "reject_comment"
        else:
            return False, status.HTTP_400_BAD_REQUEST, "Invalid review action."

        comment.reviewer = reviewer
        comment.review_note = review_note
        comment.reviewed_at = timezone.now()
        comment.save(
            update_fields=[
                "status",
                "reviewer",
                "review_note",
                "reviewed_at",
                "updated_at",
            ]
        )
        log_event(
            reviewer,
            ContributionEvent.EventType.ADMIN,
            comment,
            {
                "action": action_name,
                "article_id": comment.article_id,
                "review_note": (review_note or "")[:500],
            },
        )

        if comment.author_id != reviewer.id:
            create_notification(
                user=comment.author,
                actor=reviewer,
                target=comment,
                title="评论审核结果通知",
                content=build_review_notification_content(
                    action=action,
                    review_note=review_note,
                    approved_fallback=f"你的评论已通过审核：{comment.article.title}",
                    rejected_fallback="请根据管理员批注修改后重新提交。",
                ),
                link=f"/wiki/{comment.article_id}",
                level=(
                    UserNotification.Level.WARNING
                    if action == "reject"
                    else UserNotification.Level.INFO
                ),
            )
        if action == "approve" and comment.article.author_id != comment.author_id:
            create_notification(
                user=comment.article.author,
                actor=comment.author,
                target=comment,
                title=f"条目收到新评论：{comment.article.title}",
                content=comment.content[:120],
                link=f"/wiki/{comment.article_id}",
            )

        return True, status.HTTP_200_OK, ""

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        comment = self.get_object()
        ok, http_status, detail = self._apply_review_action(
            comment=comment,
            reviewer=request.user,
            action="approve",
            review_note=request.data.get("review_note", ""),
        )
        if not ok:
            return Response({"detail": detail}, status=http_status)
        return Response(self.get_serializer(comment).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        comment = self.get_object()
        ok, http_status, detail = self._apply_review_action(
            comment=comment,
            reviewer=request.user,
            action="reject",
            review_note=request.data.get("review_note", ""),
        )
        if not ok:
            return Response({"detail": detail}, status=http_status)
        return Response(self.get_serializer(comment).data)

    @action(detail=False, methods=["post"], url_path="bulk-review")
    def bulk_review(self, request):
        raw_ids = request.data.get("ids")
        action_name = request.data.get("action")
        review_note = request.data.get("review_note", "")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if action_name not in {"approve", "reject"}:
            return Response(
                {"detail": "action must be approve or reject."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                comment_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if comment_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if comment_id not in ids:
                ids.append(comment_id)

        comments = {
            item.id: item
            for item in ArticleComment.objects.filter(id__in=ids).select_related(
                "article", "author", "article__category"
            )
        }

        results = []
        success_count = 0
        for comment_id in ids:
            comment = comments.get(comment_id)
            if not comment:
                results.append(
                    {"id": comment_id, "success": False, "detail": "Comment not found."}
                )
                continue

            ok, _, detail = self._apply_review_action(
                comment=comment,
                reviewer=request.user,
                action=action_name,
                review_note=review_note,
            )
            if ok:
                success_count += 1
                results.append(
                    {"id": comment_id, "success": True, "status": comment.status}
                )
            else:
                results.append({"id": comment_id, "success": False, "detail": detail})

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="bulk-hide",
    )
    def bulk_hide(self, request):
        raw_ids = request.data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                comment_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if comment_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if comment_id not in ids:
                ids.append(comment_id)

        comment_map = {
            item.id: item
            for item in ArticleComment.objects.filter(id__in=ids).select_related(
                "article", "author", "parent"
            )
        }

        results = []
        success_count = 0
        for comment_id in ids:
            comment = comment_map.get(comment_id)
            if not comment:
                results.append(
                    {"id": comment_id, "success": False, "detail": "Comment not found."}
                )
                continue

            if comment.status != ArticleComment.Status.HIDDEN:
                comment.status = ArticleComment.Status.HIDDEN
                comment.save(update_fields=["status", "updated_at"])
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                comment,
                {"action": "hide_comment_bulk", "article_id": comment.article_id},
            )
            success_count += 1
            results.append(
                {"id": comment_id, "success": True, "status": comment.status}
            )

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )


class RevisionProposalViewSet(ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = RevisionProposalSerializer
    queryset = RevisionProposal.objects.select_related(
        "article", "proposer", "reviewer", "article__category"
    ).all()
    permission_classes = [AuthenticatedAndNotBanned]
    MAX_PENDING_PER_USER = 5
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def _normalize_title(self, value, *, fallback=""):
        text = str(value or "").strip()
        if text:
            return text
        return str(fallback or "")

    def _serialize_snapshot(self, snapshot):
        updated_at = snapshot.updated_at
        if updated_at is not None and timezone.is_naive(updated_at):
            updated_at = timezone.make_aware(updated_at, timezone.get_current_timezone())
        return {
            "title": snapshot.title,
            "summary": snapshot.summary,
            "content_md": snapshot.content_md,
            "updated_at": timezone.localtime(updated_at).isoformat() if updated_at is not None else None,
        }

    def _build_payload_base_snapshot(self, *, payload, fallback_snapshot):
        payload = payload or {}
        return build_snapshot(
            title=self._normalize_title(payload.get("base_title", fallback_snapshot.title), fallback=fallback_snapshot.title),
            summary=payload.get("base_summary", fallback_snapshot.summary),
            content_md=payload.get("base_content_md", fallback_snapshot.content_md),
            updated_at=payload.get("base_updated_at", fallback_snapshot.updated_at),
        )

    def _build_payload_proposed_snapshot(self, *, payload, fallback_snapshot):
        payload = payload or {}
        return build_snapshot(
            title=self._normalize_title(payload.get("proposed_title", fallback_snapshot.title), fallback=fallback_snapshot.title),
            summary=payload.get("proposed_summary", fallback_snapshot.summary),
            content_md=payload.get("proposed_content_md", fallback_snapshot.content_md),
        )

    def _build_proposal_base_snapshot(self, proposal):
        article_snapshot = snapshot_article(proposal.article)
        legacy_empty = (
            proposal.base_updated_at is None
            and not str(proposal.base_title or "").strip()
            and not str(proposal.base_summary or "")
            and not str(proposal.base_content_md or "")
        )
        if legacy_empty:
            return article_snapshot
        return build_snapshot(
            title=self._normalize_title(proposal.base_title, fallback=article_snapshot.title),
            summary=proposal.base_summary,
            content_md=proposal.base_content_md,
            updated_at=proposal.base_updated_at or article_snapshot.updated_at,
        )

    def _build_proposal_proposed_snapshot(self, proposal):
        base_snapshot = self._build_proposal_base_snapshot(proposal)
        return build_snapshot(
            title=self._normalize_title(proposal.proposed_title, fallback=base_snapshot.title),
            summary=proposal.proposed_summary,
            content_md=proposal.proposed_content_md,
        )

    def _snapshot_save_kwargs(self, *, base_snapshot, proposed_snapshot):
        return {
            "base_title": base_snapshot.title,
            "base_summary": base_snapshot.summary,
            "base_content_md": base_snapshot.content_md,
            "base_updated_at": base_snapshot.updated_at,
            "proposed_title": proposed_snapshot.title,
            "proposed_summary": proposed_snapshot.summary,
            "proposed_content_md": proposed_snapshot.content_md,
        }

    def _build_merge_conflict_response(self, *, base_snapshot, current_snapshot, proposed_snapshot, merge_result, detail):
        return Response(
            {
                "detail": detail,
                "code": "revision_merge_conflict",
                "merge": {
                    "base": self._serialize_snapshot(base_snapshot),
                    "current": self._serialize_snapshot(current_snapshot),
                    "proposed": self._serialize_snapshot(proposed_snapshot),
                    "merged": self._serialize_snapshot(merge_result["merged"]),
                    "conflicts": merge_result["conflicts"],
                    "rebased": bool(merge_result.get("rebased")),
                },
            },
            status=status.HTTP_409_CONFLICT,
        )

    def _apply_snapshot_to_article(self, *, article, snapshot, editor, publish=False):
        article.title = snapshot.title
        article.summary = snapshot.summary
        article.content_md = snapshot.content_md
        article.last_editor = editor
        if publish:
            article.status = Article.Status.PUBLISHED
        article.save()

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user

        if is_manager(user):
            pass
        else:
            queryset = queryset.filter(
                proposer=user,
                article__in=filter_articles_visible_to(Article.objects.all(), user),
            )

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(RevisionProposal.Status.choices):
            queryset = queryset.filter(status=status_filter)

        proposer_filter = self.request.query_params.get("proposer")
        if proposer_filter:
            proposer_filter = proposer_filter.strip()
            if proposer_filter.isdigit():
                queryset = queryset.filter(proposer_id=int(proposer_filter))
            else:
                queryset = queryset.filter(
                    proposer__username__icontains=proposer_filter
                )

        search = self.request.query_params.get("search")
        if search:
            search = search.strip()
            queryset = queryset.filter(
                Q(article__title__icontains=search)
                | Q(proposed_title__icontains=search)
                | Q(reason__icontains=search)
            )

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_article = serializer.validated_data["article"]
        article_snapshot = snapshot_article(target_article)
        base_snapshot = self._build_payload_base_snapshot(
            payload=serializer.validated_data,
            fallback_snapshot=article_snapshot,
        )
        proposed_snapshot = self._build_payload_proposed_snapshot(
            payload=serializer.validated_data,
            fallback_snapshot=base_snapshot,
        )
        manager_direct_publish = is_manager(request.user) and can_moderate_category(
            request.user,
            target_article.category,
        )

        if not manager_direct_publish:
            pending_count = RevisionProposal.objects.filter(
                proposer=request.user,
                status=RevisionProposal.Status.PENDING,
            ).count()
            if pending_count >= self.MAX_PENDING_PER_USER:
                return Response(
                    {
                        "detail": (
                            f"You can submit at most {self.MAX_PENDING_PER_USER} pending revision proposals. "
                            "Please wait until existing proposals are reviewed."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if manager_direct_publish:
            with transaction.atomic():
                target_article = Article.objects.select_for_update().select_related("category").get(pk=target_article.pk)
                current_snapshot = snapshot_article(target_article)
                merge_result = merge_article_revision(
                    base=base_snapshot,
                    current=current_snapshot,
                    proposed=proposed_snapshot,
                )
                if merge_result["has_conflicts"]:
                    return self._build_merge_conflict_response(
                        base_snapshot=base_snapshot,
                        current_snapshot=current_snapshot,
                        proposed_snapshot=proposed_snapshot,
                        merge_result=merge_result,
                        detail="This article changed while you were editing. Resolve the merge before publishing.",
                    )

                merged_snapshot = merge_result["merged"]
                proposal = serializer.save(
                    proposer=request.user,
                    **self._snapshot_save_kwargs(
                        base_snapshot=current_snapshot,
                        proposed_snapshot=merged_snapshot,
                    ),
                    status=RevisionProposal.Status.APPROVED,
                    reviewer=request.user,
                    reviewed_at=timezone.now(),
                    review_note="manager_direct_publish",
                )
                self._apply_snapshot_to_article(
                    article=target_article,
                    snapshot=merged_snapshot,
                    editor=request.user,
                    publish=True,
                )
                award_wiki_revision_if_needed(proposal, actor=request.user)

            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                proposal,
                {
                    "action": "create_revision_direct_publish",
                    "article_id": proposal.article_id,
                },
            )
            return Response(
                self.get_serializer(proposal).data, status=status.HTTP_201_CREATED
            )

        current_snapshot = snapshot_article(target_article)
        merge_result = merge_article_revision(
            base=base_snapshot,
            current=current_snapshot,
            proposed=proposed_snapshot,
        )
        if merge_result["has_conflicts"]:
            return self._build_merge_conflict_response(
                base_snapshot=base_snapshot,
                current_snapshot=current_snapshot,
                proposed_snapshot=proposed_snapshot,
                merge_result=merge_result,
                detail="This article changed while you were editing. Resolve the merge before submitting again.",
            )

        proposal = serializer.save(
            proposer=request.user,
            **self._snapshot_save_kwargs(
                base_snapshot=current_snapshot,
                proposed_snapshot=merge_result["merged"],
            ),
        )
        log_event(request.user, ContributionEvent.EventType.REVISION, proposal, {"article_id": proposal.article_id})
        return Response(self.get_serializer(proposal).data, status=status.HTTP_201_CREATED)

    def _validate_user_pending_operation(self, user, proposal, *, operation):
        if proposal.proposer_id != user.id:
            return False, Response(
                {"detail": "You can only manage your own revision proposals."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if proposal.status != RevisionProposal.Status.PENDING:
            return False, Response(
                {"detail": f"Only pending revision proposals can be {operation}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return True, None

    def update(self, request, *args, **kwargs):
        proposal_id = self.get_object().pk
        with transaction.atomic():
            proposal = (
                RevisionProposal.objects.select_for_update()
                .select_related("article", "article__category", "proposer")
                .get(pk=proposal_id)
            )
            ok, error_response = self._validate_user_pending_operation(
                request.user,
                proposal,
                operation="updated",
            )
            if not ok:
                return error_response
            return Response(
                {
                    "detail": (
                        "Pending revision proposals are immutable. "
                        "Cancel this proposal and submit a new one."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        proposal_id = self.get_object().pk
        with transaction.atomic():
            proposal = RevisionProposal.objects.select_for_update().get(pk=proposal_id)
            ok, error_response = self._validate_user_pending_operation(
                request.user,
                proposal,
                operation="cancelled",
            )
            if not ok:
                return error_response

            log_event(
                request.user,
                ContributionEvent.EventType.REVISION,
                proposal,
                {"action": "cancel_revision", "article_id": proposal.article_id},
            )
            proposal.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _apply_review_action(self, proposal, reviewer, *, action, review_note=""):
        if not is_manager(reviewer):
            return (
                False,
                status.HTTP_403_FORBIDDEN,
                "No permission to review this proposal.",
            )
        if proposal.status != RevisionProposal.Status.PENDING:
            return False, status.HTTP_400_BAD_REQUEST, "Proposal is already reviewed."

        action = (action or "").strip().lower()
        review_note = "" if review_note is None else str(review_note)
        resolution_base_updated_at = None
        resolved_snapshot = None
        request_data = getattr(getattr(self, "request", None), "data", {}) or {}
        raw_resolution_updated_at = request_data.get("resolution_base_updated_at")
        if raw_resolution_updated_at:
            resolution_base_updated_at = parse_datetime(str(raw_resolution_updated_at))
            if resolution_base_updated_at is not None and timezone.is_naive(resolution_base_updated_at):
                resolution_base_updated_at = timezone.make_aware(
                    resolution_base_updated_at,
                    timezone.get_current_timezone(),
                )
        has_resolved_snapshot = any(
            field in request_data
            for field in ("resolved_title", "resolved_summary", "resolved_content_md")
        )

        if action == "approve":
            with transaction.atomic():
                proposal = (
                    RevisionProposal.objects.select_for_update()
                    .select_related("article", "proposer", "reviewer")
                    .get(pk=proposal.pk)
                )
                if proposal.status != RevisionProposal.Status.PENDING:
                    return False, status.HTTP_409_CONFLICT, "Proposal is already reviewed."
                article = Article.objects.select_for_update().get(pk=proposal.article_id)
                proposal.article = article
                current_snapshot = snapshot_article(article)
                base_snapshot = self._build_proposal_base_snapshot(proposal)
                proposed_snapshot = self._build_proposal_proposed_snapshot(proposal)

                if has_resolved_snapshot:
                    resolved_snapshot = self._build_payload_proposed_snapshot(
                        payload={
                            "proposed_title": request_data.get(
                                "resolved_title", proposal.proposed_title
                            ),
                            "proposed_summary": request_data.get(
                                "resolved_summary", proposal.proposed_summary
                            ),
                            "proposed_content_md": request_data.get(
                                "resolved_content_md", proposal.proposed_content_md
                            ),
                        },
                        fallback_snapshot=base_snapshot,
                    )

                if resolved_snapshot is not None:
                    current_updated_at = current_snapshot.updated_at
                    if current_updated_at is not None and timezone.is_naive(current_updated_at):
                        current_updated_at = timezone.make_aware(current_updated_at, timezone.get_current_timezone())
                    if resolution_base_updated_at is not None and current_updated_at != resolution_base_updated_at:
                        merge_result = merge_article_revision(
                            base=base_snapshot,
                            current=current_snapshot,
                            proposed=proposed_snapshot,
                        )
                        return False, status.HTTP_409_CONFLICT, self._build_merge_conflict_response(
                            base_snapshot=base_snapshot,
                            current_snapshot=current_snapshot,
                            proposed_snapshot=proposed_snapshot,
                            merge_result=merge_result,
                            detail="The article changed again before the conflict was resolved. Review the latest merge result and try again.",
                        )
                    merged_snapshot = resolved_snapshot
                    base_snapshot = current_snapshot
                else:
                    merge_result = merge_article_revision(
                        base=base_snapshot,
                        current=current_snapshot,
                        proposed=proposed_snapshot,
                    )
                    if merge_result["has_conflicts"]:
                        return False, status.HTTP_409_CONFLICT, self._build_merge_conflict_response(
                            base_snapshot=base_snapshot,
                            current_snapshot=current_snapshot,
                            proposed_snapshot=proposed_snapshot,
                            merge_result=merge_result,
                            detail="This proposal conflicts with the latest article version. Resolve it before approval.",
                        )
                    merged_snapshot = merge_result["merged"]
                    base_snapshot = current_snapshot

                proposal.base_title = base_snapshot.title
                proposal.base_summary = base_snapshot.summary
                proposal.base_content_md = base_snapshot.content_md
                proposal.base_updated_at = base_snapshot.updated_at
                proposal.proposed_title = merged_snapshot.title
                proposal.proposed_summary = merged_snapshot.summary
                proposal.proposed_content_md = merged_snapshot.content_md
                proposal.status = RevisionProposal.Status.APPROVED
                proposal.reviewer = reviewer
                proposal.review_note = review_note
                proposal.reviewed_at = timezone.now()
                proposal.save(
                    update_fields=[
                        "base_title",
                        "base_summary",
                        "base_content_md",
                        "base_updated_at",
                        "proposed_title",
                        "proposed_summary",
                        "proposed_content_md",
                        "status",
                        "reviewer",
                        "review_note",
                        "reviewed_at",
                        "updated_at",
                    ]
                )

                self._apply_snapshot_to_article(
                    article=article,
                    snapshot=merged_snapshot,
                    editor=reviewer,
                )
                award_wiki_revision_if_needed(proposal, actor=reviewer)
        elif action == "reject":
            with transaction.atomic():
                proposal = (
                    RevisionProposal.objects.select_for_update()
                    .select_related("article", "proposer")
                    .get(pk=proposal.pk)
                )
                if proposal.status != RevisionProposal.Status.PENDING:
                    return False, status.HTTP_409_CONFLICT, "Proposal is already reviewed."
                proposal.status = RevisionProposal.Status.REJECTED
                proposal.reviewer = reviewer
                proposal.review_note = review_note
                proposal.reviewed_at = timezone.now()
                proposal.save(
                    update_fields=[
                        "status",
                        "reviewer",
                        "review_note",
                        "reviewed_at",
                        "updated_at",
                    ]
                )
        else:
            return False, status.HTTP_400_BAD_REQUEST, "Invalid review action."

        log_event(
            reviewer,
            ContributionEvent.EventType.ADMIN,
            proposal,
            {"action": f"{action}_revision"},
        )
        if proposal.proposer_id != reviewer.id:
            status_text = "已通过" if action == "approve" else "已驳回"
            create_notification(
                user=proposal.proposer,
                actor=reviewer,
                target=proposal,
                title=f"修订提议{status_text}：{proposal.article.title}",
                content=(
                    review_note[:180] if review_note else "管理员已处理你的修订提议。"
                ),
                link=f"/wiki/{proposal.article_id}",
                level=(
                    UserNotification.Level.WARNING
                    if action == "reject"
                    else UserNotification.Level.INFO
                ),
            )
        return True, status.HTTP_200_OK, None

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def approve(self, request, pk=None):
        proposal = self.get_object()
        ok, error_status, detail = self._apply_review_action(
            proposal,
            request.user,
            action="approve",
            review_note=request.data.get("review_note", ""),
        )
        if not ok:
            if isinstance(detail, Response):
                return detail
            return Response({"detail": detail}, status=error_status)
        proposal.refresh_from_db()
        return Response(self.get_serializer(proposal).data)

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def reject(self, request, pk=None):
        proposal = self.get_object()
        ok, error_status, detail = self._apply_review_action(
            proposal,
            request.user,
            action="reject",
            review_note=request.data.get("review_note", ""),
        )
        if not ok:
            if isinstance(detail, Response):
                return detail
            return Response({"detail": detail}, status=error_status)
        proposal.refresh_from_db()
        return Response(self.get_serializer(proposal).data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="bulk-review",
    )
    def bulk_review(self, request):
        raw_ids = request.data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                proposal_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if proposal_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if proposal_id not in ids:
                ids.append(proposal_id)

        action_name = str(request.data.get("action", "")).strip().lower()
        if action_name not in {"approve", "reject"}:
            return Response(
                {"detail": "action must be approve or reject."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        review_note = request.data.get("review_note", "")
        proposal_map = {
            item.id: item
            for item in self.get_queryset()
            .filter(id__in=ids)
            .select_related("article", "article__category", "proposer", "reviewer")
        }

        results = []
        success_count = 0
        for proposal_id in ids:
            proposal = proposal_map.get(proposal_id)
            if not proposal:
                results.append(
                    {
                        "id": proposal_id,
                        "success": False,
                        "detail": "Proposal not found or inaccessible.",
                    }
                )
                continue

            ok, error_status, detail = self._apply_review_action(
                proposal,
                request.user,
                action=action_name,
                review_note=review_note,
            )
            if ok:
                proposal.refresh_from_db()
                success_count += 1
                results.append(
                    {"id": proposal_id, "success": True, "status": proposal.status}
                )
            else:
                if isinstance(detail, Response):
                    payload = getattr(detail, "data", {}) or {}
                    result_detail = payload.get("detail") if isinstance(payload, dict) else str(payload)
                    result_code = payload.get("code") if isinstance(payload, dict) else ""
                else:
                    result_detail = detail
                    result_code = ""
                results.append(
                    {
                        "id": proposal_id,
                        "success": False,
                        "detail": result_detail,
                        "code": result_code,
                        "status": error_status,
                    }
                )

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )


class IssueTicketViewSet(ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = IssueTicketSerializer
    queryset = IssueTicket.objects.select_related(
        "author", "assignee", "related_article", "reviewer"
    ).all()
    permission_classes = [AuthenticatedAndNotBanned]
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def get_permissions(self):
        if self.action in {"set_status", "bulk_set_status", "append_review_note"}:
            return [AdminOrSuperAdmin()]
        return super().get_permissions()

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        manager = is_manager(user)
        mine_only = self.request.query_params.get("mine") == "1"

        if manager:
            pass
        elif mine_only:
            queryset = queryset.filter(author=user)
        elif user.role == User.Role.SCHOOL:
            queryset = queryset.filter(
                Q(author=user)
                | (
                    Q(visibility=IssueTicket.Visibility.PUBLIC)
                    & (Q(assignee=user) | ~Q(status=IssueTicket.Status.PENDING))
                )
            )
        else:
            queryset = queryset.filter(
                Q(author=user)
                | (
                    Q(visibility=IssueTicket.Visibility.PUBLIC)
                    & ~Q(status=IssueTicket.Status.PENDING)
                )
            )

        if user.role == User.Role.SCHOOL and not manager:
            scope = self.request.query_params.get("scope")
            if scope == "assigned":
                queryset = queryset.filter(
                    assignee=user,
                    visibility=IssueTicket.Visibility.PUBLIC,
                )
            elif scope in {"created", "mine"}:
                queryset = queryset.filter(author=user)
            elif scope == "public":
                queryset = queryset.filter(
                    visibility=IssueTicket.Visibility.PUBLIC,
                ).filter(Q(assignee=user) | ~Q(status=IssueTicket.Status.PENDING))

        visibility_filter = self.request.query_params.get("visibility")
        if visibility_filter in dict(IssueTicket.Visibility.choices):
            queryset = queryset.filter(visibility=visibility_filter)

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(IssueTicket.Status.choices):
            queryset = queryset.filter(status=status_filter)

        kind_filter = self.request.query_params.get("kind")
        if kind_filter in dict(IssueTicket.Kind.choices):
            queryset = queryset.filter(kind=kind_filter)

        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search.strip())
                | Q(content__icontains=search.strip())
            )

        if manager:
            author_filter = self.request.query_params.get("author")
            if author_filter:
                author_filter = author_filter.strip()
                if author_filter.isdigit():
                    queryset = queryset.filter(author_id=int(author_filter))
                else:
                    queryset = queryset.filter(
                        author__username__icontains=author_filter
                    )

            assignee_filter = self.request.query_params.get("assignee")
            if assignee_filter:
                assignee_filter = assignee_filter.strip()
                lowered = assignee_filter.lower()
                if lowered in {"none", "null", "unassigned", "0"}:
                    queryset = queryset.filter(assignee__isnull=True)
                elif assignee_filter.isdigit():
                    queryset = queryset.filter(assignee_id=int(assignee_filter))
                else:
                    queryset = queryset.filter(
                        assignee__username__icontains=assignee_filter
                    )

        order = self.request.query_params.get("order")
        if order == "created_oldest":
            return queryset.order_by("created_at")
        if order == "created_newest":
            return queryset.order_by("-created_at")
        if order == "updated_oldest":
            return queryset.order_by("updated_at")
        return queryset.order_by("-updated_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        initial_status = (
            IssueTicket.Status.OPEN
            if request.user.role
            in {User.Role.SCHOOL, User.Role.ADMIN, User.Role.SUPERADMIN}
            else IssueTicket.Status.PENDING
        )
        ticket = serializer.save(author=request.user, status=initial_status)
        log_event(request.user, ContributionEvent.EventType.ISSUE, ticket)
        if ticket.status == IssueTicket.Status.PENDING:
            apply_ai_moderation_to_pending(ticket, AIModerationRecord.TargetType.TICKET)
        return Response(
            self.get_serializer(ticket).data, status=status.HTTP_201_CREATED
        )

    def _apply_status_update(
        self,
        *,
        ticket,
        operator,
        new_status,
        assign_to=UNSET,
        resolution_note=UNSET,
    ):
        manager = is_manager(operator)
        if not manager:
            return (
                False,
                status.HTTP_403_FORBIDDEN,
                "No permission to update this ticket.",
            )

        if new_status not in dict(IssueTicket.Status.choices):
            return False, status.HTTP_400_BAD_REQUEST, "Invalid status."
        ticket.status = new_status

        assign_to_given = assign_to is not UNSET
        assignee_id_for_event = ticket.assignee_id

        if assign_to_given:
            assign_text = (
                str(assign_to).strip().lower() if assign_to is not None else ""
            )
            if assign_text in {"", "null", "none", "0"}:
                ticket.assignee = None
                assignee_id_for_event = None
            else:
                try:
                    assign_to_id = int(assign_to)
                except (TypeError, ValueError):
                    return False, status.HTTP_400_BAD_REQUEST, "Invalid assignee id."
                assignee = User.objects.filter(
                    id=assign_to_id,
                    is_active=True,
                    is_banned=False,
                    role__in=[User.Role.SCHOOL, User.Role.ADMIN, User.Role.SUPERADMIN],
                ).first()
                if not assignee:
                    return (
                        False,
                        status.HTTP_400_BAD_REQUEST,
                        "Assignee is not available.",
                    )
                if (
                    ticket.visibility == IssueTicket.Visibility.PRIVATE
                    and assignee.role == User.Role.SCHOOL
                ):
                    return (
                        False,
                        status.HTTP_400_BAD_REQUEST,
                        "Private tickets can only be handled by admins.",
                    )
                ticket.assignee = assignee
                assignee_id_for_event = assignee.id

        resolution_note_given = resolution_note is not UNSET
        if resolution_note_given:
            ticket.resolution_note = normalize_review_note(resolution_note)
            ticket.review_note = ticket.resolution_note

        if new_status != IssueTicket.Status.PENDING:
            ticket.reviewer = operator
            ticket.reviewed_at = timezone.now()

        update_fields = ["status", "updated_at"]
        if assign_to_given:
            update_fields.append("assignee")
        if resolution_note_given:
            update_fields.append("resolution_note")
            update_fields.append("review_note")
        if new_status != IssueTicket.Status.PENDING:
            update_fields.extend(["reviewer", "reviewed_at"])
        ticket.save(update_fields=update_fields)

        payload = {"action": "update_issue_status", "status": ticket.status}
        if assign_to_given:
            payload["assign_to"] = assignee_id_for_event
        if resolution_note_given:
            payload["resolution_note"] = ticket.resolution_note
        log_event(operator, ContributionEvent.EventType.ADMIN, ticket, payload)

        if ticket.author_id != operator.id:
            create_notification(
                user=ticket.author,
                actor=operator,
                target=ticket,
                title=f"工单状态已更新：{ticket.title}",
                content=build_review_notification_content(
                    action="reject" if ticket.status == IssueTicket.Status.REJECTED else "approve",
                    review_note=ticket.resolution_note,
                    approved_fallback=f"当前状态：{ticket.get_status_display()}",
                    rejected_fallback="你的工单已被驳回，请查看处理批注。",
                ),
                link="/profile/feedback",
                level=(
                    UserNotification.Level.WARNING
                    if ticket.status == IssueTicket.Status.REJECTED
                    else UserNotification.Level.INFO
                ),
            )

        if assign_to_given and ticket.assignee_id and ticket.assignee_id != operator.id:
            create_notification(
                user=ticket.assignee,
                actor=operator,
                target=ticket,
                title=f"你被指派处理工单：{ticket.title}",
                content=f"状态：{ticket.status}",
                link="/review",
            )
        return True, status.HTTP_200_OK, None

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        ticket = self.get_object()
        manager = is_manager(request.user)

        if not manager and ticket.author_id != request.user.id:
            return Response(
                {"detail": "No permission to edit this ticket."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(ticket, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        next_visibility = serializer.validated_data.get("visibility", ticket.visibility)
        if manager and (
            next_visibility == IssueTicket.Visibility.PRIVATE
            and ticket.assignee_id
            and ticket.assignee
            and ticket.assignee.role == User.Role.SCHOOL
        ):
            return Response(
                {"detail": "Private tickets cannot stay assigned to school reviewers."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        save_kwargs = {}
        event_type = (
            ContributionEvent.EventType.ADMIN
            if manager
            else ContributionEvent.EventType.ISSUE
        )
        event_payload = {"action": "update_issue"}
        if not manager:
            save_kwargs.update(
                {
                    "status": IssueTicket.Status.PENDING,
                    "assignee": None,
                    "resolution_note": "",
                }
            )
            event_payload["status"] = IssueTicket.Status.PENDING
            event_payload["requires_review"] = True
        serializer.save(**save_kwargs)
        log_event(request.user, event_type, ticket, event_payload)
        if not manager and ticket.status == IssueTicket.Status.PENDING:
            apply_ai_moderation_to_pending(ticket, AIModerationRecord.TargetType.TICKET)
        return Response(self.get_serializer(ticket).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        ticket = self.get_object()
        if not is_manager(request.user):
            return Response(
                {"detail": "Only admins can delete tickets."},
                status=status.HTTP_403_FORBIDDEN,
            )
        with transaction.atomic():
            archive_deleted_content(
                instance=ticket,
                operator=request.user,
                delete_action=DeletedContentArchive.DeleteAction.DELETE,
            )
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                ticket,
                {"action": "delete_issue"},
            )
            self.perform_destroy(ticket)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def set_status(self, request, pk=None):
        ticket = self.get_object()
        assign_to = (
            request.data.get("assign_to", UNSET)
            if "assign_to" in request.data
            else UNSET
        )
        resolution_note = (
            request.data.get("resolution_note", UNSET)
            if "resolution_note" in request.data
            else UNSET
        )
        ok, error_status, detail = self._apply_status_update(
            ticket=ticket,
            operator=request.user,
            new_status=request.data.get("status"),
            assign_to=assign_to,
            resolution_note=resolution_note,
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(ticket).data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="bulk-set-status",
    )
    def bulk_set_status(self, request):
        raw_ids = request.data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                ticket_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if ticket_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if ticket_id not in ids:
                ids.append(ticket_id)

        status_value = request.data.get("status")
        assign_to = (
            request.data.get("assign_to", UNSET)
            if "assign_to" in request.data
            else UNSET
        )
        resolution_note = (
            request.data.get("resolution_note", UNSET)
            if "resolution_note" in request.data
            else UNSET
        )

        ticket_map = {
            ticket.id: ticket
            for ticket in self.get_queryset()
            .filter(id__in=ids)
            .select_related("author", "assignee", "related_article")
        }
        results = []
        success_count = 0
        for ticket_id in ids:
            ticket = ticket_map.get(ticket_id)
            if not ticket:
                results.append(
                    {
                        "id": ticket_id,
                        "success": False,
                        "detail": "Ticket not found or inaccessible.",
                    }
                )
                continue

            ok, _, detail = self._apply_status_update(
                ticket=ticket,
                operator=request.user,
                new_status=status_value,
                assign_to=assign_to,
                resolution_note=resolution_note,
            )
            if ok:
                success_count += 1
                results.append(
                    {"id": ticket_id, "success": True, "status": ticket.status}
                )
            else:
                results.append({"id": ticket_id, "success": False, "detail": detail})

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )


class TrickEntryViewSet(ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = TrickEntrySerializer
    queryset = (
        TrickEntry.objects.select_related("author", "reviewer")
        .prefetch_related("terms")
        .all()
    )
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def get_permissions(self):
        if self.action in {"list", "retrieve", "contributors"}:
            return [AllowAny()]
        if self.action == "create":
            return [AuthenticatedAndNotBanned()]
        if self.action in {"update", "partial_update", "destroy", "like", "unlike", "downvote", "undownvote", "master"}:
            return [AuthenticatedAndNotBanned()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset().annotate(
            like_count=Count("like_records", distinct=True),
            downvote_count=Count("downvote_records", distinct=True),
        )
        user = self.request.user
        if user and user.is_authenticated:
            queryset = queryset.annotate(
                is_liked=Exists(
                    TrickEntryLike.objects.filter(
                        user=user, trick_entry_id=OuterRef("pk")
                    )
                ),
                is_downvoted=Exists(
                    TrickEntryDownvote.objects.filter(
                        user=user, trick_entry_id=OuterRef("pk")
                    )
                ),
                is_mastered=Exists(
                    TrickEntryMastery.objects.filter(
                        user=user, trick_entry_id=OuterRef("pk")
                    )
                ),
            )
        include_all = self.request.query_params.get("include_all") == "1"
        if is_manager(user):
            if not include_all and self.action != "append_review_note":
                queryset = queryset.exclude(status=TrickEntry.Status.REJECTED)
        elif user and user.is_authenticated:
            own_visible_statuses = [TrickEntry.Status.PENDING]
            if self.action in {"retrieve", "update", "partial_update", "destroy"}:
                own_visible_statuses.append(TrickEntry.Status.REJECTED)
            queryset = queryset.filter(
                Q(status=TrickEntry.Status.APPROVED)
                | Q(author=user, status__in=own_visible_statuses)
            )
        else:
            queryset = queryset.filter(status=TrickEntry.Status.APPROVED)

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(TrickEntry.Status.choices):
            if is_manager(user):
                queryset = queryset.filter(status=status_filter)
            elif user and user.is_authenticated:
                if status_filter == TrickEntry.Status.APPROVED:
                    queryset = queryset.filter(status=TrickEntry.Status.APPROVED)
                elif status_filter == TrickEntry.Status.PENDING:
                    queryset = queryset.filter(
                        author=user, status=TrickEntry.Status.PENDING
                    )
                else:
                    queryset = queryset.none()
            elif status_filter != TrickEntry.Status.APPROVED:
                queryset = queryset.none()

        include_mastered = self.request.query_params.get("include_mastered") == "1"
        if (
            user
            and user.is_authenticated
            and self.action == "list"
            and not include_mastered
            and not (is_manager(user) and include_all)
        ):
            queryset = queryset.filter(is_mastered=False)

        search = self.request.query_params.get("search")
        if search:
            tokens = [item for item in search.strip().split() if item]
            for token in tokens:
                queryset = queryset.filter(
                    Q(title__icontains=token)
                    | Q(content_md__icontains=token)
                    | Q(keywords_text__icontains=token)
                )

        term_id = self.request.query_params.get("term")
        if term_id and term_id.isdigit():
            queryset = queryset.filter(terms__id=int(term_id))

        term_slug = self.request.query_params.get("term_slug")
        if term_slug:
            queryset = queryset.filter(terms__slug=term_slug.strip())

        delete_vote_review_status = self.request.query_params.get("delete_vote_review_status")
        if delete_vote_review_status in dict(TrickEntry.DeleteVoteReviewStatus.choices):
            if is_manager(user):
                queryset = queryset.filter(delete_vote_review_status=delete_vote_review_status)
            elif user and user.is_authenticated:
                queryset = queryset.filter(
                    author=user,
                    delete_vote_review_status=delete_vote_review_status,
                )
            else:
                queryset = queryset.none()

        order = self.request.query_params.get("order")
        if order == "created_oldest":
            return queryset.order_by("created_at", "id").distinct()
        if order == "created_newest":
            return queryset.order_by("-created_at", "-id").distinct()
        if order == "likes_desc":
            return queryset.order_by("-like_count", "-created_at", "-id").distinct()
        return queryset.order_by("-like_count", "-created_at", "-id").distinct()

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def contributors(self, request):
        return Response(trick_contributors(self.get_serializer_context()))

    @action(
        detail=True,
        methods=["post", "delete"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="master",
    )
    def master(self, request, pk=None):
        entry = self.get_object()
        if entry.status != TrickEntry.Status.APPROVED:
            return Response(
                {"detail": "Only approved tricks can be marked as mastered."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        mastered = request.method != "DELETE"
        if mastered:
            TrickEntryMastery.objects.get_or_create(user=request.user, trick_entry=entry)
        else:
            TrickEntryMastery.objects.filter(user=request.user, trick_entry=entry).delete()
        entry.is_mastered = mastered
        return Response(self.get_serializer(entry).data)

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            is_direct_publish = is_manager(request.user)
            next_status = (
                TrickEntry.Status.APPROVED
                if is_direct_publish
                else TrickEntry.Status.PENDING
            )
            entry = serializer.save(
                author=request.user,
                status=next_status,
                reviewer=request.user if is_direct_publish else None,
                review_note="manager_direct_publish" if is_direct_publish else "",
                reviewed_at=timezone.now() if is_direct_publish else None,
            )
            _approval_event, approval_created = award_trick_approval_if_needed(
                entry, actor=request.user
            )
            log_event(
                request.user,
                (
                    ContributionEvent.EventType.ADMIN
                    if is_direct_publish
                    else ContributionEvent.EventType.ISSUE
                ),
                entry,
                {
                    "action": (
                        "create_trick_entry_direct_publish"
                        if is_direct_publish
                        else "create_trick_entry"
                    ),
                    "status": next_status,
                },
            )
            if (
                is_direct_publish
                and approval_created
                and entry.author_id != request.user.id
            ):
                create_notification(
                    user=entry.author,
                    actor=request.user,
                    target=entry,
                    title=f"trick 已通过：{entry.title}",
                    content=f"你的 trick 已审核通过，贡献值 +{TRICK_APPROVAL_SCORE_DELTA}。",
                    link="/competitions?tab=tricks",
                    level=UserNotification.Level.INFO,
                )
            return Response(
                self.get_serializer(entry).data, status=status.HTTP_201_CREATED
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop("partial", False)
            entry_id = self.get_object().pk
            with transaction.atomic():
                entry = TrickEntry.objects.select_for_update().get(pk=entry_id)
                if not (is_manager(request.user) or entry.author_id == request.user.id):
                    return Response(
                        {"detail": "No permission to edit this trick."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                if (
                    not is_manager(request.user)
                    and entry.status == TrickEntry.Status.PENDING
                ):
                    return Response(
                        {
                            "detail": (
                                "Pending tricks are immutable until review. "
                                "Withdraw and resubmit to change the content."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                serializer = self.get_serializer(
                    entry, data=request.data, partial=partial
                )
                serializer.is_valid(raise_exception=True)
                previous_status = entry.status

                next_status = entry.status
                if entry.author_id == request.user.id and not is_manager(request.user):
                    next_status = TrickEntry.Status.PENDING
                elif is_manager(request.user):
                    next_status = TrickEntry.Status.APPROVED

                entry = serializer.save(
                    status=next_status,
                    reviewer=request.user if next_status == TrickEntry.Status.APPROVED else None,
                    review_note=(
                        "manager_direct_publish"
                        if next_status == TrickEntry.Status.APPROVED and is_manager(request.user)
                        else ""
                    ),
                    reviewed_at=(
                        timezone.now()
                        if next_status == TrickEntry.Status.APPROVED and is_manager(request.user)
                        else None
                    ),
                )
                if (
                    previous_status != TrickEntry.Status.APPROVED
                    and next_status == TrickEntry.Status.APPROVED
                ):
                    award_trick_approval_if_needed(entry, actor=request.user)
            log_event(
                request.user,
                (
                    ContributionEvent.EventType.ISSUE
                    if entry.author_id == request.user.id
                    else ContributionEvent.EventType.ADMIN
                ),
                entry,
                {"action": "update_trick_entry", "status": next_status},
            )
            return Response(serializer.data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        try:
            entry = self.get_object()
            if not (is_manager(request.user) or entry.author_id == request.user.id):
                return Response(
                    {"detail": "No permission to delete this trick."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            review_note = normalize_review_note(request.data.get("review_note", ""))
            with transaction.atomic():
                approval_rollback_created = False
                delete_review_reward_users = []
                delete_review_pending = (
                    entry.delete_vote_review_status
                    == TrickEntry.DeleteVoteReviewStatus.PENDING
                )
                if delete_review_pending and is_manager(request.user):
                    entry.delete_vote_review_status = (
                        TrickEntry.DeleteVoteReviewStatus.DELETED
                    )
                    entry.delete_vote_reviewer = request.user
                    entry.delete_vote_review_note = review_note
                    entry.delete_vote_reviewed_at = timezone.now()
                    entry.save(
                        update_fields=[
                            "delete_vote_review_status",
                            "delete_vote_reviewer",
                            "delete_vote_review_note",
                            "delete_vote_reviewed_at",
                            "updated_at",
                        ]
                    )

                if is_manager(request.user):
                    _rollback_event, approval_rollback_created = (
                        rollback_trick_approval_reward_if_needed(
                            entry, actor=request.user
                        )
                    )

                    if delete_review_pending:
                        reward_records = list(
                            TrickEntryDownvote.objects.select_for_update()
                            .select_related("user")
                            .filter(
                                trick_entry=entry,
                                rewarded_at__isnull=True,
                            )
                        )
                        for record in reward_records:
                            _reward_event, reward_created = apply_trick_contribution_delta(
                                user=record.user,
                                delta=TRICK_DELETE_REVIEW_REWARD_DELTA,
                                action_type=TrickContributionEvent.ActionType.TRICK_DELETE_REVIEW_REWARD,
                                trick_entry=entry,
                                actor=request.user,
                                event_key=f"trick-delete-review-reward:{entry.id}:{record.user_id}",
                                metadata={"trick_id": entry.id},
                            )
                            if reward_created:
                                record.rewarded_at = timezone.now()
                                record.save(update_fields=["rewarded_at"])
                                delete_review_reward_users.append(record.user)

                archive_deleted_content(
                    instance=entry,
                    operator=request.user,
                    delete_action=DeletedContentArchive.DeleteAction.DELETE,
                )
                if is_manager(request.user) and entry.author_id != request.user.id:
                    if delete_review_pending:
                        author_notice_parts = ["你的 trick 删除审核已结束，结果为删除。"]
                        if approval_rollback_created:
                            author_notice_parts.append(
                                f"投稿贡献值已回滚 {TRICK_APPROVAL_SCORE_DELTA}。"
                            )
                        if review_note:
                            author_notice_parts.append(
                                f"审核批注：{review_note[:180]}"
                            )
                        create_notification(
                            user=entry.author,
                            actor=request.user,
                            target=entry,
                            title=f"trick 删除审核完成：{entry.title}",
                            content=" ".join(author_notice_parts),
                            link="/competitions?tab=tricks",
                            level=UserNotification.Level.WARNING,
                        )
                    elif review_note:
                        create_notification(
                            user=entry.author,
                            actor=request.user,
                            target=entry,
                            title=f"trick 已删除：{entry.title}",
                            content=f"删除说明：{review_note[:180]}",
                            link="",
                            level=UserNotification.Level.WARNING,
                        )
                if delete_review_pending and delete_review_reward_users:
                    bulk_notify_users(
                        users=delete_review_reward_users,
                        title=f"你参与点踩的 trick 已删除：{entry.title}",
                        content=f"管理员已确认删除，对应贡献值奖励 +{TRICK_DELETE_REVIEW_REWARD_DELTA} 已发放。",
                        link="/competitions?tab=tricks",
                        actor=request.user,
                        target=entry,
                        level=UserNotification.Level.INFO,
                    )
                log_event(
                    request.user,
                    (
                        ContributionEvent.EventType.ISSUE
                        if entry.author_id == request.user.id
                        else ContributionEvent.EventType.ADMIN
                    ),
                    entry,
                    {
                        "action": "delete_trick_entry",
                        "review_note": review_note[:500],
                    },
                )
                self.perform_destroy(entry)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="like",
    )
    def like(self, request, pk=None):
        entry = self.get_object()
        if entry.status != TrickEntry.Status.APPROVED:
            return Response(
                {"detail": "Only approved tricks can be liked."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if entry.author_id == request.user.id:
            return Response(
                {"detail": "不能给自己的 trick 点赞。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        existing_like = TrickEntryLike.objects.filter(
            user=request.user, trick_entry=entry
        ).first()
        if existing_like is None:
            if entry.delete_vote_review_status == TrickEntry.DeleteVoteReviewStatus.PENDING:
                return Response(
                    {"detail": "该 trick 正在删除审核中，暂不可新增点赞。"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if get_trick_contribution_score(request.user) < TRICK_LIKE_MIN_SCORE:
                return Response(
                    {
                        "detail": f"贡献值达到 {TRICK_LIKE_MIN_SCORE} 后才可点赞。",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        like, created = TrickEntryLike.objects.get_or_create(
            user=request.user, trick_entry=entry
        )
        if created:
            apply_trick_contribution_delta(
                user=entry.author,
                delta=TRICK_LIKE_RECEIVED_DELTA,
                action_type=TrickContributionEvent.ActionType.TRICK_RECEIVED_LIKE,
                trick_entry=entry,
                actor=request.user,
                event_key=f"trick-like:{like.id}:author",
                metadata={"trick_id": entry.id, "like_id": like.id},
            )
            log_event(
                request.user,
                ContributionEvent.EventType.STAR,
                entry,
                {"action": "like_trick_entry", "like_id": like.id},
            )
            if entry.author_id != request.user.id:
                create_notification(
                    user=entry.author,
                    actor=request.user,
                    target=entry,
                    title=f"trick 收到点赞：{entry.title}",
                    content=f"你的 trick 收到 1 个点赞，贡献值 +{TRICK_LIKE_RECEIVED_DELTA}。",
                    link="/competitions?tab=tricks",
                    level=UserNotification.Level.INFO,
                )
        entry.like_count = TrickEntryLike.objects.filter(trick_entry=entry).count()
        entry.is_liked = True
        entry.downvote_count = TrickEntryDownvote.objects.filter(trick_entry=entry).count()
        entry.is_downvoted = TrickEntryDownvote.objects.filter(
            user=request.user, trick_entry=entry
        ).exists()
        return Response(self.get_serializer(entry).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="unlike",
    )
    def unlike(self, request, pk=None):
        entry = self.get_object()
        like = TrickEntryLike.objects.filter(user=request.user, trick_entry=entry).first()
        if like is not None:
            apply_trick_contribution_delta(
                user=entry.author,
                delta=-TRICK_LIKE_RECEIVED_DELTA,
                action_type=TrickContributionEvent.ActionType.TRICK_RECEIVED_LIKE_ROLLBACK,
                trick_entry=entry,
                actor=request.user,
                event_key=f"trick-like-rollback:{like.id}:author",
                is_rollback=True,
                metadata={"trick_id": entry.id, "like_id": like.id},
            )
            like.delete()
        entry.like_count = TrickEntryLike.objects.filter(trick_entry=entry).count()
        entry.is_liked = False
        entry.downvote_count = TrickEntryDownvote.objects.filter(trick_entry=entry).count()
        entry.is_downvoted = TrickEntryDownvote.objects.filter(
            user=request.user, trick_entry=entry
        ).exists()
        return Response(self.get_serializer(entry).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="downvote",
    )
    def downvote(self, request, pk=None):
        entry = self.get_object()
        if entry.status != TrickEntry.Status.APPROVED:
            return Response(
                {"detail": "Only approved tricks can be downvoted."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if entry.author_id == request.user.id:
            return Response(
                {"detail": "不能给自己的 trick 点踩。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if entry.delete_vote_review_status != TrickEntry.DeleteVoteReviewStatus.NONE:
            return Response(
                {"detail": "该 trick 当前不可继续点踩。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if get_trick_contribution_score(request.user) < TRICK_DOWNVOTE_MIN_SCORE:
            return Response(
                {
                    "detail": f"贡献值达到 {TRICK_DOWNVOTE_MIN_SCORE} 后才可点踩。",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                downvote, created = TrickEntryDownvote.objects.get_or_create(
                    user=request.user,
                    trick_entry=entry,
                )
                if created:
                    apply_trick_contribution_delta(
                        user=request.user,
                        delta=TRICK_DOWNVOTE_CAST_DELTA,
                        action_type=TrickContributionEvent.ActionType.TRICK_CAST_DOWNVOTE,
                        trick_entry=entry,
                        actor=request.user,
                        event_key=f"trick-downvote-cast:{downvote.id}",
                        metadata={"trick_id": entry.id, "downvote_id": downvote.id},
                        minimum_balance_before=TRICK_DOWNVOTE_MIN_SCORE,
                    )
                    apply_trick_contribution_delta(
                        user=entry.author,
                        delta=TRICK_DOWNVOTE_RECEIVED_DELTA,
                        action_type=TrickContributionEvent.ActionType.TRICK_RECEIVED_DOWNVOTE,
                        trick_entry=entry,
                        actor=request.user,
                        event_key=f"trick-downvote-received:{downvote.id}:author",
                        metadata={"trick_id": entry.id, "downvote_id": downvote.id},
                    )
                    log_event(
                        request.user,
                        ContributionEvent.EventType.ISSUE,
                        entry,
                        {"action": "downvote_trick_entry", "downvote_id": downvote.id},
                    )
                    maybe_trigger_trick_delete_vote_review(entry, actor=request.user)
        except ValueError:
            return Response(
                {
                    "detail": f"贡献值达到 {TRICK_DOWNVOTE_MIN_SCORE} 后才可点踩。",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        entry.refresh_from_db()
        entry.like_count = TrickEntryLike.objects.filter(trick_entry=entry).count()
        entry.downvote_count = TrickEntryDownvote.objects.filter(trick_entry=entry).count()
        entry.is_liked = TrickEntryLike.objects.filter(
            user=request.user, trick_entry=entry
        ).exists()
        entry.is_downvoted = True
        return Response(self.get_serializer(entry).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="undownvote",
    )
    def undownvote(self, request, pk=None):
        entry = self.get_object()
        if entry.delete_vote_review_status != TrickEntry.DeleteVoteReviewStatus.NONE:
            return Response(
                {"detail": "该 trick 当前已进入审核流程，暂不可取消点踩。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            downvote = (
                TrickEntryDownvote.objects.select_for_update()
                .filter(user=request.user, trick_entry=entry)
                .first()
            )
            if downvote is not None:
                apply_trick_contribution_delta(
                    user=request.user,
                    delta=-TRICK_DOWNVOTE_CAST_DELTA,
                    action_type=TrickContributionEvent.ActionType.TRICK_CAST_DOWNVOTE_ROLLBACK,
                    trick_entry=entry,
                    actor=request.user,
                    event_key=f"trick-downvote-cast-rollback:{downvote.id}",
                    is_rollback=True,
                    metadata={"trick_id": entry.id, "downvote_id": downvote.id},
                )
                apply_trick_contribution_delta(
                    user=entry.author,
                    delta=-TRICK_DOWNVOTE_RECEIVED_DELTA,
                    action_type=TrickContributionEvent.ActionType.TRICK_RECEIVED_DOWNVOTE_ROLLBACK,
                    trick_entry=entry,
                    actor=request.user,
                    event_key=f"trick-downvote-received-rollback:{downvote.id}:author",
                    is_rollback=True,
                    metadata={"trick_id": entry.id, "downvote_id": downvote.id},
                )
                log_event(
                    request.user,
                    ContributionEvent.EventType.ISSUE,
                    entry,
                    {"action": "undownvote_trick_entry", "downvote_id": downvote.id},
                )
                downvote.delete()

        entry.refresh_from_db()
        entry.like_count = TrickEntryLike.objects.filter(trick_entry=entry).count()
        entry.downvote_count = TrickEntryDownvote.objects.filter(trick_entry=entry).count()
        entry.is_liked = TrickEntryLike.objects.filter(
            user=request.user, trick_entry=entry
        ).exists()
        entry.is_downvoted = False
        return Response(self.get_serializer(entry).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="set-status",
    )
    def set_status(self, request, pk=None):
        entry_id = self.get_object().pk
        next_status = request.data.get("status", "").strip()
        review_note = normalize_review_note(request.data.get("review_note", ""))
        if next_status not in dict(TrickEntry.Status.choices):
            return Response(
                {"detail": "Invalid status."}, status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            entry = TrickEntry.objects.select_for_update().select_related("author").get(
                pk=entry_id
            )
            entry.status = next_status
            entry.reviewer = request.user
            entry.review_note = review_note
            entry.reviewed_at = timezone.now()
            entry.save(
                update_fields=[
                    "status",
                    "reviewer",
                    "review_note",
                    "reviewed_at",
                    "updated_at",
                ]
            )
            approval_created = False
            if next_status == TrickEntry.Status.APPROVED:
                _approval_event, approval_created = award_trick_approval_if_needed(
                    entry, actor=request.user
                )
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            entry,
            {
                "action": "moderate_trick_entry",
                "status": next_status,
                "review_note": review_note[:500],
            },
        )
        if entry.author_id != request.user.id:
            is_rejected = next_status == TrickEntry.Status.REJECTED
            create_notification(
                user=entry.author,
                actor=request.user,
                target=entry,
                title=f"trick 已{'驳回' if is_rejected else '通过'}：{entry.title}",
                content=build_review_notification_content(
                    action="reject" if is_rejected else "approve",
                    review_note=review_note,
                    approved_fallback=(
                        f"你的 trick 已审核通过。{' 贡献值 +' + str(TRICK_APPROVAL_SCORE_DELTA) + '。' if approval_created else ''}"
                    ),
                    rejected_fallback="你的 trick 未通过审核，请根据批注修改后重新提交。",
                ),
                link="/competitions?tab=tricks",
                level=(
                    UserNotification.Level.WARNING
                    if is_rejected
                    else UserNotification.Level.INFO
                ),
            )
        return Response(self.get_serializer(entry).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="resolve-delete-review",
    )
    def resolve_delete_review(self, request, pk=None):
        entry = self.get_object()
        action = str(request.data.get("action", "")).strip().lower()
        review_note = normalize_review_note(request.data.get("review_note", ""))
        if entry.delete_vote_review_status != TrickEntry.DeleteVoteReviewStatus.PENDING:
            return Response(
                {"detail": "该 trick 当前不在删除审核队列中。"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if action not in {"keep", "delete"}:
            return Response(
                {"detail": "Invalid action."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if action == "delete":
            return self.destroy(request, pk=pk)

        entry.delete_vote_review_status = TrickEntry.DeleteVoteReviewStatus.KEPT
        entry.delete_vote_reviewer = request.user
        entry.delete_vote_review_note = review_note
        entry.delete_vote_reviewed_at = timezone.now()
        entry.save(
            update_fields=[
                "delete_vote_review_status",
                "delete_vote_reviewer",
                "delete_vote_review_note",
                "delete_vote_reviewed_at",
                "updated_at",
            ]
        )
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            entry,
            {"action": "resolve_trick_delete_review_keep"},
        )
        if entry.author_id != request.user.id:
            author_content = ["你的 trick 删除审核已结束，结果为保留。"]
            if review_note:
                author_content.append(f"审核批注：{review_note[:180]}")
            create_notification(
                user=entry.author,
                actor=request.user,
                target=entry,
                title=f"trick 删除审核完成：{entry.title}",
                content=" ".join(author_content),
                link="/competitions?tab=tricks",
                level=UserNotification.Level.INFO,
            )
        downvoters = list(
            User.objects.filter(
                id__in=TrickEntryDownvote.objects.filter(trick_entry=entry).values_list("user_id", flat=True)
            )
        )
        if downvoters:
            bulk_notify_users(
                users=downvoters,
                title=f"你参与点踩的 trick 已完成审核：{entry.title}",
                content="管理员已审核并决定保留该 trick，本次点踩消耗不会返还。",
                link="/competitions?tab=tricks",
                actor=request.user,
                target=entry,
                level=UserNotification.Level.INFO,
            )
        entry.like_count = TrickEntryLike.objects.filter(trick_entry=entry).count()
        entry.downvote_count = TrickEntryDownvote.objects.filter(trick_entry=entry).count()
        entry.is_liked = TrickEntryLike.objects.filter(
            user=request.user, trick_entry=entry
        ).exists()
        entry.is_downvoted = TrickEntryDownvote.objects.filter(
            user=request.user, trick_entry=entry
        ).exists()
        return Response(self.get_serializer(entry).data)


class TrickTermViewSet(ActionThrottleMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = TrickTermSerializer
    queryset = TrickTerm.objects.all().annotate(
        usage_count=Count("trick_entries", distinct=True)
    )

    def get_permissions(self):
        return [AllowAny()]

    def get_queryset(self):
        queryset = super().get_queryset().filter(
            is_active=True,
            is_builtin=True,
            slug__in=FIXED_TRICK_TERM_SLUGS,
        )

        search = self.request.query_params.get("search")
        if search:
            keyword = search.strip()
            queryset = queryset.filter(
                Q(name__icontains=keyword) | Q(description__icontains=keyword)
            )
        return queryset.order_by(build_fixed_trick_term_order_expression(), "name")


class TrickTermSuggestionViewSet(
    ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ReadOnlyModelViewSet
):
    serializer_class = TrickTermSuggestionSerializer
    queryset = (
        TrickTermSuggestion.objects.select_related("proposer", "reviewer")
        .prefetch_related("pending_trick_entries")
        .all()
    )

    def get_permissions(self):
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user

        if not user or not user.is_authenticated:
            return queryset.none()

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(TrickTermSuggestion.Status.choices):
            queryset = queryset.filter(status=status_filter)
        return queryset.order_by("-created_at")


class QuestionViewSet(ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = QuestionSerializer
    queryset = Question.objects.select_related("author", "category", "reviewer").annotate(
        answers_count=Count("answers")
    )
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def initial(self, request, *args, **kwargs):
        if not is_qa_module_enabled():
            raise NotFound(QA_MODULE_DISABLED_DETAIL)
        return super().initial(request, *args, **kwargs)

    def get_permissions(self):
        if self.action in {"approve", "reject", "bulk_moderate", "append_review_note"}:
            return [AdminOrSuperAdmin()]
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        if self.action == "mine":
            return [AuthenticatedAndNotBanned()]
        return [AuthenticatedAndNotBanned()]

    def get_queryset(self):
        queryset = super().get_queryset()
        sync_question_auto_close_states(queryset)
        user = self.request.user
        manager = is_manager(user)
        mine_only = self.request.query_params.get("mine") == "1"
        status_filter = self.request.query_params.get("status")
        status_filter = status_filter.strip() if isinstance(status_filter, str) else ""
        wants_hidden_only = status_filter == Question.Status.HIDDEN

        if manager:
            if self.action == "list" and not wants_hidden_only:
                queryset = queryset.exclude(status=Question.Status.HIDDEN)
        elif mine_only:
            if not user.is_authenticated:
                return queryset.none()
            queryset = queryset.filter(author=user)
            if self.action == "list" and not wants_hidden_only:
                queryset = queryset.exclude(status=Question.Status.HIDDEN)
            elif wants_hidden_only:
                archived_hidden_ids = list(
                    Question.objects.filter(author=user, status=Question.Status.HIDDEN)
                    .order_by("-updated_at", "-id")
                    .values_list("id", flat=True)[:30]
                )
                queryset = queryset.filter(id__in=archived_hidden_ids)
        elif user.is_authenticated:
            queryset = queryset.filter(
                Q(status__in=[Question.Status.OPEN, Question.Status.CLOSED])
                | Q(author=user, status=Question.Status.PENDING)
            )
        else:
            queryset = queryset.filter(
                status__in=[Question.Status.OPEN, Question.Status.CLOSED]
            )

        if manager:
            author_filter = self.request.query_params.get("author")
            if author_filter:
                author_filter = author_filter.strip()
                if author_filter.isdigit():
                    queryset = queryset.filter(author_id=int(author_filter))
                else:
                    queryset = queryset.filter(
                        author__username__icontains=author_filter
                    )

        if status_filter in dict(Question.Status.choices):
            if manager or mine_only:
                queryset = queryset.filter(status=status_filter)
            elif status_filter in {Question.Status.OPEN, Question.Status.CLOSED}:
                queryset = queryset.filter(status=status_filter)
            elif status_filter == Question.Status.PENDING and user.is_authenticated:
                queryset = queryset.filter(author=user, status=Question.Status.PENDING)
            else:
                queryset = queryset.none()

        category = self.request.query_params.get("category")
        if category:
            category = category.strip()
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__slug=category)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(title__icontains=token) | Q(content_md__icontains=token)
            )

        order = self.request.query_params.get("order")
        if order == "oldest":
            return queryset.order_by("updated_at")
        if order == "answers":
            return queryset.order_by("-answers_count", "-updated_at")
        if order == "created_oldest":
            return queryset.order_by("created_at")
        if order == "created_newest":
            return queryset.order_by("-created_at")

        return queryset.order_by("-updated_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        next_status = (
            Question.Status.OPEN
            if is_manager(request.user)
            else Question.Status.PENDING
        )
        question = serializer.save(
            author=request.user,
            status=next_status,
            auto_close_at=(
                build_question_auto_close_at()
                if next_status == Question.Status.OPEN
                else None
            ),
        )
        log_event(
            request.user,
            ContributionEvent.EventType.QUESTION,
            question,
            {"action": "create_question", "status": next_status},
        )
        if question.status == Question.Status.PENDING:
            apply_ai_moderation_to_pending(
                question, AIModerationRecord.TargetType.QUESTION
            )
        return Response(
            self.get_serializer(question).data, status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        question_id = self.get_object().pk
        partial = kwargs.pop("partial", False)
        manager = is_manager(request.user)
        with transaction.atomic():
            question = Question.objects.select_for_update().select_related(
                "author", "category"
            ).get(pk=question_id)
            if question.author_id != request.user.id and not manager:
                return Response(
                    {"detail": "No permission."}, status=status.HTTP_403_FORBIDDEN
                )
            if not manager and question.status == Question.Status.PENDING:
                return Response(
                    {
                        "detail": (
                            "Pending questions are immutable until review. "
                            "Delete and resubmit to change the content."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            serializer = self.get_serializer(question, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            next_status = question.status if manager else Question.Status.PENDING
            save_kwargs = {"status": next_status}
            if next_status != Question.Status.OPEN:
                save_kwargs["auto_close_at"] = None
            question = serializer.save(**save_kwargs)
        log_event(
            request.user,
            (
                ContributionEvent.EventType.ADMIN
                if manager
                else ContributionEvent.EventType.QUESTION
            ),
            question,
            {"action": "update_question", "status": next_status},
        )
        if not manager and question.status == Question.Status.PENDING:
            apply_ai_moderation_to_pending(
                question, AIModerationRecord.TargetType.QUESTION
            )
        return Response(self.get_serializer(question).data)

    def _apply_question_moderation(
        self,
        question,
        operator,
        action,
        review_note="",
        *,
        _locked=False,
    ):
        if not _locked:
            with transaction.atomic():
                locked_question = (
                    Question.objects.select_for_update()
                    .select_related("author", "category")
                    .get(pk=question.pk)
                )
                result = self._apply_question_moderation(
                    locked_question,
                    operator,
                    action,
                    review_note=review_note,
                    _locked=True,
                )
                if result[0]:
                    question.refresh_from_db()
                return result
        action = (action or "").strip().lower()
        manager = is_manager(operator)
        review_note = normalize_review_note(review_note)

        if action == "close":
            if question.status not in {Question.Status.OPEN, Question.Status.CLOSED}:
                return (
                    False,
                    status.HTTP_400_BAD_REQUEST,
                    "Only reviewed questions can be closed.",
                )
            if question.author_id != operator.id and not manager:
                return False, status.HTTP_403_FORBIDDEN, "No permission."
            question.status = Question.Status.CLOSED
            question.auto_close_at = None
            question.save(update_fields=["status", "auto_close_at", "updated_at"])
            log_event(
                operator,
                (
                    ContributionEvent.EventType.ADMIN
                    if manager
                    else ContributionEvent.EventType.QUESTION
                ),
                question,
                {"action": "close_question"},
            )
            return True, status.HTTP_200_OK, None

        if action == "reopen":
            if question.status not in {Question.Status.OPEN, Question.Status.CLOSED}:
                return (
                    False,
                    status.HTTP_400_BAD_REQUEST,
                    "Only reviewed questions can be reopened.",
                )
            if question.author_id != operator.id and not manager:
                return False, status.HTTP_403_FORBIDDEN, "No permission."
            question.status = Question.Status.OPEN
            question.auto_close_at = build_question_auto_close_at()
            question.reviewer = operator
            question.review_note = review_note
            question.reviewed_at = timezone.now()
            question.save(
                update_fields=[
                    "status",
                    "auto_close_at",
                    "reviewer",
                    "review_note",
                    "reviewed_at",
                    "updated_at",
                ]
            )
            log_event(
                operator,
                (
                    ContributionEvent.EventType.ADMIN
                    if manager
                    else ContributionEvent.EventType.QUESTION
                ),
                question,
                {"action": "reopen_question"},
            )
            return True, status.HTTP_200_OK, None

        if action == "approve":
            if not manager:
                return (
                    False,
                    status.HTTP_403_FORBIDDEN,
                    "Only admins can approve questions.",
                )
            if question.status != Question.Status.PENDING:
                return (
                    False,
                    status.HTTP_400_BAD_REQUEST,
                    "Question is not pending review.",
                )
            question.status = Question.Status.OPEN
            question.auto_close_at = build_question_auto_close_at()
            question.reviewer = operator
            question.review_note = review_note
            question.reviewed_at = timezone.now()
            question.save(
                update_fields=[
                    "status",
                    "auto_close_at",
                    "reviewer",
                    "review_note",
                    "reviewed_at",
                    "updated_at",
                ]
            )
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                question,
                {"action": "approve_question"},
            )
            if question.author_id != operator.id:
                create_notification(
                    user=question.author,
                    actor=operator,
                    target=question,
                    title=f"你的问题已通过审核：{question.title}",
                    content=build_review_notification_content(
                        action="approve",
                        review_note=review_note,
                        approved_fallback="问题现在已对外展示。",
                        rejected_fallback="",
                    ),
                    link="/questions",
                )
            return True, status.HTTP_200_OK, None

        if action == "reject":
            if not manager:
                return (
                    False,
                    status.HTTP_403_FORBIDDEN,
                    "Only admins can reject questions.",
                )
            if question.status != Question.Status.PENDING:
                return (
                    False,
                    status.HTTP_400_BAD_REQUEST,
                    "Question is not pending review.",
                )
            question.status = Question.Status.HIDDEN
            question.auto_close_at = None
            question.reviewer = operator
            question.review_note = review_note
            question.reviewed_at = timezone.now()
            question.save(
                update_fields=[
                    "status",
                    "auto_close_at",
                    "reviewer",
                    "review_note",
                    "reviewed_at",
                    "updated_at",
                ]
            )
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                question,
                {"action": "reject_question"},
            )
            if question.author_id != operator.id:
                create_notification(
                    user=question.author,
                    actor=operator,
                    target=question,
                    title=f"你的问题未通过审核：{question.title}",
                    content=build_review_notification_content(
                        action="reject",
                        review_note=review_note,
                        approved_fallback="",
                        rejected_fallback="请根据管理员批注修改后重新提交。",
                    ),
                    link="/profile",
                    level=UserNotification.Level.WARNING,
                )
            return True, status.HTTP_200_OK, None

        if action == "hide":
            if question.author_id != operator.id and not manager:
                return False, status.HTTP_403_FORBIDDEN, "No permission."
            with transaction.atomic():
                if question.status != Question.Status.HIDDEN:
                    archive_deleted_content(
                        instance=question,
                        operator=operator,
                        delete_action=DeletedContentArchive.DeleteAction.HIDE,
                    )
                question.status = Question.Status.HIDDEN
                question.auto_close_at = None
                question.save(update_fields=["status", "auto_close_at", "updated_at"])
            log_event(
                operator,
                (
                    ContributionEvent.EventType.ADMIN
                    if manager
                    else ContributionEvent.EventType.QUESTION
                ),
                question,
                {"action": "hide_question"},
            )
            return True, status.HTTP_200_OK, None

        if action == "restore":
            if question.author_id != operator.id and not manager:
                return False, status.HTTP_403_FORBIDDEN, "No permission."
            if question.status != Question.Status.HIDDEN:
                return (
                    False,
                    status.HTTP_400_BAD_REQUEST,
                    "Only hidden questions can be restored.",
                )
            next_status = Question.Status.OPEN if manager else Question.Status.PENDING
            question.status = next_status
            question.auto_close_at = (
                build_question_auto_close_at()
                if next_status == Question.Status.OPEN
                else None
            )
            question.save(update_fields=["status", "auto_close_at", "updated_at"])
            log_event(
                operator,
                (
                    ContributionEvent.EventType.ADMIN
                    if manager
                    else ContributionEvent.EventType.QUESTION
                ),
                question,
                {"action": "restore_question", "status": next_status},
            )
            return True, status.HTTP_200_OK, None

        return False, status.HTTP_400_BAD_REQUEST, "Invalid moderation action."

    def destroy(self, request, *args, **kwargs):
        question = self.get_object()
        ok, error_status, detail = self._apply_question_moderation(
            question, request.user, "hide"
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def close(self, request, pk=None):
        question = self.get_object()
        ok, error_status, detail = self._apply_question_moderation(
            question, request.user, "close"
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(question).data)

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def reopen(self, request, pk=None):
        question = self.get_object()
        ok, error_status, detail = self._apply_question_moderation(
            question, request.user, "reopen"
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(question).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def approve(self, request, pk=None):
        question = self.get_object()
        ok, error_status, detail = self._apply_question_moderation(
            question, request.user, "approve", review_note=request.data.get("review_note", "")
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(question).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def reject(self, request, pk=None):
        question = self.get_object()
        ok, error_status, detail = self._apply_question_moderation(
            question, request.user, "reject", review_note=request.data.get("review_note", "")
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(question).data)

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def restore(self, request, pk=None):
        question = (
            Question.objects.select_related("author", "category").filter(pk=pk).first()
        )
        if not question:
            return Response(
                {"detail": "Question not found."}, status=status.HTTP_404_NOT_FOUND
            )
        ok, error_status, detail = self._apply_question_moderation(
            question, request.user, "restore"
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(question).data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="bulk-moderate",
    )
    def bulk_moderate(self, request):
        raw_ids = request.data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                question_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if question_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if question_id not in ids:
                ids.append(question_id)

        action_name = str(request.data.get("action", "")).strip().lower()
        if action_name not in {"approve", "reject", "close", "reopen", "hide"}:
            return Response(
                {"detail": "action must be approve, reject, close, reopen or hide."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        question_map = {
            item.id: item
            for item in self.get_queryset()
            .filter(id__in=ids)
            .select_related("author", "category")
        }
        results = []
        success_count = 0
        for question_id in ids:
            question = question_map.get(question_id)
            if not question:
                results.append(
                    {
                        "id": question_id,
                        "success": False,
                        "detail": "Question not found or inaccessible.",
                    }
                )
                continue

            ok, _, detail = self._apply_question_moderation(
                question,
                request.user,
                action_name,
                review_note=request.data.get("review_note", ""),
            )
            if ok:
                success_count += 1
                results.append(
                    {"id": question_id, "success": True, "status": question.status}
                )
            else:
                results.append({"id": question_id, "success": False, "detail": detail})

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )

    @action(
        detail=False, methods=["get"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def mine(self, request):
        status_filter = request.query_params.get("status")
        status_filter = status_filter.strip() if isinstance(status_filter, str) else ""
        queryset = Question.objects.filter(author=request.user).select_related(
            "author", "category"
        )
        sync_question_auto_close_states(queryset)
        if status_filter in dict(Question.Status.choices):
            queryset = queryset.filter(status=status_filter)
        else:
            queryset = queryset.exclude(status=Question.Status.HIDDEN)
        if status_filter == Question.Status.HIDDEN:
            hidden_ids = list(
                Question.objects.filter(
                    author=request.user, status=Question.Status.HIDDEN
                )
                .order_by("-updated_at", "-id")
                .values_list("id", flat=True)[:30]
            )
            queryset = queryset.filter(id__in=hidden_ids)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class AnswerViewSet(ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet):
    serializer_class = AnswerSerializer
    queryset = Answer.objects.select_related(
        "author", "question", "question__author", "reviewer"
    ).all()
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def initial(self, request, *args, **kwargs):
        if not is_qa_module_enabled():
            raise NotFound(QA_MODULE_DISABLED_DETAIL)
        return super().initial(request, *args, **kwargs)

    def get_permissions(self):
        if self.action in {"approve", "reject", "bulk_moderate", "append_review_note"}:
            return [AdminOrSuperAdmin()]
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        if self.action == "mine":
            return [AuthenticatedAndNotBanned()]
        return [AuthenticatedAndNotBanned()]

    def get_queryset(self):
        queryset = super().get_queryset()
        question_id = self.request.query_params.get("question")
        if question_id:
            queryset = queryset.filter(question_id=question_id)

        user = self.request.user
        manager = is_manager(user)
        status_filter = self.request.query_params.get("status")
        status_filter = status_filter.strip() if isinstance(status_filter, str) else ""

        if manager:
            author_filter = self.request.query_params.get("author")
            if author_filter:
                author_filter = author_filter.strip()
                if author_filter.isdigit():
                    queryset = queryset.filter(author_id=int(author_filter))
                else:
                    queryset = queryset.filter(
                        author__username__icontains=author_filter
                    )
        elif user.is_authenticated:
            queryset = queryset.filter(
                Q(
                    status=Answer.Status.VISIBLE,
                    question__status__in=[Question.Status.OPEN, Question.Status.CLOSED],
                )
                | Q(author=user, status=Answer.Status.PENDING)
            )
        else:
            queryset = queryset.filter(
                status=Answer.Status.VISIBLE,
                question__status__in=[Question.Status.OPEN, Question.Status.CLOSED],
            )

        if status_filter in dict(Answer.Status.choices):
            if manager:
                queryset = queryset.filter(status=status_filter)
            elif status_filter == Answer.Status.VISIBLE:
                queryset = queryset.filter(status=Answer.Status.VISIBLE)
            elif status_filter == Answer.Status.PENDING and user.is_authenticated:
                queryset = queryset.filter(author=user, status=Answer.Status.PENDING)
            else:
                queryset = queryset.none()

        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(content_md__icontains=search.strip())

        order = self.request.query_params.get("order")
        if order == "latest":
            return queryset.order_by("-created_at")
        if order == "accepted_first":
            return queryset.order_by("-is_accepted", "-created_at")
        return queryset.order_by("created_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        question = serializer.validated_data["question"]
        sync_question_auto_close_state(question)
        if question.status != Question.Status.OPEN:
            return Response(
                {"detail": "Question is closed."}, status=status.HTTP_400_BAD_REQUEST
            )
        next_status = (
            Answer.Status.VISIBLE if is_manager(request.user) else Answer.Status.PENDING
        )
        answer = serializer.save(author=request.user, status=next_status)
        log_event(
            request.user,
            ContributionEvent.EventType.ANSWER,
            answer,
            {
                "action": "create_answer",
                "question_id": question.id,
                "status": next_status,
            },
        )
        if answer.status == Answer.Status.PENDING:
            apply_ai_moderation_to_pending(answer, AIModerationRecord.TargetType.ANSWER)
        if (
            answer.status == Answer.Status.VISIBLE
            and question.author_id != request.user.id
        ):
            create_notification(
                user=question.author,
                actor=request.user,
                target=answer,
                title=f"你的问题收到新回答：{question.title}",
                content=answer.content_md[:180],
                link="/questions",
            )
        return Response(
            self.get_serializer(answer).data, status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        answer_id = self.get_object().pk
        partial = kwargs.pop("partial", False)
        manager = is_manager(request.user)
        with transaction.atomic():
            answer = Answer.objects.select_for_update().select_related(
                "author", "question"
            ).get(pk=answer_id)
            if answer.author_id != request.user.id and not manager:
                return Response(
                    {"detail": "No permission to edit this answer."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if not manager and answer.status == Answer.Status.PENDING:
                return Response(
                    {
                        "detail": (
                            "Pending answers are immutable until review. "
                            "Delete and resubmit to change the content."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            serializer = self.get_serializer(answer, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            save_kwargs = {}
            if not manager:
                save_kwargs["status"] = Answer.Status.PENDING
                if answer.is_accepted:
                    save_kwargs["is_accepted"] = False
            answer = serializer.save(**save_kwargs)
        log_event(
            request.user,
            (
                ContributionEvent.EventType.ADMIN
                if manager
                else ContributionEvent.EventType.ANSWER
            ),
            answer,
            {
                "action": "update_answer",
                "status": save_kwargs.get("status", answer.status),
                "is_accepted": answer.is_accepted,
            },
        )
        if not manager and answer.status == Answer.Status.PENDING:
            apply_ai_moderation_to_pending(answer, AIModerationRecord.TargetType.ANSWER)
        return Response(self.get_serializer(answer).data)

    def _apply_answer_moderation(
        self,
        answer,
        operator,
        action,
        review_note="",
        *,
        _locked=False,
    ):
        if not _locked:
            with transaction.atomic():
                locked_answer = (
                    Answer.objects.select_for_update()
                    .select_related("author", "question", "question__author")
                    .get(pk=answer.pk)
                )
                result = self._apply_answer_moderation(
                    locked_answer,
                    operator,
                    action,
                    review_note=review_note,
                    _locked=True,
                )
                if result[0]:
                    answer.refresh_from_db()
                return result
        action = (action or "").strip().lower()
        review_note = normalize_review_note(review_note)
        if not is_manager(operator):
            return False, status.HTTP_403_FORBIDDEN, "Only admins can moderate answers."

        if action == "approve":
            if answer.status != Answer.Status.PENDING:
                return (
                    False,
                    status.HTTP_400_BAD_REQUEST,
                    "Answer is not pending review.",
            )
            answer.status = Answer.Status.VISIBLE
            answer.reviewer = operator
            answer.review_note = review_note
            answer.reviewed_at = timezone.now()
            answer.save(
                update_fields=[
                    "status",
                    "reviewer",
                    "review_note",
                    "reviewed_at",
                    "updated_at",
                ]
            )
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                answer,
                {"action": "approve_answer"},
            )
            if answer.author_id != operator.id:
                create_notification(
                    user=answer.author,
                    actor=operator,
                    target=answer,
                    title=f"你的回答已通过审核：{answer.question.title}",
                    content=build_review_notification_content(
                        action="approve",
                        review_note=review_note,
                        approved_fallback="回答现在已对外展示。",
                        rejected_fallback="",
                    ),
                    link="/questions",
                )
            return True, status.HTTP_200_OK, None

        if action == "reject":
            if answer.status != Answer.Status.PENDING:
                return (
                    False,
                    status.HTTP_400_BAD_REQUEST,
                    "Answer is not pending review.",
            )
            answer.status = Answer.Status.HIDDEN
            answer.is_accepted = False
            answer.reviewer = operator
            answer.review_note = review_note
            answer.reviewed_at = timezone.now()
            answer.save(
                update_fields=[
                    "status",
                    "is_accepted",
                    "reviewer",
                    "review_note",
                    "reviewed_at",
                    "updated_at",
                ]
            )
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                answer,
                {"action": "reject_answer"},
            )
            if answer.author_id != operator.id:
                create_notification(
                    user=answer.author,
                    actor=operator,
                    target=answer,
                    title=f"你的回答未通过审核：{answer.question.title}",
                    content=build_review_notification_content(
                        action="reject",
                        review_note=review_note,
                        approved_fallback="",
                        rejected_fallback="请根据管理员批注修改后重新提交。",
                    ),
                    link="/profile",
                    level=UserNotification.Level.WARNING,
                )
            return True, status.HTTP_200_OK, None

        if action == "hide":
            with transaction.atomic():
                if answer.status != Answer.Status.HIDDEN:
                    archive_deleted_content(
                        instance=answer,
                        operator=operator,
                        delete_action=DeletedContentArchive.DeleteAction.HIDE,
                    )
                answer.status = Answer.Status.HIDDEN
                answer.is_accepted = False
                answer.save(update_fields=["status", "is_accepted", "updated_at"])
            log_event(
                operator,
                ContributionEvent.EventType.ADMIN,
                answer,
                {"action": "hide_answer"},
            )
            return True, status.HTTP_200_OK, None

        return False, status.HTTP_400_BAD_REQUEST, "Invalid moderation action."

    def destroy(self, request, *args, **kwargs):
        answer = self.get_object()
        if answer.author_id != request.user.id and not is_manager(request.user):
            return Response(
                {"detail": "No permission to remove this answer."},
                status=status.HTTP_403_FORBIDDEN,
            )
        with transaction.atomic():
            if answer.status != Answer.Status.HIDDEN:
                archive_deleted_content(
                    instance=answer,
                    operator=request.user,
                    delete_action=DeletedContentArchive.DeleteAction.HIDE,
                )
            answer.status = Answer.Status.HIDDEN
            answer.save(update_fields=["status", "updated_at"])
        log_event(
            request.user,
            ContributionEvent.EventType.ANSWER,
            answer,
            {"action": "hide_answer"},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def accept(self, request, pk=None):
        answer = self.get_object()
        question = answer.question
        sync_question_auto_close_state(question)
        if answer.status != Answer.Status.VISIBLE:
            return Response(
                {"detail": "Only visible answers can be accepted."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if question.author_id != request.user.id and not is_manager(request.user):
            return Response(
                {"detail": "No permission."}, status=status.HTTP_403_FORBIDDEN
            )

        with transaction.atomic():
            Answer.objects.filter(question=question, is_accepted=True).update(
                is_accepted=False
            )
            answer.is_accepted = True
            answer.save(update_fields=["is_accepted", "updated_at"])

        log_event(
            request.user,
            ContributionEvent.EventType.ANSWER,
            answer,
            {"action": "accept_answer"},
        )
        if answer.author_id != request.user.id:
            create_notification(
                user=answer.author,
                actor=request.user,
                target=answer,
                title=f"你的回答已被采纳：{question.title}",
                content="恭喜！该回答被问题发起者设置为已采纳。",
                link="/questions",
            )
        return Response(self.get_serializer(answer).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def approve(self, request, pk=None):
        answer = self.get_object()
        ok, error_status, detail = self._apply_answer_moderation(
            answer, request.user, "approve", review_note=request.data.get("review_note", "")
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(answer).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def reject(self, request, pk=None):
        answer = self.get_object()
        ok, error_status, detail = self._apply_answer_moderation(
            answer, request.user, "reject", review_note=request.data.get("review_note", "")
        )
        if not ok:
            return Response({"detail": detail}, status=error_status)
        return Response(self.get_serializer(answer).data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="bulk-moderate",
    )
    def bulk_moderate(self, request):
        raw_ids = request.data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                answer_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if answer_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if answer_id not in ids:
                ids.append(answer_id)

        action_name = str(request.data.get("action", "")).strip().lower()
        if action_name not in {"approve", "reject", "hide"}:
            return Response(
                {"detail": "action must be approve, reject or hide."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        answer_map = {
            item.id: item
            for item in self.get_queryset()
            .filter(id__in=ids)
            .select_related("author", "question", "question__author")
        }
        results = []
        success_count = 0
        for answer_id in ids:
            answer = answer_map.get(answer_id)
            if not answer:
                results.append(
                    {
                        "id": answer_id,
                        "success": False,
                        "detail": "Answer not found or inaccessible.",
                    }
                )
                continue

            ok, _, detail = self._apply_answer_moderation(
                answer,
                request.user,
                action_name,
                review_note=request.data.get("review_note", ""),
            )
            if ok:
                success_count += 1
                results.append(
                    {"id": answer_id, "success": True, "status": answer.status}
                )
            else:
                results.append({"id": answer_id, "success": False, "detail": detail})

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )

    @action(
        detail=False, methods=["get"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def mine(self, request):
        queryset = Answer.objects.filter(author=request.user).select_related(
            "author", "question", "question__author"
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


def filter_announcements_for_audience(queryset, user):
    allowed = [Announcement.TargetAudience.ALL]
    if (
        user
        and user.is_authenticated
        and user.is_active
        and not user.is_banned
    ):
        allowed.append(Announcement.TargetAudience.LOGGED_IN)
        if user.role in {User.Role.SCHOOL, User.Role.ADMIN, User.Role.SUPERADMIN}:
            allowed.append(Announcement.TargetAudience.SCHOOL)
        if user.role in {User.Role.ADMIN, User.Role.SUPERADMIN}:
            allowed.append(Announcement.TargetAudience.ADMIN)
    return queryset.filter(target_audience__in=allowed)


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    queryset = Announcement.objects.select_related("created_by").all()

    def get_permissions(self):
        if self.action in {
            "list",
            "retrieve",
            "published_history",
            "banner",
            "popup_candidate",
            "reader",
        }:
            return [AllowAny()]
        if self.action in {"acknowledge", "unread"}:
            return [AuthenticatedAndNotBanned()]
        return [AdminOrSuperAdmin()]

    def _filter_for_audience(self, queryset, user):
        return filter_announcements_for_audience(queryset, user)

    def _notification_recipients(self, announcement, actor):
        recipients = User.objects.filter(is_active=True, is_banned=False)
        if actor and actor.is_authenticated:
            recipients = recipients.exclude(id=actor.id)

        if announcement.target_audience == Announcement.TargetAudience.ADMIN:
            recipients = recipients.filter(role__in=[User.Role.ADMIN, User.Role.SUPERADMIN])
        elif announcement.target_audience == Announcement.TargetAudience.SCHOOL:
            recipients = recipients.filter(
                role__in=[User.Role.SCHOOL, User.Role.ADMIN, User.Role.SUPERADMIN]
            )

        return recipients.only("id", "is_active", "is_banned", "role")

    def _should_notify_now(self, announcement):
        now = timezone.now()
        if not announcement.send_notification or announcement.notified_at:
            return False
        if announcement.archived_at or not announcement.is_published:
            return False
        if announcement.start_at and announcement.start_at > now:
            return False
        if announcement.end_at and announcement.end_at < now:
            return False
        return True

    def _notification_level(self, announcement):
        if announcement.level in {
            Announcement.Level.EMERGENCY,
            Announcement.Level.IMPORTANT,
        }:
            return UserNotification.Level.WARNING
        return UserNotification.Level.INFO

    def _maybe_notify_announcement(self, request, announcement):
        if not self._should_notify_now(announcement):
            return False
        bulk_notify_users(
            users=self._notification_recipients(announcement, request.user),
            actor=request.user,
            target=announcement,
            title=f"新公告：{announcement.title}",
            content=(announcement.summary or announcement.content_md or "")[:180],
            link=f"/announcements?announcement={announcement.id}",
            level=self._notification_level(announcement),
        )
        announcement.notified_at = timezone.now()
        announcement.save(update_fields=["notified_at", "updated_at"])
        return True

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        include_all = self.request.query_params.get("all") == "1"

        manager_detail_actions = {
            "retrieve",
            "update",
            "partial_update",
            "destroy",
            "publish",
            "withdraw",
            "archive",
            "restore_archive",
        }
        can_access_all = is_manager(user) and (
            include_all or self.action in manager_detail_actions or self.action == "stats"
        )

        if not can_access_all:
            queryset = queryset.active()
            queryset = self._filter_for_audience(queryset, user)
            if self.action == "list":
                queryset = queryset.filter(show_in_list=True)

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        announcement = serializer.save(created_by=request.user)
        log_event(request.user, ContributionEvent.EventType.ANNOUNCEMENT, announcement)
        self._maybe_notify_announcement(request, announcement)
        return Response(
            self.get_serializer(announcement).data, status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        announcement = self.get_object()
        was_notified = bool(announcement.notified_at)
        serializer = self.get_serializer(
            announcement, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        announcement = serializer.save()
        log_event(
            request.user,
            ContributionEvent.EventType.ANNOUNCEMENT,
            announcement,
            {"action": "update_announcement"},
        )
        if not was_notified:
            self._maybe_notify_announcement(request, announcement)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        announcement = self.get_object()
        with transaction.atomic():
            archive_deleted_content(
                instance=announcement,
                operator=request.user,
                delete_action=DeletedContentArchive.DeleteAction.DELETE,
            )
            log_event(
                request.user,
                ContributionEvent.EventType.ANNOUNCEMENT,
                announcement,
                {"action": "delete_announcement"},
            )
            self.perform_destroy(announcement)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def acknowledge(self, request, pk=None):
        announcement = self.get_object()
        AnnouncementRead.objects.get_or_create(
            user=request.user, announcement=announcement
        )
        return Response({"acknowledged": True})

    @action(
        detail=False, methods=["get"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def unread(self, request):
        queryset = (
            self._filter_for_audience(Announcement.objects.active(), request.user)
            .filter(show_as_popup=True)
            .exclude(read_by_users__user=request.user)
        )
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def _active_for_reader(self, request):
        return self._filter_for_audience(Announcement.objects.active(), request.user).order_by(
            "-priority", "-created_at", "-id"
        )

    def _popup_queryset(self, request, announcements):
        queryset = announcements.filter(show_as_popup=True)
        if request.user and request.user.is_authenticated:
            queryset = queryset.exclude(read_by_users__user=request.user)
        return queryset

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def reader(self, request):
        """Only fields rendered by the header, popup and optional homepage feed."""
        active = self._active_for_reader(request)
        fields = ("id", "title", "summary", "level")
        candidate = self._popup_queryset(request, active).values(*fields, "content_md", "requires_ack").first()
        banner = active.filter(show_as_banner=True).values(*fields).first()
        data = {"candidate": candidate, "banner": banner}
        if request.query_params.get("home") == "1":
            data["news"] = list(
                active.filter(show_on_home=True).values("id", "title", "level", "created_at")[:3]
            )
        # The highest unread notice can differ by person, even on the same device.
        return Response(data, headers={"Cache-Control": "private, no-store"})

    @action(detail=False, methods=["get"], permission_classes=[AllowAny], url_path="popup-candidate")
    def popup_candidate(self, request):
        announcement = self._popup_queryset(request, self._active_for_reader(request)).first()
        if not announcement:
            return Response(None)
        return Response(self.get_serializer(announcement).data)

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def banner(self, request):
        announcement = self._active_for_reader(request).filter(show_as_banner=True).first()
        if not announcement:
            return Response(None)
        return Response(self.get_serializer(announcement).data)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AllowAny],
        url_path="published-history",
    )
    def published_history(self, request):
        try:
            limit = int(request.query_params.get("limit", 30))
        except (TypeError, ValueError):
            limit = 30
        limit = min(max(limit, 1), 100)

        queryset = self._active_for_reader(request).filter(show_on_home=True)[:limit]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], permission_classes=[AdminOrSuperAdmin])
    def stats(self, request):
        now = timezone.now()
        base = Announcement.objects.all()
        response = {
            "total": base.count(),
            "published": base.filter(
                archived_at__isnull=True,
                is_published=True,
                start_at__lte=now,
            )
            .filter(Q(end_at__isnull=True) | Q(end_at__gte=now))
            .count(),
            "draft": base.filter(
                archived_at__isnull=True,
                is_published=False,
                withdrawn_at__isnull=True,
            ).count(),
            "scheduled": base.filter(
                archived_at__isnull=True,
                is_published=True,
                start_at__gt=now,
            ).count(),
            "withdrawn": base.filter(
                archived_at__isnull=True,
                withdrawn_at__isnull=False,
            ).count(),
            "archived": base.filter(archived_at__isnull=False).count(),
            "emergency": base.filter(
                archived_at__isnull=True,
                level=Announcement.Level.EMERGENCY,
            ).count(),
        }
        return Response(response)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def publish(self, request, pk=None):
        announcement = self.get_object()
        now = timezone.now()
        announcement.is_published = True
        announcement.archived_at = None
        announcement.withdrawn_at = None
        if not announcement.start_at:
            announcement.start_at = now
        announcement.save(
            update_fields=[
                "is_published",
                "archived_at",
                "withdrawn_at",
                "start_at",
                "updated_at",
            ]
        )
        self._maybe_notify_announcement(request, announcement)
        log_event(
            request.user,
            ContributionEvent.EventType.ANNOUNCEMENT,
            announcement,
            {"action": "publish_announcement"},
        )
        return Response(self.get_serializer(announcement).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def withdraw(self, request, pk=None):
        announcement = self.get_object()
        announcement.is_published = False
        announcement.withdrawn_at = timezone.now()
        announcement.save(update_fields=["is_published", "withdrawn_at", "updated_at"])
        log_event(
            request.user,
            ContributionEvent.EventType.ANNOUNCEMENT,
            announcement,
            {"action": "withdraw_announcement"},
        )
        return Response(self.get_serializer(announcement).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def archive(self, request, pk=None):
        announcement = self.get_object()
        announcement.is_published = False
        announcement.archived_at = timezone.now()
        announcement.save(update_fields=["is_published", "archived_at", "updated_at"])
        log_event(
            request.user,
            ContributionEvent.EventType.ANNOUNCEMENT,
            announcement,
            {"action": "archive_announcement"},
        )
        return Response(self.get_serializer(announcement).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="restore-archive",
    )
    def restore_archive(self, request, pk=None):
        announcement = self.get_object()
        announcement.archived_at = None
        announcement.is_published = False
        announcement.withdrawn_at = None
        announcement.save(
            update_fields=[
                "archived_at",
                "is_published",
                "withdrawn_at",
                "updated_at",
            ]
        )
        log_event(
            request.user,
            ContributionEvent.EventType.ANNOUNCEMENT,
            announcement,
            {"action": "restore_archived_announcement"},
        )
        return Response(self.get_serializer(announcement).data)


class TeamMemberViewSet(viewsets.GenericViewSet):
    serializer_class = TeamMemberSerializer
    queryset = TeamMember.objects.select_related("user").filter(is_active=True)
    pagination_class = None

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        if self.action == "mine":
            return [AuthenticatedAndNotBanned()]
        return [AdminOrSuperAdmin()]

    def list(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_queryset(), many=True)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["get", "post", "patch", "delete"],
        permission_classes=[AuthenticatedAndNotBanned],
    )
    def mine(self, request):
        if not is_manager(request.user):
            return Response(
                {"detail": "Only admins can manage team cards."},
                status=status.HTTP_403_FORBIDDEN,
            )

        member = TeamMember.objects.filter(user=request.user).first()
        active_member = member if member and member.is_active else None
        if request.method == "GET":
            return Response(
                {
                    "exists": bool(active_member),
                    "member": (
                        TeamMemberSerializer(
                            active_member, context={"request": request}
                        ).data
                        if active_member
                        else None
                    ),
                }
            )

        if request.method == "DELETE":
            if member and member.is_active:
                member.is_active = False
                member.save(update_fields=["is_active", "updated_at"])
            return Response(status=status.HTTP_204_NO_CONTENT)

        partial = request.method == "PATCH"
        serializer = TeamMemberUpsertSerializer(
            member, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        created = member is None
        payload = dict(serializer.validated_data)
        if created:
            member = TeamMember.objects.create(
                user=request.user,
                display_id=payload["display_id"],
                avatar_url=payload.get("avatar_url", ""),
                profile_url=payload["profile_url"],
                is_active=True,
            )
        else:
            for key, value in payload.items():
                setattr(member, key, value)
            member.is_active = True
            member.save(update_fields=[*payload.keys(), "is_active", "updated_at"])
        data = TeamMemberSerializer(member, context={"request": request}).data
        return Response(
            data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class ExtensionPageViewSet(viewsets.ModelViewSet):
    serializer_class = ExtensionPageSerializer
    queryset = ExtensionPage.objects.all()
    lookup_field = "slug"

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user

        if is_manager(user):
            include_disabled = self.request.query_params.get("include_disabled") == "1"
            can_access_disabled = can_access_non_public_items(
                user=user,
                action=getattr(self, "action", ""),
                explicit_include=include_disabled,
                permission_check=is_manager,
            )
            if can_access_disabled:
                return queryset
            return queryset.filter(is_enabled=True)

        if user.is_authenticated:
            return queryset.filter(is_enabled=True).exclude(
                access_level=ExtensionPage.AccessLevel.ADMIN
            )

        return queryset.filter(
            is_enabled=True, access_level=ExtensionPage.AccessLevel.PUBLIC
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        page = serializer.save()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            page,
            {"action": "create_page"},
        )
        headers = self.get_success_headers(serializer.data)
        return Response(
            serializer.data, status=status.HTTP_201_CREATED, headers=headers
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        page = self.get_object()
        serializer = self.get_serializer(page, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            page,
            {"action": "update_page"},
        )
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        page = self.get_object()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            page,
            {"action": "delete_page"},
        )
        return super().destroy(request, *args, **kwargs)


class DocumentPageSectionViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentPageSectionSerializer
    queryset = DocumentPageSection.objects.select_related("page").all()

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        include_hidden = self.request.query_params.get("include_hidden") == "1"

        can_access_hidden = can_access_non_public_items(
            user=self.request.user,
            action=getattr(self, "action", ""),
            explicit_include=include_hidden,
            permission_check=is_manager,
        )
        if not can_access_hidden:
            queryset = queryset.filter(is_visible=True, page__is_enabled=True)
            user = self.request.user
            if not is_manager(user):
                if user.is_authenticated:
                    queryset = queryset.exclude(
                        page__access_level=ExtensionPage.AccessLevel.ADMIN
                    )
                else:
                    queryset = queryset.filter(
                        page__access_level=ExtensionPage.AccessLevel.PUBLIC
                    )

        return queryset.order_by("display_order", "id")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            save_kwargs = {}
            if request.data.get("display_order", None) in {"", None}:
                save_kwargs["display_order"] = get_next_order_value(
                    DocumentPageSection.objects.all(),
                    "display_order",
                )
            section = serializer.save(**save_kwargs)
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                section,
                {"action": "create_document_page_section"},
            )
            return Response(
                self.get_serializer(section).data, status=status.HTTP_201_CREATED
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop("partial", False)
            section = self.get_object()
            serializer = self.get_serializer(
                section, data=request.data, partial=partial
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                section,
                {"action": "update_document_page_section"},
            )
            return Response(serializer.data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def destroy(self, request, *args, **kwargs):
        try:
            section = self.get_object()
            related_page = section.page
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                section,
                {"action": "delete_document_page_section"},
            )
            response = super().destroy(request, *args, **kwargs)
            if (
                related_page
                and not DocumentPageSection.objects.filter(page=related_page).exists()
                and not CompetitionZoneSection.objects.filter(page=related_page).exists()
            ):
                related_page.delete()
            return response
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="move",
    )
    def move(self, request, pk=None):
        section = self.get_object()
        direction = parse_move_direction(request)
        if not direction:
            return Response(
                {"detail": "direction must be up or down."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        moved = move_ordered_instance(
            instance=section,
            queryset=DocumentPageSection.objects.all(),
            order_field="display_order",
            direction=direction,
        )
        if not moved:
            return Response(
                {"detail": "Section is already at the edge."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        section.refresh_from_db()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            section,
            {"action": f"move_document_page_section_{direction}"},
        )
        return Response(self.get_serializer(section).data)


class CompetitionZoneSectionViewSet(viewsets.ModelViewSet):
    serializer_class = CompetitionZoneSectionSerializer
    queryset = CompetitionZoneSection.objects.select_related("page").all()

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        if not is_qa_module_enabled():
            queryset = queryset.exclude(
                target_type=CompetitionZoneSection.TargetType.BUILTIN,
                builtin_view=CompetitionZoneSection.BuiltinView.QA,
            )
        include_hidden = self.request.query_params.get("include_hidden") == "1"

        can_access_hidden = can_access_non_public_items(
            user=self.request.user,
            action=getattr(self, "action", ""),
            explicit_include=include_hidden,
            permission_check=is_manager,
        )
        if not can_access_hidden:
            queryset = queryset.filter(is_visible=True)

        target_type = self.request.query_params.get("target_type")
        if target_type in dict(CompetitionZoneSection.TargetType.choices):
            queryset = queryset.filter(target_type=target_type)

        builtin_view = self.request.query_params.get("builtin_view")
        if builtin_view in dict(CompetitionZoneSection.BuiltinView.choices):
            queryset = queryset.filter(builtin_view=builtin_view)

        return queryset.order_by("display_order", "id")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            save_kwargs = {}
            if request.data.get("display_order", None) in {"", None}:
                save_kwargs["display_order"] = get_next_order_value(
                    CompetitionZoneSection.objects.all(),
                    "display_order",
                )
            section = serializer.save(**save_kwargs)
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                section,
                {"action": "create_competition_zone_section"},
            )
            return Response(
                self.get_serializer(section).data, status=status.HTTP_201_CREATED
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop("partial", False)
            section = self.get_object()
            serializer = self.get_serializer(
                section, data=request.data, partial=partial
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                section,
                {"action": "update_competition_zone_section"},
            )
            return Response(serializer.data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def destroy(self, request, *args, **kwargs):
        try:
            section = self.get_object()
            related_page = section.page
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                section,
                {"action": "delete_competition_zone_section"},
            )
            response = super().destroy(request, *args, **kwargs)
            if (
                related_page
                and not CompetitionZoneSection.objects.filter(
                    page=related_page
                ).exists()
            ):
                related_page.delete()
            return response
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="move",
    )
    def move(self, request, pk=None):
        section = self.get_object()
        direction = parse_move_direction(request)
        if not direction:
            return Response(
                {"detail": "direction must be up or down."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        moved = move_ordered_instance(
            instance=section,
            queryset=CompetitionZoneSection.objects.all(),
            order_field="display_order",
            direction=direction,
        )
        if not moved:
            return Response(
                {"detail": "Section is already at the edge."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        section.refresh_from_db()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            section,
            {"action": f"move_competition_zone_section_{direction}"},
        )
        return Response(self.get_serializer(section).data)


class SchoolSurveySchoolViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = SchoolSurveySchoolSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action == "create":
            return [AdminOrSuperAdmin()]
        return [AllowAny()]

    def perform_create(self, serializer):
        name = serializer.validated_data.get("name")
        defaults = {
            "abbreviation": serializer.validated_data.get("abbreviation", ""),
            "province": serializer.validated_data.get("province", ""),
            "city": serializer.validated_data.get("city", ""),
            "school_type": serializer.validated_data.get(
                "school_type", SchoolSurveySchool.SchoolType.UNIVERSITY
            ),
            "logo_url": serializer.validated_data.get("logo_url", ""),
            "display_order": serializer.validated_data.get("display_order", 9000),
            "is_active": True,
        }
        school, _created = SchoolSurveySchool.objects.update_or_create(
            name=name,
            defaults=defaults,
        )
        serializer.instance = school

    def get_queryset(self):
        queryset = (
            SchoolSurveySchool.objects.filter(is_active=True)
            .annotate(
                submissions_count=Count(
                    "submissions",
                    filter=Q(submissions__status=SchoolSurveySubmission.Status.SUBMITTED),
                ),
                latest_submitted_at=Max(
                    "submissions__submitted_at",
                    filter=Q(submissions__status=SchoolSurveySubmission.Status.SUBMITTED),
                ),
            )
            .order_by("-submissions_count", "abbreviation", "name", "id")
        )
        query = str(self.request.query_params.get("search", "") or "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(abbreviation__icontains=query)
                | Q(province__icontains=query)
                | Q(city__icontains=query)
            )
        return queryset


class SchoolSurveySubmissionViewSet(viewsets.ModelViewSet):
    serializer_class = SchoolSurveySubmissionSerializer
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
        "my_draft": [SurveyOpenRateThrottle],
        "save_draft": [SurveyAutosaveRateThrottle],
        "submit": [ContentUpdateRateThrottle],
    }

    def get_throttles(self):
        throttle_classes = self.throttle_action_classes.get(
            getattr(self, "action", ""),
            self.throttle_classes,
        )
        return [throttle() for throttle in throttle_classes]

    def _captcha_target_for_submission(self, form_data, school=None):
        payload = dict(form_data) if isinstance(form_data, dict) else {}
        if school is not None and not str(payload.get("school_name") or "").strip():
            payload["school_name"] = getattr(school, "name", "") or ""
        return extract_school_survey_target(payload)

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [IsAuthenticated()]
        return [AuthenticatedAndNotBanned()]

    def get_queryset(self):
        user = self.request.user
        queryset = SchoolSurveySubmission.objects.select_related("school", "author")
        own_draft_actions = {"retrieve", "update", "partial_update", "destroy", "submit", "save_draft"}
        if not is_manager(user):
            allowed_rows = Q(status=SchoolSurveySubmission.Status.SUBMITTED)
            if self.action in own_draft_actions:
                allowed_rows |= Q(author=user, status=SchoolSurveySubmission.Status.DRAFT)
            queryset = queryset.filter(allowed_rows)

        school_id = self.request.query_params.get("school")
        if school_id:
            queryset = queryset.filter(school_id=school_id)

        status_value = self.request.query_params.get("status")
        if status_value in dict(SchoolSurveySubmission.Status.choices):
            queryset = queryset.filter(status=status_value)
        elif not is_manager(user) and self.action not in own_draft_actions:
            queryset = queryset.filter(status=SchoolSurveySubmission.Status.SUBMITTED)

        mine = self.request.query_params.get("mine") == "1"
        if mine:
            queryset = queryset.filter(author=user)

        return queryset.order_by("-submitted_at", "-updated_at", "-id")

    def perform_create(self, serializer):
        next_status = serializer.validated_data.get(
            "status", SchoolSurveySubmission.Status.DRAFT
        )
        if next_status == SchoolSurveySubmission.Status.SUBMITTED:
            request_data = self.request.data if hasattr(self.request, "data") else {}
            CaptchaService().verify_or_raise(
                request=self.request,
                captcha=extract_captcha_payload(request_data),
                scene="school_survey_submit",
                target=self._captcha_target_for_submission(
                    serializer.validated_data.get("form_data", {}),
                    serializer.validated_data.get("school"),
                ),
            )
        save_kwargs = {"author": self.request.user}
        if next_status == SchoolSurveySubmission.Status.SUBMITTED:
            save_kwargs["submitted_at"] = timezone.now()
        serializer.save(**save_kwargs)

    def create(self, request, *args, **kwargs):
        try:
            return super().create(request, *args, **kwargs)
        except IntegrityError:
            return Response(
                {"detail": "A reusable draft already exists for this school."},
                status=status.HTTP_409_CONFLICT,
            )

    def perform_update(self, serializer):
        instance = self.get_object()
        user = self.request.user
        if not (is_manager(user) or instance.author_id == user.id):
            raise PermissionDenied("Only the author or admins can edit this survey.")
        if instance.status != SchoolSurveySubmission.Status.DRAFT and not is_manager(user):
            raise PermissionDenied("Submitted surveys cannot be edited.")

        next_status = serializer.validated_data.get("status", instance.status)
        if (
            instance.status != SchoolSurveySubmission.Status.SUBMITTED
            and next_status == SchoolSurveySubmission.Status.SUBMITTED
        ):
            request_data = self.request.data if hasattr(self.request, "data") else {}
            form_data = serializer.validated_data.get(
                "form_data",
                getattr(instance, "form_data", {}) or {},
            )
            CaptchaService().verify_or_raise(
                request=self.request,
                captcha=extract_captcha_payload(request_data),
                scene="school_survey_submit",
                target=self._captcha_target_for_submission(form_data, instance.school),
            )
        save_kwargs = {}
        if (
            next_status == SchoolSurveySubmission.Status.SUBMITTED
            and instance.submitted_at is None
        ):
            save_kwargs["submitted_at"] = timezone.now()
        serializer.save(**save_kwargs)

    @action(
        detail=False,
        methods=["get", "post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="my-draft",
    )
    def my_draft(self, request):
        school_id = request.query_params.get("school") or request.data.get("school")
        if not school_id:
            return Response(
                {"detail": "school is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        school = SchoolSurveySchool.objects.filter(
            pk=school_id,
            is_active=True,
        ).first()
        if not school:
            raise NotFound("School not found.")

        try:
            with transaction.atomic():
                draft, created = SchoolSurveySubmission.objects.get_or_create(
                    school=school,
                    author=request.user,
                    status=SchoolSurveySubmission.Status.DRAFT,
                    defaults={"form_data": {}},
                )
        except IntegrityError:
            draft = SchoolSurveySubmission.objects.get(
                school=school,
                author=request.user,
                status=SchoolSurveySubmission.Status.DRAFT,
            )
            created = False

        serializer = self.get_serializer(draft)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="save-draft")
    def save_draft(self, request, pk=None):
        """Only autosave the caller's current draft. Submission still requires its own checks."""
        instance = self.get_object()
        if instance.author_id != request.user.pk:
            raise PermissionDenied("只能保存自己的草稿。")
        if not isinstance(request.data, dict) or not isinstance(request.data.get("form_data"), dict):
            return Response({"detail": "草稿内容格式不正确。"}, status=status.HTTP_400_BAD_REQUEST)
        incoming = self.get_serializer(
            instance, data={"form_data": request.data["form_data"]}, partial=True,
        )
        incoming.is_valid(raise_exception=True)
        try:
            version = parse_datetime(str(request.data.get("updated_at") or ""))
        except (ValueError, OverflowError):
            version = None
        if version is None or timezone.is_naive(version):
            return Response({"detail": "缺少有效的草稿版本。"}, status=status.HTTP_400_BAD_REQUEST)
        instance.form_data = incoming.validated_data["form_data"]
        instance.updated_at = timezone.now()
        saved = SchoolSurveySubmission.objects.filter(
            pk=instance.pk, author=request.user, updated_at=version,
            status=SchoolSurveySubmission.Status.DRAFT,
        ).update(form_data=instance.form_data, updated_at=instance.updated_at)
        if not saved:
            return Response(
                {"detail": "这份草稿已在其他页面更新或提交。请先复制本页修改，再重新打开问卷。"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(self.get_serializer(instance).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="submit",
    )
    def submit(self, request, pk=None):
        instance = self.get_object()
        user = request.user
        if not (is_manager(user) or instance.author_id == user.id):
            raise PermissionDenied("Only the author or admins can submit this survey.")
        if instance.status != SchoolSurveySubmission.Status.DRAFT and not is_manager(user):
            raise PermissionDenied("Only draft surveys can be submitted.")

        incoming_form_data = request.data.get("form_data", {}) if isinstance(request.data, dict) else {}
        if not isinstance(incoming_form_data, dict):
            incoming_form_data = {}
        CaptchaService().verify_or_raise(
            request=request,
            captcha=extract_captcha_payload(request.data),
            scene="school_survey_submit",
            target=self._captcha_target_for_submission(
                incoming_form_data or instance.form_data,
                instance.school,
            ),
        )

        if isinstance(request.data, dict) and "form_data" in request.data:
            serializer = self.get_serializer(
                instance,
                data={"form_data": request.data.get("form_data", {})},
                partial=True,
            )
            serializer.is_valid(raise_exception=True)
            instance.form_data = serializer.validated_data["form_data"]

        # An autosave or another tab may have changed the draft while captcha was open.
        raw_version = request.data.get("updated_at") if isinstance(request.data, dict) else None
        try:
            version = parse_datetime(str(raw_version)) if raw_version else instance.updated_at
        except (ValueError, OverflowError):
            version = None
        submitted_at = timezone.now()
        saved = (
            version == instance.updated_at
            and SchoolSurveySubmission.objects.filter(
                pk=instance.pk, author_id=instance.author_id, status=instance.status,
                updated_at=instance.updated_at,
            ).update(
                form_data=instance.form_data, status=SchoolSurveySubmission.Status.SUBMITTED,
                submitted_at=instance.submitted_at or submitted_at, updated_at=submitted_at,
                draft_identity=None,
            )
        )
        if not saved:
            return Response(
                {"detail": "问卷已更新，请先复制修改内容，再重新打开问卷。"},
                status=status.HTTP_409_CONFLICT,
            )
        instance.refresh_from_db()
        return Response(self.get_serializer(instance).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if not (is_manager(request.user) or instance.author_id == request.user.id):
            raise PermissionDenied("Only the author or admins can delete this survey.")
        CaptchaService().verify_or_raise(
            request=request,
            captcha=extract_captcha_payload(request.data),
            scene="school_survey_delete",
            target=captcha_target("school_survey", f"{instance.school_id}:{instance.id}"),
        )
        return super().destroy(request, *args, **kwargs)


class HeaderNavigationItemViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = HeaderNavigationItemSerializer
    queryset = HeaderNavigationItem.objects.all()

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        if not is_qa_module_enabled():
            queryset = queryset.exclude(key=HeaderNavigationItem.NavKey.QUESTIONS)
        include_hidden = self.request.query_params.get("include_hidden") == "1"
        can_access_hidden = can_access_non_public_items(
            user=self.request.user,
            action=getattr(self, "action", ""),
            explicit_include=include_hidden,
            permission_check=is_manager,
        )
        if not can_access_hidden:
            queryset = queryset.filter(is_visible=True)
        return queryset.order_by("display_order", "id")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop("partial", False)
            item = self.get_object()
            serializer = self.get_serializer(item, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                item,
                {"action": "update_header_navigation_item"},
            )
            return Response(serializer.data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="move",
    )
    def move(self, request, pk=None):
        item = self.get_object()
        direction = parse_move_direction(request)
        if not direction:
            return Response(
                {"detail": "direction must be up or down."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        moved = move_ordered_instance(
            instance=item,
            queryset=HeaderNavigationItem.objects.all(),
            order_field="display_order",
            direction=direction,
        )
        if not moved:
            return Response(
                {"detail": "Header item is already at the edge."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        item.refresh_from_db()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            item,
            {"action": f"move_header_navigation_item_{direction}"},
        )
        return Response(self.get_serializer(item).data)


class AIModerationConfigViewSet(viewsets.ModelViewSet):
    serializer_class = AIModerationConfigSerializer
    queryset = AIModerationConfig.objects.select_related("created_by", "updated_by").all()

    def get_permissions(self):
        if self.action in {"create", "destroy", "test_connection"}:
            return [SuperAdminOnly()]
        return [AdminOrSuperAdmin()]

    def list(self, request, *args, **kwargs):
        config = AIModerationConfig.get_solo()
        serializer = self.get_serializer([config], many=True)
        return Response(serializer.data)

    def perform_create(self, serializer):
        config = serializer.save(created_by=self.request.user, updated_by=self.request.user)
        log_event(
            self.request.user,
            ContributionEvent.EventType.ADMIN,
            config,
            {"action": "create_ai_moderation_config"},
        )

    def perform_update(self, serializer):
        config = serializer.save(updated_by=self.request.user)
        log_event(
            self.request.user,
            ContributionEvent.EventType.ADMIN,
            config,
            {"action": "update_ai_moderation_config"},
        )

    def perform_destroy(self, instance):
        log_event(
            self.request.user,
            ContributionEvent.EventType.ADMIN,
            instance,
            {"action": "delete_ai_moderation_config"},
        )
        instance.delete()

    @action(detail=False, methods=["get", "patch"], url_path="current")
    def current(self, request):
        config = AIModerationConfig.get_solo()
        if request.method.lower() == "patch":
            serializer = self.get_serializer(config, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return Response(serializer.data)
        serializer = self.get_serializer(config)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[SuperAdminOnly],
        url_path="test-connection",
    )
    def test_connection(self, request):
        config = AIModerationConfig.get_solo()
        if not config.has_api_key:
            return Response(
                {"detail": "AI moderation API key is not configured."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        messages = [
            {"role": "system", "content": "你是内容审核器。请只输出 JSON。"},
            {
                "role": "user",
                "content": (
                    '{"risk_level":"safe","suggested_action":"approve",'
                    '"categories":[],"summary":"连接测试","user_notice":""}'
                ),
            },
        ]
        started_at = timezone.now()
        try:
            payload = invoke_ai_moderation_completion(config=config, messages=messages)
        except AIModerationProviderError as exc:
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                config,
                {
                    "action": "test_ai_moderation_config",
                    "success": False,
                    "status_code": exc.status_code,
                },
            )
            return Response({"detail": exc.public_detail}, status=exc.status_code)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            config,
            {
                "action": "test_ai_moderation_config",
                "success": True,
                "response_ms": int((timezone.now() - started_at).total_seconds() * 1000),
            },
        )
        return Response(
            {
                "detail": "Connection succeeded.",
                "model": payload.get("model") or config.model_name,
            }
        )

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="stats",
    )
    def stats(self, request):
        now = timezone.now()
        day_start = now - timedelta(hours=24)
        week_start = now - timedelta(days=7)
        queryset = AIModerationRecord.objects.all()
        if not is_qa_module_enabled():
            queryset = queryset.exclude(
                target_type__in={
                    AIModerationRecord.TargetType.QUESTION,
                    AIModerationRecord.TargetType.ANSWER,
                }
            )
        last_24h = queryset.filter(created_at__gte=day_start)
        last_7d = queryset.filter(created_at__gte=week_start)
        by_type = list(
            last_7d.values("target_type").annotate(total=Count("id")).order_by("target_type")
        )
        by_decision = list(
            last_7d.values("decision").annotate(total=Count("id")).order_by("decision")
        )
        return Response(
            {
                "last_24h": {
                    "total": last_24h.count(),
                    "approved": last_24h.filter(decision=AIModerationRecord.Decision.APPROVE).count(),
                    "rejected": last_24h.filter(decision=AIModerationRecord.Decision.REJECT).count(),
                    "manual": last_24h.filter(decision=AIModerationRecord.Decision.MANUAL).count(),
                    "errors": last_24h.filter(decision=AIModerationRecord.Decision.ERROR).count(),
                    "tokens": int(last_24h.aggregate(total=Sum("total_tokens")).get("total") or 0),
                },
                "last_7d": {
                    "total": last_7d.count(),
                    "approved": last_7d.filter(decision=AIModerationRecord.Decision.APPROVE).count(),
                    "rejected": last_7d.filter(decision=AIModerationRecord.Decision.REJECT).count(),
                    "manual": last_7d.filter(decision=AIModerationRecord.Decision.MANUAL).count(),
                    "errors": last_7d.filter(decision=AIModerationRecord.Decision.ERROR).count(),
                    "tokens": int(last_7d.aggregate(total=Sum("total_tokens")).get("total") or 0),
                },
                "by_type": by_type,
                "by_decision": by_decision,
            }
        )


class AIModerationRecordViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AIModerationRecordSerializer
    queryset = AIModerationRecord.objects.select_related("config", "author").all()
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        if not is_qa_module_enabled():
            queryset = queryset.exclude(
                target_type__in={
                    AIModerationRecord.TargetType.QUESTION,
                    AIModerationRecord.TargetType.ANSWER,
                }
            )
        target_type = self.request.query_params.get("target_type")
        if target_type in dict(AIModerationRecord.TargetType.choices):
            queryset = queryset.filter(target_type=target_type)
        decision = self.request.query_params.get("decision")
        if decision in dict(AIModerationRecord.Decision.choices):
            queryset = queryset.filter(decision=decision)
        risk_level = self.request.query_params.get("risk_level")
        if risk_level in dict(AIModerationRecord.RiskLevel.choices):
            queryset = queryset.filter(risk_level=risk_level)
        status_filter = self.request.query_params.get("status")
        if status_filter in dict(AIModerationRecord.Status.choices):
            queryset = queryset.filter(status=status_filter)
        author = self.request.query_params.get("author")
        if author:
            author = author.strip()
            if author.isdigit():
                queryset = queryset.filter(author_id=int(author))
            else:
                queryset = queryset.filter(author__username__icontains=author)
        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(summary__icontains=token)
                | Q(user_notice__icontains=token)
                | Q(error_message__icontains=token)
            )
        return queryset.order_by("-created_at", "-id")


class AssistantProviderConfigViewSet(viewsets.ModelViewSet):
    serializer_class = AssistantProviderConfigSerializer
    queryset = AssistantProviderConfig.objects.select_related(
        "created_by", "updated_by"
    ).all()

    def get_permissions(self):
        if self.action in {"list", "retrieve", "stats"}:
            return [AdminOrSuperAdmin()]
        return [SuperAdminOnly()]

    def perform_create(self, serializer):
        config = serializer.save(
            created_by=self.request.user, updated_by=self.request.user
        )
        log_event(
            self.request.user,
            ContributionEvent.EventType.ADMIN,
            config,
            {"action": "create_assistant_provider_config"},
        )

    def perform_update(self, serializer):
        config = serializer.save(updated_by=self.request.user)
        log_event(
            self.request.user,
            ContributionEvent.EventType.ADMIN,
            config,
            {"action": "update_assistant_provider_config"},
        )

    def perform_destroy(self, instance):
        log_event(
            self.request.user,
            ContributionEvent.EventType.ADMIN,
            instance,
            {"action": "delete_assistant_provider_config"},
        )
        was_default = instance.is_default
        instance.delete()
        if was_default:
            replacement = (
                AssistantProviderConfig.objects.filter(is_enabled=True)
                .order_by("id")
                .first()
            )
            if replacement:
                replacement.is_default = True
                replacement.save(
                    update_fields=["is_default", "is_enabled", "updated_at"]
                )

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[SuperAdminOnly],
        url_path="set-default",
    )
    def set_default(self, request, pk=None):
        config = self.get_object()
        config.is_default = True
        config.is_enabled = True
        config.updated_by = request.user
        config.save(
            update_fields=["is_default", "is_enabled", "updated_by", "updated_at"]
        )
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            config,
            {"action": "set_default_assistant_provider_config"},
        )
        return Response(self.get_serializer(config).data)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[SuperAdminOnly],
        url_path="test-connection",
    )
    def test_connection(self, request, pk=None):
        config = self.get_object()
        test_started_at = timezone.now()
        try:
            response = invoke_assistant_completion(
                config=config,
                message="请仅回复：连接成功",
                history=[],
                sources=[
                    {
                        "title": "连接测试",
                        "url": "/manage/assistant",
                        "excerpt": "这是一条站内 AI 助手连接测试消息。请仅回复“连接成功”。",
                    }
                ],
            )
            config.last_tested_at = timezone.now()
            config.last_test_success = True
            config.last_test_message = (response.get("content") or "连接成功")[:255]
            config.updated_by = request.user
            config.save(
                update_fields=[
                    "last_tested_at",
                    "last_test_success",
                    "last_test_message",
                    "updated_by",
                    "updated_at",
                ]
            )
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                config,
                {
                    "action": "test_assistant_provider_config",
                    "success": True,
                    "response_ms": int(
                        (timezone.now() - test_started_at).total_seconds() * 1000
                    ),
                },
            )
            return Response(
                {
                    "detail": "Connection succeeded.",
                    "response_preview": config.last_test_message,
                    "model": response.get("model") or config.model_name,
                }
            )
        except AssistantProviderError as exc:
            config.last_tested_at = timezone.now()
            config.last_test_success = False
            config.last_test_message = exc.public_detail[:255]
            config.updated_by = request.user
            config.save(
                update_fields=[
                    "last_tested_at",
                    "last_test_success",
                    "last_test_message",
                    "updated_by",
                    "updated_at",
                ]
            )
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                config,
                {
                    "action": "test_assistant_provider_config",
                    "success": False,
                    "status_code": exc.status_code,
                },
            )
            return Response({"detail": exc.public_detail}, status=exc.status_code)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="stats",
    )
    def stats(self, request):
        now = timezone.now()
        day_start = now - timedelta(hours=24)
        week_start = now - timedelta(days=7)
        configs = list(self.get_queryset())
        totals = {
            "last_24h_requests": 0,
            "last_24h_success": 0,
            "last_24h_tokens": 0,
            "last_7d_requests": 0,
            "last_7d_tokens": 0,
        }
        per_config = []
        for config in configs:
            last_24h = config.interaction_logs.filter(created_at__gte=day_start)
            last_7d = config.interaction_logs.filter(created_at__gte=week_start)
            last_24h_requests = last_24h.count()
            last_24h_success = last_24h.filter(success=True).count()
            last_24h_tokens = int(
                last_24h.aggregate(total=Sum("total_tokens")).get("total") or 0
            )
            last_7d_requests = last_7d.count()
            last_7d_tokens = int(
                last_7d.aggregate(total=Sum("total_tokens")).get("total") or 0
            )
            totals["last_24h_requests"] += last_24h_requests
            totals["last_24h_success"] += last_24h_success
            totals["last_24h_tokens"] += last_24h_tokens
            totals["last_7d_requests"] += last_7d_requests
            totals["last_7d_tokens"] += last_7d_tokens
            per_config.append(
                {
                    "id": config.id,
                    "label": config.label,
                    "assistant_name": config.assistant_name,
                    "provider": config.provider,
                    "model_name": config.model_name,
                    "is_enabled": config.is_enabled,
                    "is_default": config.is_default,
                    "last_24h_requests": last_24h_requests,
                    "last_24h_success": last_24h_success,
                    "last_24h_tokens": last_24h_tokens,
                    "last_7d_requests": last_7d_requests,
                    "last_7d_tokens": last_7d_tokens,
                }
            )
        return Response(
            {
                "totals": totals,
                "per_config": per_config,
            }
        )


class AssistantPublicConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        payload = get_public_assistant_payload(get_active_assistant_config())
        serializer = AssistantPublicConfigSerializer(payload)
        return Response(serializer.data)


class AssistantChatView(APIView):
    permission_classes = [AllowAny]

    def get_throttles(self):
        if self.request.user and self.request.user.is_authenticated:
            return [AssistantUserRateThrottle()]
        return [AssistantAnonRateThrottle()]

    def post(self, request):
        raw_session_id = (
            str(request.data.get("session_id") or "").strip()[:64]
            if hasattr(request.data, "get")
            else ""
        )
        data = verified_business_data(
            request,
            scene="assistant_chat",
            target=captcha_target("assistant_session", raw_session_id)
            if raw_session_id
            else None,
        )
        serializer = AssistantChatRequestSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        message = serializer.validated_data["message"]
        history = serializer.validated_data.get("history") or []
        session_id = serializer.validated_data.get("session_id", "")
        current_path = serializer.validated_data.get("current_path", "")
        current_title = serializer.validated_data.get("current_title", "")
        config = get_active_assistant_config()
        if not config or not config.show_launcher:
            create_interaction_log(
                request=request,
                config=config,
                success=False,
                prompt_chars=len(message),
                session_id=session_id,
                error_message="assistant disabled",
            )
            return Response(
                {"detail": "AI assistant is currently unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        started_at = timezone.now()
        reservation = None
        sources = []
        try:
            reservation = reserve_daily_budget(config, estimated_tokens=0)
            special = build_training_digest(message) or build_recent_competition_digest(message, current_path=current_path)
            if not special:
                special = build_competition_format_digest(
                    message,
                    current_path=current_path,
                    current_title=current_title,
                )
            if not special:
                special = build_original_problem_site_digest(
                    message,
                    current_path=current_path,
                    current_title=current_title,
                )
            if not special:
                special = build_trick_digest(
                    message,
                    current_path=current_path,
                    current_title=current_title,
                )
            if special:
                answer = strip_assistant_self_reference(
                    special["answer"],
                    assistant_name=config.assistant_name,
                )
                sources = special["sources"]
                usage = special["usage"]
                reconcile_daily_budget(reservation, actual_tokens=0)
                reservation = None
                create_interaction_log(
                    request=request,
                    config=config,
                    success=True,
                    prompt_chars=len(message),
                    response_chars=len(answer),
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    total_tokens=usage.get("total_tokens", 0),
                    source_count=len(sources),
                    response_ms=int(
                        (timezone.now() - started_at).total_seconds() * 1000
                    ),
                    session_id=session_id,
                )
                return Response(
                    {
                        "assistant_name": config.assistant_name,
                        "answer": answer,
                        "sources": sources,
                        "model": special["model"],
                        "usage": usage,
                    }
                )

            sources = search_public_corpus(
                message,
                limit=4,
                current_path=current_path,
                current_title=current_title,
            )
            if not sources:
                answer = "站内还没有足够资料。请补充题名、算法关键词或比赛的年份和赛站，我可以再帮你找。"
                reconcile_daily_budget(reservation, actual_tokens=0)
                reservation = None
                create_interaction_log(
                    request=request,
                    config=config,
                    success=True,
                    prompt_chars=len(message),
                    response_chars=len(answer),
                    source_count=0,
                    response_ms=int(
                        (timezone.now() - started_at).total_seconds() * 1000
                    ),
                    session_id=session_id,
                )
                return Response(
                    {
                        "assistant_name": config.assistant_name,
                        "answer": answer,
                        "sources": [],
                        "model": config.model_name,
                        "usage": {
                            "prompt_tokens": 0,
                            "completion_tokens": 0,
                            "total_tokens": 0,
                        },
                    }
                )

            estimated_tokens = (
                int(config.max_output_tokens or 0)
                + len(config.system_prompt or "")
                + len(message)
                + sum(len(str(item.get("content") or "")) for item in history)
                + sum(len(str(item.get("excerpt") or "")) for item in sources)
                + 4096
            )
            reservation = expand_daily_budget_reservation(
                config,
                reservation,
                estimated_tokens=estimated_tokens,
            )
            result = invoke_assistant_completion(
                config=config,
                message=message,
                history=history,
                sources=sources,
            )
            raw_answer = (
                result.get("content") or ""
            ).strip() or "站内当前没有足够信息回答这个问题。"
            raw_answer = strip_assistant_self_reference(
                raw_answer, assistant_name=config.assistant_name
            )
            answer = raw_answer
            usage = result.get("usage") or {}
            reconcile_daily_budget(
                reservation,
                actual_tokens=usage.get("total_tokens", 0),
            )
            reservation = None
            create_interaction_log(
                request=request,
                config=config,
                success=True,
                prompt_chars=len(message),
                response_chars=len(answer),
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                total_tokens=usage.get("total_tokens", 0),
                source_count=len(sources),
                response_ms=int((timezone.now() - started_at).total_seconds() * 1000),
                session_id=session_id,
            )
            return Response(
                {
                    "assistant_name": config.assistant_name,
                    "answer": answer,
                    "sources": [
                        {
                            "source_type": item["source_type"],
                            "source_id": item["source_id"],
                            "title": item["title"],
                            "url": item["url"],
                            "excerpt": item["excerpt"],
                        }
                        for item in sources
                    ],
                    "model": result.get("model") or config.model_name,
                    "usage": usage,
                }
            )
        except AssistantProviderError as exc:
            if not exc.preserve_token_reservation:
                reconcile_daily_budget(reservation, actual_tokens=0)
            create_interaction_log(
                request=request,
                config=config,
                success=False,
                prompt_chars=len(message),
                source_count=len(sources),
                response_ms=int((timezone.now() - started_at).total_seconds() * 1000),
                session_id=session_id,
                error_message=exc.public_detail,
            )
            api_logger.warning(
                "Assistant chat failed status=%s upstream_status=%s detail=%s",
                exc.status_code,
                exc.upstream_status_code,
                exc.public_detail,
            )
            payload = {"detail": exc.public_detail}
            if sources:
                payload["sources"] = [
                    {"title": item["title"], "url": item["url"]}
                    for item in sources
                ]
            return Response(payload, status=exc.status_code)


class FriendlyLinkViewSet(viewsets.ModelViewSet):
    serializer_class = FriendlyLinkSerializer
    queryset = FriendlyLink.objects.select_related("created_by").all()

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def get_queryset(self):
        queryset = super().get_queryset()
        if is_manager(self.request.user):
            include_disabled = self.request.query_params.get("include_disabled") == "1"
            can_access_disabled = can_access_non_public_items(
                user=self.request.user,
                action=getattr(self, "action", ""),
                explicit_include=include_disabled,
                permission_check=is_manager,
            )
            if can_access_disabled:
                return queryset
            return queryset.filter(is_enabled=True)
        return queryset.filter(is_enabled=True)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link = serializer.save(created_by=request.user)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            link,
            {"action": "create_friendly_link"},
        )
        return Response(self.get_serializer(link).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        link = self.get_object()
        serializer = self.get_serializer(link, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            link,
            {"action": "update_friendly_link"},
        )
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        link = self.get_object()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            link,
            {"action": "delete_friendly_link"},
        )
        return super().destroy(request, *args, **kwargs)


class CompetitionNoticeViewSet(ReviewNoteActionMixin, viewsets.ModelViewSet):
    serializer_class = CompetitionNoticeSerializer
    pagination_class = CatalogPagination
    queryset = CompetitionNotice.objects.select_related(
        "created_by", "updated_by", "reviewer", "revision_of"
    ).all()

    def get_permissions(self):
        if self.action in {"list", "retrieve", "taxonomy"}:
            return [AllowAny()]
        if self.action in {"approve", "reject", "append_review_note"}:
            return [AdminOrSuperAdmin()]
        return [AuthenticatedAndNotBanned()]

    def _ensure_editor(self, request):
        if request.user.is_banned:
            return Response(
                {"detail": "Banned users cannot edit competition content."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not can_manage_competition(request.user):
            return Response(
                {"detail": "Only school/admin users can edit competition notices."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return None

    def get_serializer_class(self):
        if self.action == "list" and self.request.query_params.get("view") == "outline":
            return CompetitionNoticeOutlineSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.get_serializer_class() is CompetitionNoticeOutlineSerializer:
            queryset = queryset.select_related(None).select_related("created_by").defer("content_md", "review_note")
        user = self.request.user
        include_hidden = self.request.query_params.get("include_hidden") == "1"
        include_revisions = (
            self.request.query_params.get("include_revisions") == "1"
            or self.action in {"approve", "reject", "append_review_note"}
        )
        if not include_revisions:
            queryset = queryset.filter(revision_of__isnull=True)
        can_access_hidden = can_access_non_public_items(
            user=user,
            action=getattr(self, "action", ""),
            explicit_include=include_hidden,
            permission_check=can_manage_competition,
        )
        if self.action in {"approve", "reject", "append_review_note"} and can_manage_competition(user):
            can_access_hidden = True
        if not can_access_hidden:
            queryset = public_competition_notices(queryset)

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(CompetitionNotice.Status.choices):
            if can_manage_competition(user):
                queryset = queryset.filter(status=status_filter)
            elif status_filter != CompetitionNotice.Status.APPROVED:
                queryset = queryset.none()

        series = self.request.query_params.get("series")
        if series in dict(CompetitionNotice.Series.choices):
            queryset = queryset.filter(series=series)

        year = self.request.query_params.get("year")
        if isinstance(year, str) and year.strip():
            try:
                queryset = queryset.filter(year=int(year))
            except (TypeError, ValueError):
                queryset = queryset.none()

        stage = self.request.query_params.get("stage")
        if stage in dict(CompetitionNotice.Stage.choices):
            queryset = queryset.filter(stage=stage)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(title__icontains=token) | Q(content_md__icontains=token)
            )

        order = self.request.query_params.get("order")
        if order == "oldest":
            return queryset.order_by("published_at", "id")
        return queryset.order_by("-published_at", "-updated_at", "-id")

    def create(self, request, *args, **kwargs):
        try:
            if request.user.is_banned:
                return Response(
                    {"detail": "Banned users cannot edit competition content."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            can_publish_directly = can_manage_competition(request.user)
            save_kwargs = {
                "created_by": request.user,
                "updated_by": request.user,
            }
            if can_publish_directly:
                save_kwargs.update(
                    {
                        "status": CompetitionNotice.Status.APPROVED,
                        "reviewer": request.user,
                        "review_note": "manager_direct_publish",
                        "reviewed_at": timezone.now(),
                    }
                )
            else:
                save_kwargs.update(
                    {
                        "status": CompetitionNotice.Status.PENDING,
                        "is_visible": False,
                        "reviewer": None,
                        "review_note": "",
                        "reviewed_at": None,
                    }
                )
            notice = serializer.save(**save_kwargs)
            if can_publish_directly:
                award_competition_notice_if_needed(notice, actor=request.user)
            log_event(
                request.user,
                (
                    ContributionEvent.EventType.ADMIN
                    if can_publish_directly
                    else ContributionEvent.EventType.ANNOUNCEMENT
                ),
                notice,
                {"action": "create_competition_notice"},
            )
            return Response(
                self.get_serializer(notice).data, status=status.HTTP_201_CREATED
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def update(self, request, *args, **kwargs):
        try:
            if request.user.is_banned:
                return Response(
                    {"detail": "Banned users cannot edit competition content."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            partial = kwargs.pop("partial", False)
            notice_id = self.get_object().pk
            with transaction.atomic():
                notice = (
                    CompetitionNotice.objects.select_for_update()
                    .select_related("created_by", "updated_by", "revision_of")
                    .get(pk=notice_id)
                )
                if notice.revision_of_id and not can_manage_competition(request.user):
                    return Response(
                        {"detail": "Cannot edit a pending competition notice revision."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                serializer = self.get_serializer(
                    notice, data=request.data, partial=partial
                )
                serializer.is_valid(raise_exception=True)

                if can_manage_competition(request.user):
                    notice = serializer.save(updated_by=request.user)
                    log_event(
                        request.user,
                        ContributionEvent.EventType.ADMIN,
                        notice,
                        {"action": "update_competition_notice"},
                    )
                    return Response(self.get_serializer(notice).data)

                revision_values = {
                    "title": serializer.validated_data.get("title", notice.title),
                    "content_md": serializer.validated_data.get(
                        "content_md", notice.content_md
                    ),
                    "series": serializer.validated_data.get("series", notice.series),
                    "year": serializer.validated_data.get("year", notice.year),
                    "stage": serializer.validated_data.get("stage", notice.stage),
                }
                revision = (
                    CompetitionNotice.objects.select_for_update()
                    .filter(
                        revision_of=notice,
                        created_by=request.user,
                        status=CompetitionNotice.Status.PENDING,
                    )
                    .order_by("-updated_at", "-id")
                    .first()
                )
                if revision is not None:
                    return Response(
                        {
                            "detail": (
                                "A pending notice revision already exists and is immutable "
                                "until review."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )
                revision = CompetitionNotice(
                    revision_of=notice,
                    created_by=request.user,
                    base_updated_at=notice.updated_at,
                    published_at=timezone.now(),
                )
                for field, value in revision_values.items():
                    setattr(revision, field, value)
                revision.updated_by = request.user
                revision.is_visible = False
                revision.status = CompetitionNotice.Status.PENDING
                revision.reviewer = None
                revision.review_note = ""
                revision.reviewed_at = None
                revision.save()

            log_event(
                request.user,
                ContributionEvent.EventType.ANNOUNCEMENT,
                revision,
                {
                    "action": "submit_competition_notice_revision",
                    "target_notice_id": notice.id,
                },
            )
            return Response(self.get_serializer(revision).data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def destroy(self, request, *args, **kwargs):
        try:
            denied = self._ensure_editor(request)
            if denied:
                return denied

            notice = self.get_object()
            with transaction.atomic():
                rollback_competition_notice_rewards(notice, actor=request.user)
                archive_deleted_content(
                    instance=notice,
                    operator=request.user,
                    delete_action=DeletedContentArchive.DeleteAction.DELETE,
                )
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    notice,
                    {"action": "delete_competition_notice"},
                )
                self.perform_destroy(notice)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def _apply_review_action(
        self,
        notice,
        reviewer,
        *,
        action,
        review_note="",
        _locked=False,
    ):
        if not _locked:
            with transaction.atomic():
                if notice.revision_of_id:
                    revision_target = (
                        CompetitionNotice.objects.select_for_update()
                        .select_related("created_by", "updated_by")
                        .get(pk=notice.revision_of_id)
                    )
                else:
                    revision_target = None
                locked_notice = (
                    CompetitionNotice.objects.select_for_update()
                    .select_related("created_by", "updated_by", "revision_of")
                    .get(pk=notice.pk)
                )
                if revision_target is not None:
                    locked_notice.revision_of = revision_target
                result = self._apply_review_action(
                    locked_notice,
                    reviewer,
                    action=action,
                    review_note=review_note,
                    _locked=True,
                )
                if result[0]:
                    notice.refresh_from_db()
                return result
        if not is_manager(reviewer):
            return False, status.HTTP_403_FORBIDDEN, "Only admins can review notices."
        if notice.status != CompetitionNotice.Status.PENDING:
            return False, status.HTTP_400_BAD_REQUEST, "Notice is already reviewed."

        action = (action or "").strip().lower()
        review_note = "" if review_note is None else str(review_note)
        now = timezone.now()
        revision_target = notice.revision_of
        revision_editor = notice.updated_by or notice.created_by
        if (
            action == "approve"
            and revision_target
            and (
                revision_target.status != CompetitionNotice.Status.APPROVED
                or not revision_target.is_visible
            )
        ):
            return (
                False,
                status.HTTP_409_CONFLICT,
                "The original notice is no longer public; restore it before approving this revision.",
            )
        if (
            action == "approve"
            and revision_target
            and (
                notice.base_updated_at is None
                or notice.base_updated_at != revision_target.updated_at
            )
        ):
            return (
                False,
                status.HTTP_409_CONFLICT,
                "The original notice changed after this revision was submitted.",
            )
        if action == "approve":
            notice.status = CompetitionNotice.Status.APPROVED
            notice.is_visible = False if revision_target else True
            notice.published_at = now
            action_name = "approve_competition_notice"
        elif action == "reject":
            notice.status = CompetitionNotice.Status.REJECTED
            notice.is_visible = False
            action_name = "reject_competition_notice"
        else:
            return False, status.HTTP_400_BAD_REQUEST, "Invalid review action."

        notice.reviewer = reviewer
        notice.review_note = review_note
        notice.reviewed_at = now
        notice.updated_by = revision_editor
        notice.save(
            update_fields=[
                "status",
                "is_visible",
                "published_at",
                "reviewer",
                "review_note",
                "reviewed_at",
                "updated_by",
                "updated_at",
            ]
        )
        if action == "approve" and revision_target:
            revision_target.title = notice.title
            revision_target.content_md = notice.content_md
            revision_target.series = notice.series
            revision_target.year = notice.year
            revision_target.stage = notice.stage
            revision_target.updated_by = revision_editor
            revision_target.save(
                update_fields=[
                    "title",
                    "content_md",
                    "series",
                    "year",
                    "stage",
                    "updated_by",
                    "updated_at",
                ]
            )
            log_event(
                revision_editor,
                ContributionEvent.EventType.ANNOUNCEMENT,
                revision_target,
                {
                    "action": "update_competition_notice",
                    "revision_id": notice.id,
                },
            )
            award_competition_notice_if_needed(
                revision_target,
                contributor=revision_editor,
                actor=reviewer,
                event_key_suffix=f"revision:{notice.id}",
            )
        elif action == "approve":
            award_competition_notice_if_needed(notice, actor=reviewer)
        log_event(reviewer, ContributionEvent.EventType.ADMIN, notice, {"action": action_name})
        if notice.created_by_id != reviewer.id:
            create_notification(
                user=notice.created_by,
                actor=reviewer,
                target=notice,
                title=f"赛事公告已{'通过' if action == 'approve' else '驳回'}：{notice.title}",
                content=build_review_notification_content(
                    action=action,
                    review_note=review_note,
                    approved_fallback="管理员已处理你的赛事公告提交。",
                    rejected_fallback="管理员驳回了你的赛事公告提交。",
                ),
                link="/competitions?tab=notice",
                level=(
                    UserNotification.Level.WARNING
                    if action == "reject"
                    else UserNotification.Level.INFO
                ),
            )
        return True, status.HTTP_200_OK, None

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def approve(self, request, pk=None):
        try:
            notice = self.get_object()
            ok, error_status, detail = self._apply_review_action(
                notice,
                request.user,
                action="approve",
                review_note=request.data.get("review_note", ""),
            )
            if not ok:
                return Response({"detail": detail}, status=error_status)
            return Response(self.get_serializer(notice).data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def reject(self, request, pk=None):
        try:
            notice = self.get_object()
            ok, error_status, detail = self._apply_review_action(
                notice,
                request.user,
                action="reject",
                review_note=request.data.get("review_note", ""),
            )
            if not ok:
                return Response({"detail": detail}, status=error_status)
            return Response(self.get_serializer(notice).data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def taxonomy(self, request):
        try:
            user = request.user
            include_hidden = request.query_params.get("include_hidden") == "1"
            queryset = CompetitionNotice.objects.all()
            if not (can_manage_competition(user) and include_hidden):
                queryset = queryset.filter(
                    is_visible=True,
                    status=CompetitionNotice.Status.APPROVED,
                )

            stage_labels = dict(CompetitionNotice.Stage.choices)
            data = []
            for series_key, series_label in CompetitionNotice.Series.choices:
                series_qs = queryset.filter(series=series_key)
                years = sorted(
                    set(
                        series_qs.exclude(year__isnull=True).values_list(
                            "year", flat=True
                        )
                    ),
                    reverse=True,
                )
                if series_key in {
                    CompetitionNotice.Series.ICPC,
                    CompetitionNotice.Series.CCPC,
                }:
                    stage_keys = [
                        CompetitionNotice.Stage.REGIONAL,
                        CompetitionNotice.Stage.INVITATIONAL,
                        CompetitionNotice.Stage.PROVINCIAL,
                        CompetitionNotice.Stage.NETWORK,
                    ]
                elif series_key == CompetitionNotice.Series.LANQIAO:
                    stage_keys = [
                        CompetitionNotice.Stage.NATIONAL,
                        CompetitionNotice.Stage.PROVINCIAL,
                    ]
                elif series_key == CompetitionNotice.Series.TIANTI:
                    stage_keys = [
                        CompetitionNotice.Stage.POPULAR,
                        CompetitionNotice.Stage.STANDARD,
                    ]
                else:
                    stage_keys = [CompetitionNotice.Stage.GENERAL]

                stages = [
                    {
                        "key": stage_key,
                        "name": stage_labels.get(stage_key, stage_key),
                        "count": series_qs.filter(stage=stage_key).count(),
                    }
                    for stage_key in stage_keys
                ]
                data.append(
                    {
                        "key": series_key,
                        "name": series_label,
                        "count": series_qs.count(),
                        "years": years,
                        "stages": stages,
                    }
                )
            return Response({"series": data})
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class CompetitionScheduleEntryViewSet(ReviewNoteActionMixin, viewsets.ModelViewSet):
    serializer_class = CompetitionScheduleEntrySerializer
    queryset = CompetitionScheduleEntry.objects.select_related(
        "announcement", "created_by", "updated_by", "reviewer"
    ).all()

    def get_permissions(self):
        if self.action in {"list", "retrieve", "years"}:
            return [AllowAny()]
        if self.action in {"approve", "reject", "append_review_note"}:
            return [AdminOrSuperAdmin()]
        return [AuthenticatedAndNotBanned()]

    def _ensure_editor(self, request):
        if request.user.is_banned:
            return Response(
                {"detail": "Banned users cannot edit competition content."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not can_manage_competition(request.user):
            return Response(
                {"detail": "Only school/admin users can edit competition schedules."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return None

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        include_hidden = self.request.query_params.get("include_hidden") == "1"
        can_access_hidden = can_access_non_public_items(
            user=user,
            action=getattr(self, "action", ""),
            explicit_include=include_hidden,
            permission_check=can_manage_competition,
        )
        if self.action in {"approve", "reject", "append_review_note"} and can_manage_competition(user):
            can_access_hidden = True
        if not can_access_hidden:
            queryset = public_competition_schedules(queryset)

        schedule_id = self.request.query_params.get("id") or self.request.query_params.get("schedule")
        if schedule_id and str(schedule_id).isdigit():
            queryset = queryset.filter(pk=int(schedule_id))

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(CompetitionScheduleEntry.Status.choices):
            if can_manage_competition(user):
                queryset = queryset.filter(status=status_filter)
            elif status_filter != CompetitionScheduleEntry.Status.APPROVED:
                queryset = queryset.none()

        year = self.request.query_params.get("year")
        if isinstance(year, str) and year.strip():
            try:
                queryset = queryset.filter(event_date__year=int(year))
            except (TypeError, ValueError):
                queryset = queryset.none()

        competition_type = self.request.query_params.get("competition_type")
        if competition_type:
            queryset = queryset.filter(
                competition_type__icontains=competition_type.strip()
            )

        series = self.request.query_params.get("series")
        if series in dict(CompetitionNotice.Series.choices):
            queryset = queryset.filter(announcement__series=series)

        order = self.request.query_params.get("order")
        if order == "desc":
            return queryset.order_by("-event_date", "-id")
        return queryset.order_by("event_date", "id")

    def create(self, request, *args, **kwargs):
        try:
            if request.user.is_banned:
                return Response(
                    {"detail": "Banned users cannot edit competition content."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            can_publish_directly = can_manage_competition(request.user)
            save_kwargs = {
                "created_by": request.user,
                "updated_by": request.user,
            }
            if can_publish_directly:
                save_kwargs.update(
                    {
                        "status": CompetitionScheduleEntry.Status.APPROVED,
                        "reviewer": request.user,
                        "review_note": "manager_direct_publish",
                        "reviewed_at": timezone.now(),
                    }
                )
            else:
                save_kwargs.update(
                    {
                        "status": CompetitionScheduleEntry.Status.PENDING,
                        "reviewer": None,
                        "review_note": "",
                        "reviewed_at": None,
                    }
                )
            entry = serializer.save(**save_kwargs)
            if can_publish_directly:
                award_competition_schedule_if_needed(entry, actor=request.user)
            log_event(
                request.user,
                (
                    ContributionEvent.EventType.ADMIN
                    if can_publish_directly
                    else ContributionEvent.EventType.ISSUE
                ),
                entry,
                {"action": "create_competition_schedule"},
            )
            return Response(
                self.get_serializer(entry).data, status=status.HTTP_201_CREATED
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def update(self, request, *args, **kwargs):
        try:
            denied = self._ensure_editor(request)
            if denied:
                return denied

            partial = kwargs.pop("partial", False)
            entry_id = self.get_object().pk
            with transaction.atomic():
                entry = (
                    CompetitionScheduleEntry.objects.select_for_update()
                    .select_related("announcement", "created_by", "updated_by")
                    .get(pk=entry_id)
                )
                serializer = self.get_serializer(
                    entry, data=request.data, partial=partial
                )
                serializer.is_valid(raise_exception=True)
                entry = serializer.save(updated_by=request.user)
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                entry,
                {"action": "update_competition_schedule"},
            )
            return Response(serializer.data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def destroy(self, request, *args, **kwargs):
        try:
            denied = self._ensure_editor(request)
            if denied:
                return denied

            entry_id = self.get_object().pk
            with transaction.atomic():
                entry = CompetitionScheduleEntry.objects.select_for_update().get(
                    pk=entry_id
                )
                rollback_competition_schedule_reward_if_needed(entry, actor=request.user)
                archive_deleted_content(
                    instance=entry,
                    operator=request.user,
                    delete_action=DeletedContentArchive.DeleteAction.DELETE,
                )
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    entry,
                    {"action": "delete_competition_schedule"},
                )
                self.perform_destroy(entry)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def _apply_review_action(
        self,
        entry,
        reviewer,
        *,
        action,
        review_note="",
        _locked=False,
    ):
        if not _locked:
            with transaction.atomic():
                locked_entry = (
                    CompetitionScheduleEntry.objects.select_for_update()
                    .select_related("announcement", "created_by", "updated_by")
                    .get(pk=entry.pk)
                )
                result = self._apply_review_action(
                    locked_entry,
                    reviewer,
                    action=action,
                    review_note=review_note,
                    _locked=True,
                )
                if result[0]:
                    entry.refresh_from_db()
                return result
        if not is_manager(reviewer):
            return False, status.HTTP_403_FORBIDDEN, "Only admins can review schedules."
        if entry.status != CompetitionScheduleEntry.Status.PENDING:
            return False, status.HTTP_400_BAD_REQUEST, "Schedule entry is already reviewed."

        action = (action or "").strip().lower()
        review_note = "" if review_note is None else str(review_note)
        now = timezone.now()
        if action == "approve":
            entry.status = CompetitionScheduleEntry.Status.APPROVED
            action_name = "approve_competition_schedule"
        elif action == "reject":
            entry.status = CompetitionScheduleEntry.Status.REJECTED
            action_name = "reject_competition_schedule"
        else:
            return False, status.HTTP_400_BAD_REQUEST, "Invalid review action."

        entry.reviewer = reviewer
        entry.review_note = review_note
        entry.reviewed_at = now
        entry.updated_by = reviewer
        entry.save(
            update_fields=[
                "status",
                "reviewer",
                "review_note",
                "reviewed_at",
                "updated_by",
                "updated_at",
            ]
        )
        if action == "approve":
            award_competition_schedule_if_needed(entry, actor=reviewer)
        log_event(reviewer, ContributionEvent.EventType.ADMIN, entry, {"action": action_name})
        if entry.created_by_id != reviewer.id:
            create_notification(
                user=entry.created_by,
                actor=reviewer,
                target=entry,
                title=f"锦标赛已{'通过' if action == 'approve' else '驳回'}：{entry.competition_type}",
                content=build_review_notification_content(
                    action=action,
                    review_note=review_note,
                    approved_fallback="管理员已处理你的锦标赛提交。",
                    rejected_fallback="管理员驳回了你的锦标赛提交。",
                ),
                link="/competitions?tab=schedule",
                level=(
                    UserNotification.Level.WARNING
                    if action == "reject"
                    else UserNotification.Level.INFO
                ),
            )
        return True, status.HTTP_200_OK, None

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def approve(self, request, pk=None):
        try:
            entry = self.get_object()
            ok, error_status, detail = self._apply_review_action(
                entry,
                request.user,
                action="approve",
                review_note=request.data.get("review_note", ""),
            )
            if not ok:
                return Response({"detail": detail}, status=error_status)
            return Response(self.get_serializer(entry).data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def reject(self, request, pk=None):
        try:
            entry = self.get_object()
            ok, error_status, detail = self._apply_review_action(
                entry,
                request.user,
                action="reject",
                review_note=request.data.get("review_note", ""),
            )
            if not ok:
                return Response({"detail": detail}, status=error_status)
            return Response(self.get_serializer(entry).data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def years(self, request):
        try:
            user = request.user
            include_hidden = request.query_params.get("include_hidden") == "1"
            queryset = CompetitionScheduleEntry.objects.all()
            if not (can_manage_competition(user) and include_hidden):
                queryset = queryset.filter(
                    status=CompetitionScheduleEntry.Status.APPROVED
                ).filter(
                    Q(announcement__isnull=True)
                    | Q(
                        announcement__is_visible=True,
                        announcement__status=CompetitionNotice.Status.APPROVED,
                    )
                )

            years = sorted(
                set(queryset.values_list("event_date__year", flat=True)), reverse=True
            )
            if not years:
                years = [2026]
            return Response({"years": years})
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class CompetitionPracticeLinkViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CompetitionPracticeLinkSerializer
    pagination_class = CatalogPagination
    queryset = CompetitionPracticeLink.objects.select_related(
        "created_by", "updated_by"
    ).all()
    permission_classes = [AllowAny]

    def get_permissions(self):
        if self.action in {"list", "retrieve", "taxonomy", "contributors"}:
            return [AllowAny()]
        return [AdminOrSuperAdmin()]

    def get_serializer_class(self):
        if self.action == "list" and self.request.query_params.get("view") == "reader":
            return CompetitionPracticeReaderSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.get_serializer_class() is CompetitionPracticeReaderSerializer:
            queryset = queryset.select_related(None)

        practice_id = self.request.query_params.get("id") or self.request.query_params.get("practice")
        if practice_id:
            if not re.fullmatch(r"[0-9]{1,18}", str(practice_id)):
                return queryset.none()
            queryset = queryset.filter(pk=int(practice_id))

        if "ids" in self.request.query_params:
            ids = self.request.query_params.get("ids", "").split(",")
            if len(ids) > 100 or not all(re.fullmatch(r"[0-9]{1,18}", key) for key in ids):
                return queryset.none()
            queryset = queryset.filter(pk__in=[int(key) for key in ids])

        progress = self.request.query_params.get("progress")
        if progress:
            if not self.request.user.is_authenticated:
                return queryset.none()
            if progress == "saved":
                queryset = queryset.filter(progress_records__user=self.request.user)
            else:
                # Preserve older links and the original records without grading submissions.
                statuses = ("planned", "reviewing") if progress == "active" else (progress,)
                queryset = queryset.filter(
                    progress_records__user=self.request.user, progress_records__status__in=statuses
                )

        year = self.request.query_params.get("year")
        if isinstance(year, str) and year.strip():
            try:
                queryset = queryset.filter(year=int(year))
            except (TypeError, ValueError):
                queryset = queryset.none()

        series = self.request.query_params.get("series")
        if series in dict(CompetitionPracticeLink.Series.choices):
            queryset = queryset.filter(series=series)

        stage = self.request.query_params.get("stage")
        if stage in dict(CompetitionPracticeLink.Stage.choices):
            queryset = queryset.filter(stage=stage)

        search = self.request.query_params.get("search", "").strip()[:120]
        queryset = contest_catalog(queryset, search, self.request.query_params.get("reference"))

        if self.request.query_params.get("has_links") == "1":
            queryset = with_practice_links(queryset)

        order = self.request.query_params.get("order")
        if order == "year_asc":
            return queryset.order_by("year", "display_order", "id")
        return queryset.order_by("-year", "display_order", "id")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=True,
        methods=["delete"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="remove",
    )
    def remove(self, request, pk=None):
        try:
            entry = self.get_object()
            entry_id = entry.id
            entry_name = entry.short_name or entry.official_name or f"entry-{entry_id}"
            with transaction.atomic():
                rollback_competition_practice_rewards(entry, actor=request.user)
                archive_deleted_content(
                    instance=entry,
                    operator=request.user,
                    delete_action=DeletedContentArchive.DeleteAction.DELETE,
                )
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    entry,
                    {
                        "action": "delete_competition_practice_link",
                        "entry_id": entry_id,
                        "short_name": entry_name[:120],
                    },
                )
                entry.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def contributors(self, request):
        return Response(practice_contributors(self.get_serializer_context()))

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def taxonomy(self, request):
        try:
            queryset = CompetitionPracticeLink.objects.all()
            years = list(queryset.order_by("-year").values_list("year", flat=True).distinct())
            counts = queryset.aggregate(
                total=Count("pk"),
                **{
                    f"{field}_{key}": Count("pk", filter=Q(**{field: key}))
                    for field, choices in (
                        ("series", CompetitionPracticeLink.Series.choices),
                        ("stage", CompetitionPracticeLink.Stage.choices),
                    )
                    for key, _ in choices
                },
            )
            return Response(
                {
                    "count": counts["total"],
                    "years": years,
                    "series": [
                        {
                            "key": key,
                            "name": label,
                            "count": counts[f"series_{key}"],
                        }
                        for key, label in CompetitionPracticeLink.Series.choices
                    ],
                    "stages": [
                        {
                            "key": key,
                            "name": label,
                            "count": counts[f"stage_{key}"],
                        }
                        for key, label in CompetitionPracticeLink.Stage.choices
                    ],
                    "sources": sorted(
                        {
                            value
                            for value in queryset.exclude(source_file="").order_by().distinct().values_list(
                                "source_file", flat=True
                            )
                        }
                    ),
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class CompetitionPracticeLinkProposalViewSet(
    ReviewNoteActionMixin, ActionThrottleMixin, viewsets.ModelViewSet
):
    serializer_class = CompetitionPracticeLinkProposalSerializer
    queryset = CompetitionPracticeLinkProposal.objects.select_related(
        "target_entry",
        "proposer",
        "reviewer",
    ).all()
    permission_classes = [AuthenticatedAndNotBanned]
    throttle_action_classes = {
        "create": [ContentCreateRateThrottle],
        "update": [ContentUpdateRateThrottle],
        "partial_update": [ContentUpdateRateThrottle],
        "destroy": [ContentDeleteRateThrottle],
    }

    def get_serializer_class(self):
        if (
            self.action == "list"
            and self.request.query_params.get("view") == "review"
            and is_manager(self.request.user)
        ):
            return CompetitionPracticeReviewSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user

        if not is_manager(user):
            queryset = queryset.filter(proposer=user)

        status_filter = self.request.query_params.get("status")
        if status_filter in dict(CompetitionPracticeLinkProposal.Status.choices):
            queryset = queryset.filter(status=status_filter)

        target_entry = self.request.query_params.get("target_entry")
        if isinstance(target_entry, str) and target_entry.strip():
            try:
                queryset = queryset.filter(target_entry_id=int(target_entry))
            except (TypeError, ValueError):
                queryset = queryset.none()

        return queryset.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            proposal = serializer.save(proposer=request.user)
            log_event(
                request.user,
                ContributionEvent.EventType.ISSUE,
                proposal,
                {"action": "create_competition_practice_proposal"},
            )
            return Response(
                self.get_serializer(proposal).data, status=status.HTTP_201_CREATED
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop("partial", False)
            proposal_id = self.get_object().pk
            with transaction.atomic():
                proposal = (
                    CompetitionPracticeLinkProposal.objects.select_for_update()
                    .select_related("proposer", "target_entry")
                    .get(pk=proposal_id)
                )
                if not (
                    is_manager(request.user)
                    or proposal.proposer_id == request.user.id
                ):
                    return Response(
                        {"detail": "No permission to edit this proposal."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                if proposal.status != CompetitionPracticeLinkProposal.Status.PENDING:
                    return Response(
                        {"detail": "Only pending proposals can be edited."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if not is_manager(request.user):
                    return Response(
                        {
                            "detail": (
                                "Pending practice-link proposals are immutable. "
                                "Delete and resubmit to change the content."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                serializer = self.get_serializer(
                    proposal, data=request.data, partial=partial
                )
                serializer.is_valid(raise_exception=True)
                proposal = serializer.save()
            log_event(
                request.user,
                (
                    ContributionEvent.EventType.ISSUE
                    if proposal.proposer_id == request.user.id
                    else ContributionEvent.EventType.ADMIN
                ),
                proposal,
                {"action": "update_competition_practice_proposal"},
            )
            return Response(serializer.data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        try:
            proposal_id = self.get_object().pk
            with transaction.atomic():
                proposal = CompetitionPracticeLinkProposal.objects.select_for_update().get(
                    pk=proposal_id
                )
                if not (
                    is_manager(request.user)
                    or proposal.proposer_id == request.user.id
                ):
                    return Response(
                        {"detail": "No permission to delete this proposal."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                if proposal.status != CompetitionPracticeLinkProposal.Status.PENDING:
                    return Response(
                        {"detail": "Only pending proposals can be deleted."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                log_event(
                    request.user,
                    (
                        ContributionEvent.EventType.ISSUE
                        if proposal.proposer_id == request.user.id
                        else ContributionEvent.EventType.ADMIN
                    ),
                    proposal,
                    {"action": "delete_competition_practice_proposal"},
                )
                proposal.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def _ensure_manager(self, user):
        return bool(user and user.is_authenticated and is_manager(user))

    def _apply_review_action(
        self,
        proposal,
        reviewer,
        *,
        action,
        review_note="",
        review_version=None,
        _locked=False,
    ):
        if not _locked:
            with transaction.atomic():
                locked_proposal = (
                    CompetitionPracticeLinkProposal.objects.select_for_update()
                    .select_related("proposer", "target_entry")
                    .get(pk=proposal.pk)
                )
                if locked_proposal.target_entry_id:
                    locked_proposal.target_entry = (
                        CompetitionPracticeLink.objects.select_for_update().get(
                            pk=locked_proposal.target_entry_id
                        )
                    )
                result = self._apply_review_action(
                    locked_proposal,
                    reviewer,
                    action=action,
                    review_note=review_note,
                    review_version=review_version,
                    _locked=True,
                )
                if result[0]:
                    proposal.refresh_from_db()
                return result
        if not self._ensure_manager(reviewer):
            return (
                False,
                status.HTTP_403_FORBIDDEN,
                "Only admins can review practice-link proposals.",
            )
        if proposal.status != CompetitionPracticeLinkProposal.Status.PENDING:
            return False, status.HTTP_400_BAD_REQUEST, "Proposal is already reviewed."

        if review_version is not None and review_version != practice_review_version(proposal):
            return (
                False,
                status.HTTP_409_CONFLICT,
                "投稿或当前赛事资料已变化。请刷新列表，重新核对后再处理。",
            )

        action = (action or "").strip().lower()
        review_note = "" if review_note is None else str(review_note)
        now = timezone.now()

        if action == "approve":
            with transaction.atomic():
                target = proposal.target_entry
                if target is None:
                    next_display_order = (
                        CompetitionPracticeLink.objects.order_by("-display_order")
                        .values_list("display_order", flat=True)
                        .first()
                        or 0
                    )
                    target = CompetitionPracticeLink.objects.create(
                        source_key=f"manual-proposal-{proposal.id}",
                        year=proposal.proposed_year,
                        series=proposal.proposed_series,
                        stage=proposal.proposed_stage,
                        short_name=proposal.proposed_short_name,
                        official_name=proposal.proposed_official_name,
                        official_url=proposal.proposed_official_url,
                        event_date=proposal.proposed_event_date,
                        event_date_text=proposal.proposed_event_date_text,
                        organizer=proposal.proposed_organizer,
                        practice_links=proposal.proposed_practice_links,
                        practice_links_note=proposal.proposed_practice_links_note,
                        source_file="user_proposal",
                        source_section="user_submission",
                        display_order=next_display_order + 1,
                        created_by=proposal.proposer,
                        updated_by=reviewer,
                    )
                else:
                    target.year = proposal.proposed_year
                    target.series = proposal.proposed_series
                    target.stage = proposal.proposed_stage
                    target.short_name = proposal.proposed_short_name
                    target.official_name = proposal.proposed_official_name
                    target.official_url = proposal.proposed_official_url
                    target.event_date = proposal.proposed_event_date
                    target.event_date_text = proposal.proposed_event_date_text
                    target.organizer = proposal.proposed_organizer
                    target.practice_links = proposal.proposed_practice_links
                    target.practice_links_note = proposal.proposed_practice_links_note
                    if not target.source_file:
                        target.source_file = "user_proposal"
                    if not target.source_section:
                        target.source_section = "user_submission"
                    target.updated_by = reviewer
                    target.save()

                proposal.target_entry = target
                proposal.status = CompetitionPracticeLinkProposal.Status.APPROVED
                proposal.reviewer = reviewer
                proposal.review_note = review_note
                proposal.reviewed_at = now
                proposal.save(
                    update_fields=[
                        "target_entry",
                        "status",
                        "reviewer",
                        "review_note",
                        "reviewed_at",
                        "updated_at",
                    ]
                )
                award_competition_practice_if_needed(
                    proposal,
                    practice_link=target,
                    actor=reviewer,
                )
        elif action == "reject":
            proposal.status = CompetitionPracticeLinkProposal.Status.REJECTED
            proposal.reviewer = reviewer
            proposal.review_note = review_note
            proposal.reviewed_at = now
            proposal.save(
                update_fields=[
                    "status",
                    "reviewer",
                    "review_note",
                    "reviewed_at",
                    "updated_at",
                ]
            )
        else:
            return False, status.HTTP_400_BAD_REQUEST, "Invalid review action."

        log_event(
            reviewer,
            ContributionEvent.EventType.ADMIN,
            proposal,
            {"action": f"{action}_competition_practice_proposal"},
        )
        if proposal.proposer_id != reviewer.id:
            create_notification(
                user=proposal.proposer,
                actor=reviewer,
                target=proposal,
                title=f"赛事资料申请已{ '通过' if action == 'approve' else '驳回' }：{proposal.proposed_short_name}",
                content=build_review_notification_content(
                    action=action,
                    review_note=review_note,
                    approved_fallback="管理员已处理你的赛事资料申请。",
                    rejected_fallback="管理员驳回了你的赛事资料申请。",
                ),
                link=f"/profile/learning?proposal={proposal.pk}",
                level=(
                    UserNotification.Level.WARNING
                    if action == "reject"
                    else UserNotification.Level.INFO
                ),
            )
        return True, status.HTTP_200_OK, None

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def approve(self, request, pk=None):
        try:
            proposal = self.get_object()
            ok, error_status, detail = self._apply_review_action(
                proposal,
                request.user,
                action="approve",
                review_note=request.data.get("review_note", ""),
                review_version=request.data.get("review_version"),
            )
            if not ok:
                return Response({"detail": detail}, status=error_status)
            return Response(self.get_serializer(proposal).data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def reject(self, request, pk=None):
        try:
            proposal = self.get_object()
            ok, error_status, detail = self._apply_review_action(
                proposal,
                request.user,
                action="reject",
                review_note=request.data.get("review_note", ""),
                review_version=request.data.get("review_version"),
            )
            if not ok:
                return Response({"detail": detail}, status=error_status)
            return Response(self.get_serializer(proposal).data)
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class CompetitionCalendarEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CompetitionCalendarEventSerializer
    pagination_class = CatalogPagination
    queryset = CompetitionCalendarEvent.objects.all()
    permission_classes = [AllowAny]

    def get_queryset(self):
        now = timezone.now()
        queryset = filter_visible_competition_calendar_events(
            super().get_queryset(), now=now
        )

        requested_sites = []
        raw_sites = self.request.query_params.get("sites", "")
        if raw_sites:
            requested_sites.extend(
                item.strip() for item in raw_sites.split(",") if item.strip()
            )

        raw_site = self.request.query_params.get("site", "")
        if raw_site:
            requested_sites.append(raw_site.strip())

        valid_sites = {
            key for key, _label in CompetitionCalendarEvent.SourceSite.choices
        }
        normalized_sites = [site for site in requested_sites if site in valid_sites]
        if normalized_sites:
            queryset = queryset.filter(source_site__in=normalized_sites)

        status_filter = self.request.query_params.get("status")
        if status_filter == "ongoing":
            queryset = queryset.filter(start_time__lte=now, end_time__gt=now)
        elif status_filter == "upcoming":
            queryset = queryset.filter(start_time__gt=now)
        elif status_filter == "finished":
            queryset = queryset.filter(end_time__lte=now)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(title__icontains=token)
                | Q(organizer__icontains=token)
                | Q(source_id__icontains=token)
            )

        start_from = parse_datetime_query(
            self.request.query_params.get("start_from", ""), end_of_day=False
        )
        if start_from:
            queryset = queryset.filter(end_time__gte=start_from)

        end_to = parse_datetime_query(
            self.request.query_params.get("end_to", ""), end_of_day=True
        )
        if end_to:
            queryset = queryset.filter(start_time__lte=end_to)

        order = self.request.query_params.get("order")
        if order == "desc":
            return queryset.order_by("-start_time", "source_site", "source_id")
        return queryset.order_by("start_time", "source_site", "source_id")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def taxonomy(self, request):
        try:
            queryset = filter_visible_competition_calendar_events(
                CompetitionCalendarEvent.objects.all()
            )
            count_map = {
                item["source_site"]: item["count"]
                for item in queryset.values("source_site").annotate(count=Count("id"))
            }
            latest_sync_at = (
                queryset.order_by("-last_synced_at")
                .values_list("last_synced_at", flat=True)
                .first()
            )
            return Response(
                {
                    "sources": [
                        {
                            "key": key,
                            "name": label,
                            "count": count_map.get(key, 0),
                        }
                        for key, label in CompetitionCalendarEvent.SourceSite.choices
                    ],
                    "count": queryset.count(),
                    "latest_sync_at": latest_sync_at,
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class UserManagementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserAdminSerializer
    queryset = User.objects.select_related("phone_verification").all().order_by("-date_joined")
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = (
            super().get_queryset().exclude(username=DELETED_USER_PLACEHOLDER_USERNAME)
        )

        user_id = self.request.query_params.get("id") or self.request.query_params.get("user")
        if user_id and str(user_id).isdigit():
            queryset = queryset.filter(pk=int(user_id))

        role_filter = self.request.query_params.get("role")
        if role_filter in dict(User.Role.choices):
            queryset = queryset.filter(role=role_filter)

        active_filter = self.request.query_params.get("is_active")
        if active_filter == "1":
            queryset = queryset.filter(is_active=True)
        elif active_filter == "0":
            queryset = queryset.filter(is_active=False)

        banned_filter = self.request.query_params.get("is_banned")
        if banned_filter == "1":
            queryset = queryset.filter(is_banned=True)
        elif banned_filter == "0":
            queryset = queryset.filter(is_banned=False)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            query = (
                Q(username__icontains=token)
                | Q(email__icontains=token)
                | Q(school_name__icontains=token)
            )
            if token.isdigit():
                query |= Q(pk=int(token))
            queryset = queryset.filter(query)

        return queryset

    def list(self, request, *args, **kwargs):
        if not is_manager(request.user):
            return Response(
                {"detail": "No permission."}, status=status.HTTP_403_FORBIDDEN
            )
        return super().list(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        if not is_manager(request.user):
            return Response(
                {"detail": "No permission."}, status=status.HTTP_403_FORBIDDEN
            )
        return super().retrieve(request, *args, **kwargs)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def ban(self, request, pk=None):
        target = self.get_object()
        if target.role == User.Role.SUPERADMIN:
            return Response(
                {"detail": "Super admin cannot be banned."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if target.id == request.user.id:
            return Response(
                {"detail": "You cannot ban yourself."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target.ban(request.data.get("reason", ""))
        rollback_invitation_for_user(
            invitee=target,
            actor=request.user,
            note="user banned by admin",
        )
        revoke_user_credentials(target)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            target,
            {"action": "ban_user"},
        )
        record_security_event(
            event_type=SecurityAuditLog.EventType.USER_BANNED,
            request=request,
            user=request.user,
            username=target.username,
            success=True,
            detail=f"banned user #{target.id}",
            metadata={"target_user_id": target.id},
        )
        return Response(self.get_serializer(target).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def unban(self, request, pk=None):
        target = self.get_object()
        target.unban()
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            target,
            {"action": "unban_user"},
        )
        record_security_event(
            event_type=SecurityAuditLog.EventType.USER_UNBANNED,
            request=request,
            user=request.user,
            username=target.username,
            success=True,
            detail=f"unbanned user #{target.id}",
            metadata={"target_user_id": target.id},
        )
        return Response(self.get_serializer(target).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def soft_delete(self, request, pk=None):
        target = self.get_object()
        if target.role == User.Role.SUPERADMIN:
            return Response(
                {"detail": "Super admin cannot be deleted."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if target.id == request.user.id:
            return Response(
                {"detail": "You cannot delete yourself."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target.is_active = False
        target.sync_role_permissions()
        target.save(update_fields=["is_active", "is_staff", "is_superuser"])
        revoke_user_credentials(target)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            target,
            {"action": "soft_delete_user"},
        )
        record_security_event(
            event_type=SecurityAuditLog.EventType.USER_SOFT_DELETED,
            request=request,
            user=request.user,
            username=target.username,
            success=True,
            detail=f"soft-deleted user #{target.id}",
            metadata={"target_user_id": target.id},
        )
        return Response(self.get_serializer(target).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def hard_delete(self, request, pk=None):
        target = self.get_object()
        if target.role == User.Role.SUPERADMIN:
            return Response(
                {"detail": "Super admin cannot be permanently deleted."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if target.id == request.user.id:
            return Response(
                {"detail": "You cannot permanently delete yourself."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if target.is_active:
            return Response(
                {"detail": "Please soft-delete the user before permanent deletion."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        target_id = target.id
        target_username = target.username
        placeholder = get_deleted_user_placeholder()

        with transaction.atomic():
            rollback_invitation_for_user(
                invitee=target,
                actor=request.user,
                note="user hard deleted by admin",
            )
            dynamic_cleanup = delete_user_dynamic_content_for_account_removal(
                source_user=target,
                operator=request.user,
            )
            reassign_deleted_user_display_relations(
                source_user=target, placeholder_user=placeholder
            )
            reassign_protected_user_relations(
                source_user=target, placeholder_user=placeholder
            )
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                target,
                {
                    "action": "hard_delete_user",
                    "target_username": target_username,
                    "dynamic_cleanup": dynamic_cleanup,
                },
            )
            target.delete()

        record_security_event(
            event_type=SecurityAuditLog.EventType.USER_HARD_DELETED,
            request=request,
            user=request.user,
            username=target_username,
            success=True,
            detail=f"hard-deleted user #{target_id}",
            metadata={
                "target_user_id": target_id,
                "target_username": target_username,
                "dynamic_cleanup": dynamic_cleanup,
            },
        )
        return Response(
            {
                "detail": "User permanently deleted.",
                "id": target_id,
                "username": target_username,
            }
        )

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin])
    def reactivate(self, request, pk=None):
        target = self.get_object()
        if (
            target.role == User.Role.SUPERADMIN
            and request.user.role != User.Role.SUPERADMIN
        ):
            return Response(
                {"detail": "Only super admins can reactivate super admin accounts."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not target.is_active:
            target.is_active = True
            target.sync_role_permissions()
            target.save(update_fields=["is_active", "is_staff", "is_superuser"])
            log_event(
                request.user,
                ContributionEvent.EventType.ADMIN,
                target,
                {"action": "reactivate_user"},
            )
            record_security_event(
                event_type=SecurityAuditLog.EventType.USER_REACTIVATED,
                request=request,
                user=request.user,
                username=target.username,
                success=True,
                detail=f"reactivated user #{target.id}",
                metadata={"target_user_id": target.id},
            )
        return Response(self.get_serializer(target).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminOrSuperAdmin], url_path="send-notification")
    def send_notification(self, request, pk=None):
        target = self.get_object()
        title = str(request.data.get("title", "") or "").strip()
        content = str(request.data.get("content", "") or "").strip()
        link = str(request.data.get("link", "") or "").strip()
        level = str(request.data.get("level", UserNotification.Level.INFO) or "").strip()

        if not title:
            return Response(
                {"detail": "title is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(title) > 200:
            return Response(
                {"detail": "title is too long."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not content:
            return Response(
                {"detail": "content is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if level not in dict(UserNotification.Level.choices):
            level = UserNotification.Level.INFO

        notification = create_notification(
            user=target,
            actor=request.user,
            title=title,
            content=content,
            link=link,
            level=level,
        )
        if notification is None:
            return Response(
                {"detail": "Target user cannot receive notifications."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            target,
            {"action": "send_user_notification", "level": level},
        )
        return Response(
            {
                "detail": "Notification sent.",
                "id": notification.id,
            }
        )

    @action(
        detail=True, methods=["post"], permission_classes=[AuthenticatedAndNotBanned]
    )
    def set_role(self, request, pk=None):
        if request.user.role != User.Role.SUPERADMIN:
            return Response(
                {"detail": "Only super admins can change roles."},
                status=status.HTTP_403_FORBIDDEN,
            )

        target = self.get_object()
        role = request.data.get("role")
        valid_roles = dict(User.Role.choices)
        if role not in valid_roles:
            return Response(
                {"detail": "Invalid role."}, status=status.HTTP_400_BAD_REQUEST
            )

        if target.id == request.user.id and role != User.Role.SUPERADMIN:
            return Response(
                {"detail": "Cannot downgrade your own super admin role."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        old_role = target.role
        target.role = role
        target.sync_role_permissions()
        target.save(update_fields=["role", "is_staff", "is_superuser"])
        if old_role != role:
            revoke_user_credentials(target)
        log_event(
            request.user,
            ContributionEvent.EventType.ADMIN,
            target,
            {"action": "set_role", "role": role},
        )
        record_security_event(
            event_type=SecurityAuditLog.EventType.USER_ROLE_CHANGED,
            request=request,
            user=request.user,
            username=target.username,
            success=True,
            detail=f"changed role for user #{target.id} -> {role}",
            metadata={"target_user_id": target.id, "role": role},
        )
        return Response(self.get_serializer(target).data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="bulk-action",
    )
    def bulk_action(self, request):
        raw_ids = request.data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response(
                {"detail": "ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(raw_ids) > 200:
            return Response(
                {"detail": "Too many ids, max is 200."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = []
        for raw_id in raw_ids:
            try:
                user_id = int(raw_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "ids must contain integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if user_id <= 0:
                return Response(
                    {"detail": "ids must contain positive integers."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if user_id not in ids:
                ids.append(user_id)

        action_name = str(request.data.get("action", "")).strip().lower()
        supported_actions = {"ban", "unban", "soft_delete", "reactivate", "set_role"}
        if action_name not in supported_actions:
            return Response(
                {
                    "detail": f"action must be one of: {', '.join(sorted(supported_actions))}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        role_value = None
        if action_name == "set_role":
            if request.user.role != User.Role.SUPERADMIN:
                return Response(
                    {"detail": "Only super admins can change roles."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            role_value = request.data.get("role")
            if role_value not in dict(User.Role.choices):
                return Response(
                    {"detail": "Invalid role."}, status=status.HTTP_400_BAD_REQUEST
                )

        reason = request.data.get("reason", "")
        target_map = {item.id: item for item in User.objects.filter(id__in=ids)}

        results = []
        success_count = 0

        for user_id in ids:
            target = target_map.get(user_id)
            if not target:
                results.append(
                    {"id": user_id, "success": False, "detail": "User not found."}
                )
                continue
            if is_deleted_user_placeholder(target):
                results.append(
                    {
                        "id": user_id,
                        "success": False,
                        "detail": "System placeholder user cannot be modified.",
                    }
                )
                continue

            if action_name in {"ban", "soft_delete"} and target.id == request.user.id:
                results.append(
                    {
                        "id": user_id,
                        "success": False,
                        "detail": "You cannot operate on yourself.",
                    }
                )
                continue

            if (
                action_name in {"ban", "soft_delete"}
                and target.role == User.Role.SUPERADMIN
            ):
                results.append(
                    {
                        "id": user_id,
                        "success": False,
                        "detail": "Super admin cannot be modified by this action.",
                    }
                )
                continue

            if (
                action_name == "reactivate"
                and target.role == User.Role.SUPERADMIN
                and request.user.role != User.Role.SUPERADMIN
            ):
                results.append(
                    {
                        "id": user_id,
                        "success": False,
                        "detail": "Only super admins can reactivate super admin accounts.",
                    }
                )
                continue

            if (
                action_name == "set_role"
                and target.id == request.user.id
                and role_value != User.Role.SUPERADMIN
            ):
                results.append(
                    {
                        "id": user_id,
                        "success": False,
                        "detail": "Cannot downgrade your own super admin role.",
                    }
                )
                continue

            if action_name == "ban":
                target.ban(reason)
                revoke_user_credentials(target)
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    target,
                    {"action": "ban_user_bulk"},
                )
                record_security_event(
                    event_type=SecurityAuditLog.EventType.USER_BANNED,
                    request=request,
                    user=request.user,
                    username=target.username,
                    success=True,
                    detail=f"bulk banned user #{target.id}",
                    metadata={"target_user_id": target.id},
                )
            elif action_name == "unban":
                target.unban()
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    target,
                    {"action": "unban_user_bulk"},
                )
                record_security_event(
                    event_type=SecurityAuditLog.EventType.USER_UNBANNED,
                    request=request,
                    user=request.user,
                    username=target.username,
                    success=True,
                    detail=f"bulk unbanned user #{target.id}",
                    metadata={"target_user_id": target.id},
                )
            elif action_name == "soft_delete":
                if target.is_active:
                    target.is_active = False
                    target.sync_role_permissions()
                    target.save(
                        update_fields=["is_active", "is_staff", "is_superuser"]
                    )
                revoke_user_credentials(target)
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    target,
                    {"action": "soft_delete_user_bulk"},
                )
                record_security_event(
                    event_type=SecurityAuditLog.EventType.USER_SOFT_DELETED,
                    request=request,
                    user=request.user,
                    username=target.username,
                    success=True,
                    detail=f"bulk soft-deleted user #{target.id}",
                    metadata={"target_user_id": target.id},
                )
            elif action_name == "reactivate":
                if not target.is_active:
                    target.is_active = True
                    target.sync_role_permissions()
                    target.save(
                        update_fields=["is_active", "is_staff", "is_superuser"]
                    )
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    target,
                    {"action": "reactivate_user_bulk"},
                )
                record_security_event(
                    event_type=SecurityAuditLog.EventType.USER_REACTIVATED,
                    request=request,
                    user=request.user,
                    username=target.username,
                    success=True,
                    detail=f"bulk reactivated user #{target.id}",
                    metadata={"target_user_id": target.id},
                )
            elif action_name == "set_role":
                old_role = target.role
                target.role = role_value
                target.sync_role_permissions()
                target.save(update_fields=["role", "is_staff", "is_superuser"])
                if old_role != role_value:
                    revoke_user_credentials(target)
                log_event(
                    request.user,
                    ContributionEvent.EventType.ADMIN,
                    target,
                    {"action": "set_role_bulk", "role": role_value},
                )
                record_security_event(
                    event_type=SecurityAuditLog.EventType.USER_ROLE_CHANGED,
                    request=request,
                    user=request.user,
                    username=target.username,
                    success=True,
                    detail=f"bulk changed role for user #{target.id} -> {role_value}",
                    metadata={"target_user_id": target.id, "role": role_value},
                )

            success_count += 1
            payload = {"id": user_id, "success": True}
            if action_name == "set_role":
                payload["role"] = target.role
            if action_name in {"ban", "unban"}:
                payload["is_banned"] = target.is_banned
            if action_name in {"soft_delete", "reactivate"}:
                payload["is_active"] = target.is_active
            results.append(payload)

        return Response(
            {
                "total": len(ids),
                "success": success_count,
                "failed": len(ids) - success_count,
                "results": results,
            }
        )

    @action(detail=False, methods=["get"], permission_classes=[AdminOrSuperAdmin])
    def assignees(self, request):
        queryset = User.objects.filter(
            is_active=True,
            is_banned=False,
            role__in=[User.Role.SCHOOL, User.Role.ADMIN, User.Role.SUPERADMIN],
        )
        search = request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(username__icontains=token) | Q(school_name__icontains=token)
            )
        queryset = queryset.order_by("role", "username")[:200]
        return Response(
            UserPublicSerializer(queryset, many=True, context={"request": request}).data
        )


class UserNotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserNotificationSerializer
    queryset = UserNotification.objects.select_related("user", "actor").all()
    permission_classes = [AuthenticatedAndNotBanned]

    def get_queryset(self):
        queryset = super().get_queryset().filter(user=self.request.user)

        read_filter = self.request.query_params.get("is_read")
        if read_filter == "1":
            queryset = queryset.filter(is_read=True)
        elif read_filter == "0":
            queryset = queryset.filter(is_read=False)

        level = self.request.query_params.get("level")
        if level in dict(UserNotification.Level.choices):
            queryset = queryset.filter(level=level)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(title__icontains=token) | Q(content__icontains=token)
            )

        return queryset.order_by("is_read", "-created_at")

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="mark-read",
    )
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.mark_read()
        return Response(self.get_serializer(notification).data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="mark-all-read",
    )
    def mark_all_read(self, request):
        now = timezone.now()
        updated = (
            self.get_queryset()
            .filter(is_read=False)
            .update(is_read=True, read_at=now, updated_at=now)
        )
        return Response({"updated": updated})

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AuthenticatedAndNotBanned],
        url_path="unread-count",
    )
    def unread_count(self, request):
        count = self.get_queryset().filter(is_read=False).count()
        return Response({"count": count})


class DeletedContentArchiveViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DeletedContentArchiveSerializer
    queryset = DeletedContentArchive.objects.select_related(
        "original_author", "deleted_by"
    ).all()
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        if not is_qa_module_enabled():
            queryset = queryset.exclude(target_type__in=QA_CONTRIBUTION_TARGET_TYPES)

        archive_id = self.request.query_params.get("id") or self.request.query_params.get("archive")
        if archive_id and str(archive_id).isdigit():
            queryset = queryset.filter(pk=int(archive_id))

        target_type = self.request.query_params.get("target_type")
        if target_type:
            queryset = queryset.filter(target_type__icontains=target_type.strip())

        delete_action = self.request.query_params.get("delete_action")
        if delete_action in dict(DeletedContentArchive.DeleteAction.choices):
            queryset = queryset.filter(delete_action=delete_action)

        original_author = self.request.query_params.get("original_author")
        if original_author:
            token = original_author.strip()
            if token.isdigit():
                queryset = queryset.filter(original_author_id=int(token))
            else:
                queryset = queryset.filter(original_author_name__icontains=token)

        deleted_by = self.request.query_params.get("deleted_by")
        if deleted_by:
            token = deleted_by.strip()
            if token.isdigit():
                queryset = queryset.filter(deleted_by_id=int(token))
            else:
                queryset = queryset.filter(deleted_by_name__icontains=token)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            query = (
                Q(title__icontains=token)
                | Q(summary__icontains=token)
                | Q(content_md__icontains=token)
                | Q(original_author_name__icontains=token)
                | Q(deleted_by_name__icontains=token)
            )
            if token.isdigit():
                query |= Q(pk=int(token)) | Q(target_id=int(token))
            queryset = queryset.filter(query)

        start_at = parse_datetime_query(
            self.request.query_params.get("start_at", ""), end_of_day=False
        )
        if start_at:
            queryset = queryset.filter(created_at__gte=start_at)

        end_at = parse_datetime_query(
            self.request.query_params.get("end_at", ""), end_of_day=True
        )
        if end_at:
            queryset = queryset.filter(created_at__lte=end_at)

        return queryset.order_by("-created_at", "-id")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class SecurityAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SecurityAuditLogSerializer
    queryset = (
        SecurityAuditLog.objects.select_related("user").all().order_by("-created_at")
    )
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()

        event_type = self.request.query_params.get("event_type")
        if event_type in dict(SecurityAuditLog.EventType.choices):
            queryset = queryset.filter(event_type=event_type)

        success = self.request.query_params.get("success")
        if success == "1":
            queryset = queryset.filter(success=True)
        elif success == "0":
            queryset = queryset.filter(success=False)

        username = self.request.query_params.get("username")
        if username:
            token = username.strip()
            queryset = queryset.filter(username__icontains=token)

        ip_address = self.request.query_params.get("ip")
        if ip_address:
            queryset = queryset.filter(ip_address__icontains=ip_address.strip())

        detail = self.request.query_params.get("detail")
        if detail:
            queryset = queryset.filter(detail__icontains=detail.strip())

        start_at = parse_datetime_query(
            self.request.query_params.get("start_at", ""), end_of_day=False
        )
        if start_at:
            queryset = queryset.filter(created_at__gte=start_at)

        end_at = parse_datetime_query(
            self.request.query_params.get("end_at", ""), end_of_day=True
        )
        if end_at:
            queryset = queryset.filter(created_at__lte=end_at)

        return queryset.order_by("-created_at")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="export",
    )
    def export(self, request):
        try:
            queryset = self.get_queryset().select_related("user")
            response = HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = (
                f'attachment; filename="algowiki-security-{timezone.now().strftime("%Y%m%d-%H%M%S")}.csv"'
            )
            response.write("\ufeff")

            writer = csv.writer(response)
            write_safe_csv_row(
                writer,
                [
                    "id",
                    "created_at",
                    "event_type",
                    "success",
                    "username",
                    "ip_address",
                    "detail",
                    "user_id",
                    "user_agent",
                    "metadata",
                ]
            )

            for event in queryset:
                write_safe_csv_row(
                    writer,
                    [
                        event.id,
                        timezone.localtime(event.created_at).strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                        event.event_type,
                        int(bool(event.success)),
                        event.username or "",
                        event.ip_address or "",
                        event.detail or "",
                        event.user_id or "",
                        event.user_agent or "",
                        json.dumps(event.metadata or {}, ensure_ascii=False),
                    ]
                )
            return response
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="summary",
    )
    def summary(self, request):
        try:
            queryset = self.get_queryset()

            try:
                window_hours = int(request.query_params.get("window_hours", 24))
            except (TypeError, ValueError):
                window_hours = 24
            window_hours = min(max(window_hours, 1), 168)

            cutoff = timezone.now() - timedelta(hours=window_hours)
            queryset = queryset.filter(created_at__gte=cutoff)

            failed_queryset = queryset.filter(success=False)
            failed_login_queryset = failed_queryset.filter(
                event_type__in=[
                    SecurityAuditLog.EventType.LOGIN_FAILED,
                    SecurityAuditLog.EventType.LOGIN_LOCKED,
                    SecurityAuditLog.EventType.LOGIN_DENIED,
                ]
            )
            top_failed_ips = (
                failed_login_queryset.exclude(ip_address__isnull=True)
                .exclude(ip_address="")
                .values("ip_address")
                .annotate(count=Count("id"))
                .order_by("-count", "ip_address")[:10]
            )

            return Response(
                {
                    "window_hours": window_hours,
                    "since": timezone.localtime(cutoff).isoformat(),
                    "totals": {
                        "all_events": queryset.count(),
                        "failed_events": failed_queryset.count(),
                        "login_failed": failed_queryset.filter(
                            event_type=SecurityAuditLog.EventType.LOGIN_FAILED
                        ).count(),
                        "login_locked": failed_queryset.filter(
                            event_type=SecurityAuditLog.EventType.LOGIN_LOCKED
                        ).count(),
                        "login_denied": failed_queryset.filter(
                            event_type=SecurityAuditLog.EventType.LOGIN_DENIED
                        ).count(),
                    },
                    "unique": {
                        "ips": failed_login_queryset.values("ip_address")
                        .exclude(ip_address__isnull=True)
                        .exclude(ip_address="")
                        .distinct()
                        .count(),
                        "usernames": failed_login_queryset.values("username")
                        .exclude(username="")
                        .distinct()
                        .count(),
                    },
                    "top_failed_ips": list(top_failed_ips),
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


CAPTCHA_SCENE_LABELS = {
    "send_email_code": "发送邮箱验证码",
    "send_sms_code": "发送短信验证码",
    "password_reset": "找回密码",
    "bind_email": "绑定邮箱",
    "bind_phone": "绑定手机号",
    "change_password_code": "修改密码",
    "school_apply": "学校用户认证申请",
    "school_survey_submit": "提交学校收集表",
    "upload_image": "上传图片",
    "real_name_start": "发起实名认证",
    "account_cancel": "注销账号",
    "assistant_chat": "AI 助手对话",
}


def build_captcha_admin_config_payload():
    public_config = get_public_captcha_config()
    turnstile_site_key = public_config.get("turnstile_site_key") or ""
    turnstile_secret_configured = bool(
        str(getattr(settings, "TURNSTILE_SECRET_KEY", "") or "").strip()
    )
    secondary_provider = str(public_config.get("secondary_provider") or "geetest").lower()
    geetest_captcha_id = public_config.get("geetest_captcha_id") or ""
    geetest_key_configured = bool(
        str(getattr(settings, "GEETEST_CAPTCHA_KEY", "") or "").strip()
    )
    secondary_enabled = bool(public_config.get("secondary_enabled"))

    issues = []
    if public_config.get("enabled"):
        if not turnstile_site_key:
            issues.append("TURNSTILE_SITE_KEY 未配置，前端无法渲染人机验证。")
        if not turnstile_secret_configured:
            issues.append("TURNSTILE_SECRET_KEY 未配置，后端无法校验 Turnstile token。")
        if secondary_enabled:
            if secondary_provider == "geetest":
                if not geetest_captcha_id:
                    issues.append("GEETEST_CAPTCHA_ID 未配置，二次验证无法渲染。")
                if not geetest_key_configured:
                    issues.append("GEETEST_CAPTCHA_KEY 未配置，二次验证无法校验。")
            else:
                issues.append(f"SECONDARY_CAPTCHA_PROVIDER={secondary_provider} 暂未实现。")

    return {
        "enabled": bool(public_config.get("enabled")),
        "required_for_authenticated_users": bool(
            public_config.get("required_for_authenticated_users")
        ),
        "turnstile": {
            "site_key_configured": bool(turnstile_site_key),
            "secret_key_configured": turnstile_secret_configured,
            "verify_url_configured": bool(
                str(getattr(settings, "TURNSTILE_VERIFY_URL", "") or "").strip()
            ),
        },
        "secondary": {
            "enabled": secondary_enabled,
            "provider": secondary_provider,
            "geetest_captcha_id_configured": bool(geetest_captcha_id),
            "geetest_key_configured": geetest_key_configured,
            "verify_url_configured": bool(
                str(getattr(settings, "GEETEST_VERIFY_URL", "") or "").strip()
            ),
        },
        "token_ttl_seconds": int(public_config.get("token_ttl_seconds") or 300),
        "issues": issues,
        "status": "ok" if public_config.get("enabled") and not issues else (
            "disabled" if not public_config.get("enabled") else "misconfigured"
        ),
        "scene_labels": CAPTCHA_SCENE_LABELS,
    }


class CaptchaAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CaptchaAuditLogSerializer
    queryset = CaptchaAuditLog.objects.select_related("user").all().order_by("-created_at")
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()

        scene = self.request.query_params.get("scene")
        if scene:
            queryset = queryset.filter(scene=scene.strip())

        result = self.request.query_params.get("result")
        if result:
            queryset = queryset.filter(result=result.strip())

        error_code = self.request.query_params.get("error_code")
        if error_code:
            queryset = queryset.filter(error_code=error_code.strip())

        target_type = self.request.query_params.get("target_type")
        if target_type:
            queryset = queryset.filter(target_type=target_type.strip())

        ip_address = self.request.query_params.get("ip")
        if ip_address:
            queryset = queryset.filter(ip_address__icontains=ip_address.strip())

        user_filter = self.request.query_params.get("user")
        if user_filter:
            token = user_filter.strip()
            if token.isdigit():
                queryset = queryset.filter(user_id=int(token))
            else:
                queryset = queryset.filter(user__username__icontains=token)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip()
            queryset = queryset.filter(
                Q(error_message__icontains=token)
                | Q(user_agent__icontains=token)
                | Q(target_hash__icontains=token)
            )

        start_at = parse_datetime_query(
            self.request.query_params.get("start_at", ""), end_of_day=False
        )
        if start_at:
            queryset = queryset.filter(created_at__gte=start_at)

        end_at = parse_datetime_query(
            self.request.query_params.get("end_at", ""), end_of_day=True
        )
        if end_at:
            queryset = queryset.filter(created_at__lte=end_at)

        return queryset.order_by("-created_at", "-id")

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="export",
    )
    def export(self, request):
        try:
            queryset = self.get_queryset().select_related("user")
            response = HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = (
                f'attachment; filename="algowiki-captcha-{timezone.now().strftime("%Y%m%d-%H%M%S")}.csv"'
            )
            response.write("\ufeff")

            writer = csv.writer(response)
            write_safe_csv_row(
                writer,
                [
                    "id",
                    "created_at",
                    "scene",
                    "result",
                    "error_code",
                    "user_id",
                    "username",
                    "ip_address",
                    "target_type",
                    "target_hash",
                    "turnstile_success",
                    "secondary_provider",
                    "secondary_success",
                    "error_message",
                    "user_agent",
                ]
            )
            for item in queryset:
                write_safe_csv_row(
                    writer,
                    [
                        item.id,
                        timezone.localtime(item.created_at).strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                        item.scene,
                        item.result,
                        item.error_code,
                        item.user_id or "",
                        item.user.username if item.user_id else "",
                        item.ip_address or "",
                        item.target_type,
                        item.target_hash,
                        int(bool(item.turnstile_success)),
                        item.secondary_provider,
                        int(bool(item.secondary_success)),
                        item.error_message,
                        item.user_agent,
                    ]
                )
            return response
        except DatabaseError as exc:
            return schema_outdated_response(exc)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="summary",
    )
    def summary(self, request):
        try:
            try:
                window_hours = int(request.query_params.get("window_hours", 24))
            except (TypeError, ValueError):
                window_hours = 24
            window_hours = min(max(window_hours, 1), 168)
            cutoff = timezone.now() - timedelta(hours=window_hours)

            queryset = self.get_queryset().filter(created_at__gte=cutoff)
            failed_queryset = queryset.filter(result="failed")
            scene_rows = (
                queryset.values("scene")
                .annotate(count=Count("id"))
                .order_by("-count", "scene")[:12]
            )
            error_rows = (
                failed_queryset.values("error_code")
                .annotate(count=Count("id"))
                .order_by("-count", "error_code")[:12]
            )
            top_failed_ips = (
                failed_queryset.exclude(ip_address__isnull=True)
                .exclude(ip_address="")
                .values("ip_address")
                .annotate(count=Count("id"))
                .order_by("-count", "ip_address")[:10]
            )

            return Response(
                {
                    "window_hours": window_hours,
                    "since": timezone.localtime(cutoff).isoformat(),
                    "config": build_captcha_admin_config_payload(),
                    "totals": {
                        "all": queryset.count(),
                        "success": queryset.filter(result="success").count(),
                        "failed": failed_queryset.count(),
                        "turnstile_success": queryset.filter(
                            turnstile_success=True
                        ).count(),
                        "secondary_success": queryset.filter(
                            secondary_success=True
                        ).count(),
                    },
                    "by_scene": list(scene_rows),
                    "by_error_code": list(error_rows),
                    "top_failed_ips": list(top_failed_ips),
                    "recent_failures": list(
                        failed_queryset.select_related("user")
                        .values(
                            "id",
                            "scene",
                            "error_code",
                            "error_message",
                            "ip_address",
                            "target_type",
                            "created_at",
                            "user__username",
                        )[:8]
                    ),
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class CaptchaAdminOverviewView(APIView):
    permission_classes = [AdminOrSuperAdmin]

    def get(self, request):
        try:
            cutoff = timezone.now() - timedelta(hours=24)
            recent = CaptchaAuditLog.objects.filter(created_at__gte=cutoff)
            failed = recent.filter(result="failed")
            return Response(
                {
                    "config": build_captcha_admin_config_payload(),
                    "last_24h": {
                        "all": recent.count(),
                        "success": recent.filter(result="success").count(),
                        "failed": failed.count(),
                    },
                    "latest_failure": failed.values(
                        "id",
                        "scene",
                        "error_code",
                        "error_message",
                        "created_at",
                    ).first(),
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class ContributionEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ContributionEventSerializer
    queryset = (
        ContributionEvent.objects.select_related("user").all().order_by("-created_at")
    )
    permission_classes = [AdminOrSuperAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        queryset = exclude_qa_module_events(queryset)

        event_type = self.request.query_params.get("event_type")
        if event_type in dict(ContributionEvent.EventType.choices):
            queryset = queryset.filter(event_type=event_type)

        target_type = self.request.query_params.get("target_type")
        if target_type:
            queryset = queryset.filter(target_type__icontains=target_type.strip())

        user_filter = self.request.query_params.get("user")
        if user_filter:
            user_filter = user_filter.strip()
            if user_filter.isdigit():
                queryset = queryset.filter(user_id=int(user_filter))
            else:
                queryset = queryset.filter(user__username__icontains=user_filter)

        search = self.request.query_params.get("search")
        if search:
            token = search.strip().lower()
            matched_ids = []
            for event in queryset.only("id", "target_type", "payload"):
                if (
                    token in str(event.target_type or "").lower()
                    or token in str(event.payload or "").lower()
                ):
                    matched_ids.append(event.id)
            queryset = queryset.filter(id__in=matched_ids)

        start_at = parse_datetime_query(
            self.request.query_params.get("start_at", ""), end_of_day=False
        )
        if start_at:
            queryset = queryset.filter(created_at__gte=start_at)

        end_at = parse_datetime_query(
            self.request.query_params.get("end_at", ""), end_of_day=True
        )
        if end_at:
            queryset = queryset.filter(created_at__lte=end_at)

        return queryset

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[AdminOrSuperAdmin],
        url_path="export",
    )
    def export(self, request):
        queryset = self.get_queryset().select_related("user")
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="algowiki-events-{timezone.now().strftime("%Y%m%d-%H%M%S")}.csv"'
        )
        response.write("\ufeff")

        writer = csv.writer(response)
        write_safe_csv_row(
            writer,
            [
                "id",
                "created_at",
                "event_type",
                "target_type",
                "target_id",
                "user_id",
                "username",
                "payload",
            ]
        )

        for event in queryset:
            write_safe_csv_row(
                writer,
                [
                    event.id,
                    timezone.localtime(event.created_at).strftime("%Y-%m-%d %H:%M:%S"),
                    event.event_type,
                    event.target_type,
                    event.target_id,
                    event.user_id,
                    event.user.username if event.user_id else "",
                    json.dumps(event.payload or {}, ensure_ascii=False),
                ]
            )
        return response


class SiteVisitTrackView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            path = request.data.get("path") if isinstance(request.data, dict) else None
            increment_site_visit_count(replay=path in ("/replay", "/replay/", "/replay/index.html"))
            return Response(status=status.HTTP_204_NO_CONTENT)
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class SiteVisitStatsView(APIView):
    permission_classes = [SuperAdminOnly]

    def get(self, request):
        try:
            return Response(build_site_visit_stats_payload())
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class ReviewCountsView(APIView):
    """Count each moderation queue without loading or serializing its content."""

    permission_classes = [AdminOrSuperAdmin]

    def get(self, request):
        results = {}
        for key, model in (
            ("revisions", RevisionProposal),
            ("practice", CompetitionPracticeLinkProposal),
            ("notices", CompetitionNotice),
            ("schedules", CompetitionScheduleEntry),
            ("tickets", IssueTicket),
            ("comments", ArticleComment),
            ("moments", Moment),
            ("moment_comments", MomentComment),
            ("moment_reports", MomentReport),
        ):
            results[key] = {
                row["status"]: row["total"]
                for row in model.objects.order_by().values("status").annotate(total=Count("pk"))
            }
        # The pending screen merges ordinary submissions and deletion reviews by ID.
        results["tricks"] = TrickEntry.objects.aggregate(
            pending=Count("pk", filter=Q(status=TrickEntry.Status.PENDING) | Q(
                delete_vote_review_status=TrickEntry.DeleteVoteReviewStatus.PENDING
            )),
            approved=Count("pk", filter=Q(status=TrickEntry.Status.APPROVED)),
            rejected=Count("pk", filter=Q(status=TrickEntry.Status.REJECTED)),
        )
        return Response(results, headers={"Cache-Control": "private, no-store"})


class AdminOverviewView(APIView):
    permission_classes = [AdminOrSuperAdmin]

    def get(self, request):
        try:
            if request.query_params.get("pending_only") == "1":
                return Response({"pending_summary": build_admin_pending_summary()})
            role_counts = (
                User.objects.filter(is_active=True)
                .values("role")
                .annotate(count=Count("id"))
            )
            role_map = {item["role"]: item["count"] for item in role_counts}

            article_status_counts = Article.objects.values("status").annotate(
                count=Count("id")
            )
            article_status_map = {
                item["status"]: item["count"] for item in article_status_counts
            }

            ticket_status_counts = IssueTicket.objects.values("status").annotate(
                count=Count("id")
            )
            ticket_status_map = {
                item["status"]: item["count"] for item in ticket_status_counts
            }

            revision_status_counts = RevisionProposal.objects.values("status").annotate(
                count=Count("id")
            )
            revision_status_map = {
                item["status"]: item["count"] for item in revision_status_counts
            }

            recent_events = ContributionEvent.objects.select_related("user").all()[:10]
            event_type_counts = (
                ContributionEvent.objects.values("event_type")
                .annotate(count=Count("id"))
                .order_by("-count", "event_type")
            )
            event_type_series = [
                {"event_type": item["event_type"], "count": item["count"]}
                for item in event_type_counts
            ]

            today = timezone.localdate()
            start_day = today - timedelta(days=6)
            daily_rows = (
                ContributionEvent.objects.filter(created_at__date__gte=start_day)
                .annotate(day=TruncDate("created_at"))
                .values("day")
                .annotate(count=Count("id"))
                .order_by("day")
            )
            daily_map = {item["day"]: item["count"] for item in daily_rows}
            daily_events = []
            cursor = start_day
            while cursor <= today:
                daily_events.append(
                    {
                        "date": cursor.isoformat(),
                        "count": daily_map.get(cursor, 0),
                    }
                )
                cursor += timedelta(days=1)

            return Response(
                {
                    "users": {
                        "total": User.objects.count(),
                        "active": User.objects.filter(is_active=True).count(),
                        "banned": User.objects.filter(
                            is_active=True, is_banned=True
                        ).count(),
                        "by_role": {
                            "normal": role_map.get(User.Role.NORMAL, 0),
                            "school": role_map.get(User.Role.SCHOOL, 0),
                            "admin": role_map.get(User.Role.ADMIN, 0),
                            "superadmin": role_map.get(User.Role.SUPERADMIN, 0),
                        },
                    },
                    "content": {
                        "categories": Category.objects.count(),
                        "articles_total": Article.objects.count(),
                        "articles_published": article_status_map.get(
                            Article.Status.PUBLISHED, 0
                        ),
                        "articles_hidden": article_status_map.get(
                            Article.Status.HIDDEN, 0
                        ),
                        "articles_draft": article_status_map.get(
                            Article.Status.DRAFT, 0
                        ),
                        "comments_total": ArticleComment.objects.count(),
                        "comments_hidden": ArticleComment.objects.filter(
                            status=ArticleComment.Status.HIDDEN
                        ).count(),
                    },
                    "workflow": {
                        "tickets_open": ticket_status_map.get(
                            IssueTicket.Status.OPEN, 0
                        ),
                        "tickets_in_progress": ticket_status_map.get(
                            IssueTicket.Status.IN_PROGRESS, 0
                        ),
                        "tickets_resolved": ticket_status_map.get(
                            IssueTicket.Status.RESOLVED, 0
                        ),
                        "revisions_pending": revision_status_map.get(
                            RevisionProposal.Status.PENDING, 0
                        ),
                        "questions_pending": (
                            Question.objects.filter(status=Question.Status.PENDING).count()
                            if is_qa_module_enabled()
                            else 0
                        ),
                        "questions_open": (
                            Question.objects.filter(status=Question.Status.OPEN).count()
                            if is_qa_module_enabled()
                            else 0
                        ),
                        "answers_pending": (
                            Answer.objects.filter(status=Answer.Status.PENDING).count()
                            if is_qa_module_enabled()
                            else 0
                        ),
                        "answers_total": Answer.objects.count() if is_qa_module_enabled() else 0,
                    },
                    "announcements": {
                        "total": Announcement.objects.count(),
                        "published": Announcement.objects.active().count(),
                    },
                    "analytics": {
                        "generated_at": timezone.localtime(timezone.now()).isoformat(),
                        "event_type_counts": event_type_series,
                        "daily_events": daily_events,
                    },
                    "pending_summary": build_admin_pending_summary(),
                    "recent_events": ContributionEventSerializer(
                        recent_events, many=True
                    ).data,
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)


class HomeSummaryView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            announcements = filter_announcements_for_audience(
                Announcement.objects.active(), request.user
            )[:5]
            featured_articles = Article.objects.filter(
                status=Article.Status.PUBLISHED, is_featured=True
            ).select_related("category", "author")[:8]
            if not featured_articles:
                featured_articles = Article.objects.filter(
                    status=Article.Status.PUBLISHED
                ).select_related("category", "author")[:8]

            categories = Category.objects.filter(is_visible=True, parent__isnull=True)
            extension_pages = ExtensionPage.objects.filter(
                is_enabled=True,
                access_level=ExtensionPage.AccessLevel.PUBLIC,
            )
            team_members = TeamMember.objects.select_related("user").filter(
                is_active=True
            )

            return Response(
                {
                    "site": {
                        "name": "AlgoWiki",
                        "tagline": "\u9762\u5411\u7b97\u6cd5\u7ade\u8d5b\u5b66\u4e60\u8005\u7684\u7ed3\u6784\u5316\u77e5\u8bc6\u5e93\u4e0e\u793e\u533a\u534f\u4f5c\u5e73\u53f0\u3002",
                    },
                    "announcements": AnnouncementSerializer(
                        announcements,
                        many=True,
                        context={"request": request},
                    ).data,
                    "featured_articles": ArticleSerializer(
                        featured_articles,
                        many=True,
                        context={"request": request},
                    ).data,
                    "categories": CategorySerializer(categories, many=True).data,
                    "extension_pages": ExtensionPageSerializer(
                        extension_pages, many=True
                    ).data,
                    "team_members": TeamMemberSerializer(
                        team_members,
                        many=True,
                        context={"request": request},
                    ).data,
                }
            )
        except DatabaseError as exc:
            return schema_outdated_response(exc)
