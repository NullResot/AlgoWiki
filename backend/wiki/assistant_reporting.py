"""Aggregate assistant activity without reading messages, user identities or keys."""

from datetime import timedelta

from django.db.models import Case, Count, F, FilteredRelation, Q, Sum, Value, When
from django.utils import timezone

from .models import AssistantInteractionLog


BUILTIN_PROVIDER = "builtin"
NO_SOURCE_MODEL = "builtin-no-source"
_WINDOWS = ("last_24h", "last_7d")
_METRICS = (
    "requests", "success", "tokens", "direct", "clarifications", "model_with_usage",
    "unknown", "failures", "direct_ms", "model_with_usage_ms",
)


def _empty_counts():
    return {f"{window}_{metric}": 0 for window in _WINDOWS for metric in _METRICS}


def assistant_stats(configs, *, now=None):
    now = now or timezone.now()
    today = timezone.localdate(now)
    # Daily reservations follow the site's local date. They can include pending
    # or uncertain usage and must not be inferred from the rolling log totals.
    rows = configs.annotate(
        today_usage=FilteredRelation(
            "daily_usage_rows", condition=Q(daily_usage_rows__day=today)
        ),
    ).values(
        "id", "label", "assistant_name", "provider", "model_name",
        "is_enabled", "is_default",
        day_requests=F("today_usage__request_count"),
        day_tokens=F("today_usage__token_count"),
    )
    by_config = {}
    for row in rows:
        row.update(_empty_counts())
        row["day_requests"] = row["day_requests"] or 0
        row["day_tokens"] = row["day_tokens"] or 0
        by_config[row["id"]] = row

    # Failed requests may never have reached a provider. Older zero-token
    # successes have no reliable origin, even if the config names a model.
    kind = Case(
        When(success=False, then=Value("failures")),
        When(provider=BUILTIN_PROVIDER, model_name=NO_SOURCE_MODEL, then=Value("clarifications")),
        When(provider=BUILTIN_PROVIDER, then=Value("direct")),
        When(total_tokens__gt=0, then=Value("model_with_usage")),
        default=Value("unknown"),
    )
    groups = (
        AssistantInteractionLog.objects.filter(
            config_id__in=by_config.keys(),
            created_at__range=(now - timedelta(days=7), now),
        )
        .order_by()
        .values("config_id", kind=kind, recent=Q(created_at__gte=now - timedelta(hours=24)))
        .annotate(requests=Count("pk"), tokens=Sum("total_tokens"), elapsed=Sum("response_ms"))
    )
    totals = _empty_counts()
    for group in groups:
        name = group["kind"]
        windows = _WINDOWS if group["recent"] else ("last_7d",)
        for counts in (totals, by_config[group["config_id"]]):
            for window in windows:
                counts[f"{window}_requests"] += group["requests"]
                counts[f"{window}_tokens"] += int(group["tokens"])
                counts[f"{window}_{name}"] += group["requests"]
                if name != "failures":
                    counts[f"{window}_success"] += group["requests"]
                if name in ("direct", "model_with_usage"):
                    counts[f"{window}_{name}_ms"] += int(group["elapsed"])

    return {
        "totals": totals,
        "per_config": list(by_config.values()),
        "budget_day": today.isoformat(),
        "as_of": now.isoformat(),
    }
