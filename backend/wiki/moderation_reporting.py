"""Read-only summaries for the moderation console."""

from collections import Counter
from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import (
    AIModerationRecord as Record,
    Moment,
    MomentComment,
    MomentImage,
    MomentReport,
    PhoneVerification,
    RealNameVerification,
)


def visible_records(records, *, qa_enabled):
    if qa_enabled:
        return records
    return records.exclude(target_type__in=(Record.TargetType.QUESTION, Record.TargetType.ANSWER))


def community_totals(*, now=None):
    """Read all counters for a content type in one pass over its own table."""
    recent = Q(created_at__gte=(now or timezone.now()) - timedelta(hours=24))
    posts = Moment.objects.aggregate(
        moments=Count("pk"),
        published=Count("pk", filter=Q(status=Moment.Status.PUBLISHED)),
        pending=Count("pk", filter=Q(status=Moment.Status.PENDING)),
        hidden=Count("pk", filter=Q(status=Moment.Status.HIDDEN)),
        recent=Count("pk", filter=recent),
        recent_published=Count("pk", filter=recent & Q(status=Moment.Status.PUBLISHED)),
    )
    images = MomentImage.objects.aggregate(
        images=Count("pk"),
        images_pending=Count("pk", filter=Q(status=MomentImage.Status.PENDING)),
        images_approved=Count("pk", filter=Q(status=MomentImage.Status.APPROVED)),
        images_rejected=Count("pk", filter=Q(status=MomentImage.Status.REJECTED)),
        images_hidden=Count("pk", filter=Q(status=MomentImage.Status.HIDDEN)),
        image_bytes=Sum("size_bytes", default=0),
        thumbnail_bytes=Sum("thumbnail_size_bytes", default=0),
        recent=Count("pk", filter=recent),
    )
    comments = MomentComment.objects.aggregate(
        comments=Count("pk"),
        comments_pending=Count("pk", filter=Q(status=MomentComment.Status.PENDING)),
        comments_hidden=Count("pk", filter=Q(status=MomentComment.Status.HIDDEN)),
        recent=Count("pk", filter=recent),
    )
    reports = MomentReport.objects.filter(status=MomentReport.Status.PENDING).aggregate(
        reports_pending=Count("pk"), recent=Count("pk", filter=recent),
    )
    # Keep the two backlog values in the legacy 24h block consistent with
    # their previous meaning: pending now, regardless of submission time.
    day = {
        "moments": posts.pop("recent"),
        "published": posts.pop("recent_published"),
        "pending": posts["pending"],
        "images": images.pop("recent"),
        "images_pending": images["images_pending"],
        "comments": comments.pop("recent"),
        "reports": reports.pop("recent"),
    }
    totals = {**posts, **images, **comments, **reports}
    for model, key in ((PhoneVerification, "phone"), (RealNameVerification, "real_name")):
        counts = model.objects.filter(status__in=[model.Status.PENDING, model.Status.VERIFIED]).aggregate(
            pending=Count("pk", filter=Q(status=model.Status.PENDING)),
            verified=Count("pk", filter=Q(status=model.Status.VERIFIED)),
        )
        totals.update({f"{key}_{name}": count for name, count in counts.items()})
    return {"last_24h": day, "totals": totals}


def _empty():
    return dict.fromkeys((
        "total", "approved", "rejected", "manual", "errors", "tokens",
        "applied_approved", "applied_rejected", "referred", "skipped",
    ), 0)


def moderation_stats(records, *, now=None):
    now = now or timezone.now()
    # Historical decision counts include earlier attempts. A recommendation
    # can be skipped because the submission changed or a moderator acted.
    decisions = {
        Record.Decision.APPROVE: "approved",
        Record.Decision.REJECT: "rejected",
        Record.Decision.MANUAL: "manual",
        Record.Decision.ERROR: "errors",
    }
    groups = (
        records.filter(created_at__range=(now - timedelta(days=7), now))
        .order_by()
        .values("target_type", "decision", "status", recent=Q(created_at__gte=now - timedelta(hours=24)))
        .annotate(total=Count("pk"), tokens=Sum("total_tokens"))
    )
    day, week = _empty(), _empty()
    types, outcomes = Counter(), Counter()
    for row in groups:
        count = row["total"]
        types[row["target_type"]] += count
        outcomes[row["decision"]] += count
        decision = decisions.get(row["decision"])
        status = row["status"]
        periods = (day, week) if row["recent"] else (week,)
        for totals in periods:
            totals["total"] += count
            totals["tokens"] += int(row["tokens"])
            if decision:
                totals[decision] += count
            if status == Record.Status.APPLIED and decision in ("approved", "rejected"):
                totals[f"applied_{decision}"] += count
            elif status == Record.Status.PENDING_REVIEW:
                totals["referred"] += count
            elif status == Record.Status.SKIPPED:
                totals["skipped"] += count

    # The live queue can include old work. Never bound it by the chart window.
    state = Record.RetryState
    waiting = Q(retry_state=state.QUEUED)
    active = records.filter(retry_state__in=(state.QUEUED, state.PROCESSING)).aggregate(
        queued=Count("pk", filter=waiting),
        due=Count("pk", filter=waiting & Q(next_retry_at__lte=now)),
        processing=Count("pk", filter=Q(retry_state=state.PROCESSING)),
    )
    return {
        "last_24h": day,
        "last_7d": week,
        "queue": active,
        "by_type": [{"target_type": key, "total": types[key]} for key in sorted(types)],
        "by_decision": [{"decision": key, "total": outcomes[key]} for key in sorted(outcomes)],
    }
