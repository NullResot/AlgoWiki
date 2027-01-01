"""Lightweight training home and private, self-reported review progress."""

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Article, CompetitionCalendarEvent, CompetitionNotice, CompetitionPracticeLink,
    CompetitionPracticeLinkProposal, CompetitionScheduleEntry, PracticeProgress,
)
from .permissions import AuthenticatedAndNotBanned
from .practice_search import practice_title
from .serializers import CompetitionCalendarEventSerializer
from .throttles import PracticeProgressRateThrottle


class TrainingOverview(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        # Keep the public landing page independent of author and staff permissions.
        guides = (
            Article.objects.filter(
                status=Article.Status.PUBLISHED,
                category__is_visible=True,
                category__slug__in=("xcpc-stages", "milestones", "xcpc-training", "training"),
            )
            .order_by("display_order", "id")
            .values("id", "title", "category__slug")
        )
        upcoming = CompetitionCalendarEvent.objects.filter(
            end_time__gt=timezone.now()
        ).order_by("start_time", "source_site", "source_id")[:3]
        return Response({
            "guides": [
                {"id": row["id"], "title": row["title"], "category": row["category__slug"]}
                for row in guides
            ],
            "upcoming": CompetitionCalendarEventSerializer(upcoming, many=True).data,
        })


class ProgressSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="entry_id", read_only=True)
    year = serializers.IntegerField(source="entry.year", read_only=True)
    short_name = serializers.CharField(source="entry.short_name", read_only=True)
    display_name = serializers.SerializerMethodField()
    source_key = serializers.CharField(source="entry.source_key", read_only=True)

    def get_display_name(self, obj):
        return practice_title(obj.entry)

    class Meta:
        model = PracticeProgress
        fields = ("id", "source_key", "year", "short_name", "display_name", "status", "updated_at")
        read_only_fields = ("updated_at",)


class GuestProgressSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1, max_value=2**53 - 1)
    source_key = serializers.CharField(max_length=200)
    status = serializers.ChoiceField(choices=PracticeProgress.Status.choices)


class PracticeProgressList(APIView):
    permission_classes = [AuthenticatedAndNotBanned]

    def get_throttles(self):
        return [PracticeProgressRateThrottle()] if self.request.method == "POST" else []

    def get(self, request):
        rows = (
            PracticeProgress.objects.filter(user=request.user)
            .select_related("entry")
            .only("entry__year", "entry__short_name", "entry__official_name", "entry__source_key", "status", "updated_at")
            .order_by("-updated_at", "-pk")
        )
        return Response(ProgressSerializer(rows, many=True).data, headers={"Cache-Control": "private, no-store"})

    @transaction.atomic
    def post(self, request):
        """Explicit guest import. Preserve existing account progress, even across retries."""
        rows = GuestProgressSerializer(data=request.data, many=True, allow_empty=False, max_length=100)
        rows.is_valid(raise_exception=True)
        requested = {}
        for item in rows.validated_data:
            requested.setdefault(item["id"], item)
        pairs = CompetitionPracticeLink.objects.filter(pk__in=requested).values_list("pk", "source_key")
        valid = {pk for pk, key in pairs if key == requested[pk]["source_key"]}
        PracticeProgress.objects.bulk_create([
            PracticeProgress(user=request.user, entry_id=pk, status=requested[pk]["status"])
            for pk in reversed(requested) if pk in valid
        ], ignore_conflicts=True)
        confirmed = PracticeProgress.objects.filter(user=request.user, entry_id__in=valid)
        return Response({"confirmed": list(confirmed.values_list("entry_id", flat=True))})


class PracticeProgressUpdate(APIView):
    permission_classes = [AuthenticatedAndNotBanned]
    throttle_classes = [PracticeProgressRateThrottle]

    def post(self, request, pk):
        serializer = ProgressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = get_object_or_404(CompetitionPracticeLink, pk=pk)
        if "source_key" in request.data and request.data["source_key"] != entry.source_key:
            return Response({"detail": "这场比赛已更新，请刷新后重新选择。"}, status=409)
        progress, _ = PracticeProgress.objects.update_or_create(
            user=request.user,
            entry=entry,
            defaults={"status": serializer.validated_data["status"]},
        )
        return Response(ProgressSerializer(progress).data)

    def delete(self, request, pk):
        PracticeProgress.objects.filter(user=request.user, entry_id=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

class CompetitionHistory(APIView):
    """Own submissions only. No nested authors, drafts, or announcement bodies."""
    permission_classes = [AuthenticatedAndNotBanned]

    def get(self, request):
        practice = CompetitionPracticeLinkProposal.objects.filter(
            proposer=request.user
        ).order_by("-created_at", "-pk").values(
            "id", "proposed_year", "proposed_short_name", "proposed_official_name",
            "proposed_series", "proposed_stage", "status", "review_note", "reason",
        )
        notices = CompetitionNotice.objects.filter(
            created_by=request.user
        ).order_by("-updated_at", "-pk").values(
            "id", "title", "year", "series", "stage", "status", "review_note", "revision_of_id",
        )
        schedules = CompetitionScheduleEntry.objects.filter(
            created_by=request.user
        ).order_by("-updated_at", "-pk").values(
            "id", "competition_type", "event_date", "location", "status", "review_note",
        )
        return Response({
            "practice": list(practice), "notices": list(notices), "schedules": list(schedules)
        }, headers={"Cache-Control": "private, no-store"})
