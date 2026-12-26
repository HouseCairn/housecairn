"""POST /api/v1/homes/<home_id>/readings/: a value read on the counter of a task by use.

For Home Assistant and any application that reads a counter (docs/adr/0113). A token with the
`events` scope is enough, as for an event: the application that sends readings reads nothing
of the home. A session, or a token with `events`, of a member who may write.
"""

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, generics, serializers, status
from rest_framework.request import Request
from rest_framework.response import Response

from housecairn.apitokens.models import Scope
from housecairn.homes.scoping import HomeScopedMixin
from housecairn.rooms.api import _validation
from housecairn.tasks import services, usage
from housecairn.tasks.models import (
    READING_KEY_MAX_LENGTH,
    USAGE_MAX,
    ReadingSource,
    Task,
    UsageReading,
)


def READING_FIELD(**kwargs: Any) -> serializers.DecimalField:  # noqa: N802 - a field factory
    """A counter value as the API takes it: a number from 0 to `USAGE_MAX`, two decimals."""
    return serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        max_value=USAGE_MAX,
        required=False,
        allow_null=True,
        **kwargs,
    )


class ReadingSerializer(serializers.Serializer[Any]):
    task = serializers.UUIDField(help_text="A task of the home that comes back by use.")
    value = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        max_value=USAGE_MAX,
        help_text="The value the counter shows now (hours, cycles...): it only goes up, or "
        "starts again from zero when the device resets it.",
    )
    taken_at = serializers.DateTimeField(
        required=False,
        help_text="When it was read, with its time zone; now by default. Not in the future, "
        "and not before the last reading of the task.",
    )
    key = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=READING_KEY_MAX_LENGTH,
        help_text="Chosen by the sender to make a retry safe: a reading sent again with the "
        "same key is answered 200 with the first one, and counted once.",
    )


class ReadingResultSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    task = serializers.UUIDField()
    value = serializers.DecimalField(max_digits=12, decimal_places=2)
    taken_at = serializers.DateTimeField()
    counted = serializers.DecimalField(
        max_digits=12, decimal_places=2, help_text="What this reading added to the use."
    )
    used = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        allow_null=True,
        help_text="The use of the open occurrence since the last time; null without one.",
    )
    threshold = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit = serializers.CharField()
    due_on = serializers.DateField(
        allow_null=True,
        help_text="The date of the open occurrence: today once the use reaches the threshold.",
    )
    created = serializers.BooleanField(help_text="False when the same reading had come before.")


def result_of(task: Task, recorded: usage.Recorded) -> dict[str, Any]:
    current = services.open_occurrence_of(task)
    reading: UsageReading = recorded.reading
    return {
        "id": reading.id,
        "task": task.id,
        "value": reading.value,
        "taken_at": reading.taken_at,
        "counted": reading.counted,
        "used": current.usage_used if current is not None else None,
        "threshold": task.usage_threshold,
        "unit": task.usage_unit,
        "due_on": current.due_on if current is not None else None,
        "created": recorded.created,
    }


class ReadingCreateView(HomeScopedMixin, generics.GenericAPIView[UsageReading]):
    serializer_class = ReadingSerializer
    token_scope = Scope.EVENTS

    @extend_schema(
        request=ReadingSerializer,
        responses={201: ReadingResultSerializer, 200: ReadingResultSerializer},
        description=(
            "Send the value of the counter of a task by use (docs/adr/0113). It adds to the use "
            "of the open occurrence what the counter went up by since the last reading, or its "
            "whole value after a reset; the first reading only starts the count. Once the use "
            "reaches the threshold of the task, the open occurrence is due today. 201 for a new "
            "reading, 200 for one already received (same `key`, or the same value at the same "
            "`taken_at`). 400 for a task that does not count use, a value out of range, a "
            "reading older than the last one, or a key sent again with another value. A token "
            "with the `events` scope is enough."
        ),
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        home = self.get_home()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        task = services.tasks_of(home).filter(id=data["task"]).first()
        if task is None:
            raise exceptions.NotFound("No task of this home has this id.")
        try:
            recorded = usage.record_reading(
                request.user,
                task,
                value=data["value"],
                taken_at=data.get("taken_at"),
                key=data.get("key", ""),
                source=ReadingSource.API,
            )
        except DjangoValidationError as exc:
            raise _validation(exc) from exc
        task.refresh_from_db()
        return Response(
            ReadingResultSerializer(result_of(task, recorded)).data,
            status=status.HTTP_201_CREATED if recorded.created else status.HTTP_200_OK,
        )
