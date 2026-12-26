"""API v1 of the logbook: the same PDF as the screen (docs/adr/0108)."""

from typing import Any

from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers
from rest_framework.request import Request
from rest_framework.views import APIView

from housecairn.homes.scoping import HomeScopedMixin
from housecairn.logbook import content, services
from housecairn.logbook.forms import FIRST_YEAR
from housecairn.logbook.usages import Damage, Usage
from housecairn.logbook.views import pdf_response
from housecairn.rooms import services as rooms
from housecairn.rooms.api import BinaryRenderer


class LogbookRequestSerializer(serializers.Serializer[Any]):
    usage = serializers.ChoiceField(choices=Usage.choices)
    personal = serializers.BooleanField(
        default=False,
        help_text="Include the names, contacts, amounts, notes and photos; left out by default.",
    )
    year = serializers.IntegerField(
        required=False, min_value=FIRST_YEAR, help_text="The year of a `year` logbook."
    )
    damage = serializers.ChoiceField(
        choices=Damage.choices,
        default=Damage.WATER,
        help_text="What happened, for a `claim`: it sets the deadline written at its top.",
    )
    room = serializers.UUIDField(required=False, help_text="The room a `claim` is about.")
    item = serializers.UUIDField(
        required=False, help_text="The item a `claim` is about; it wins over `room`."
    )

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if data["usage"] == Usage.YEAR:
            year = data.get("year")
            if year is None or year > timezone.localdate().year:
                raise serializers.ValidationError(
                    {"year": ["Give a year, this one at the latest."]}
                )
        return data


class LogbookView(HomeScopedMixin, APIView):
    """The logbook of a home as one PDF. Every member makes one, a view-only member included;
    a room or an item of another home is a 404."""

    renderer_classes = [BinaryRenderer]
    # Making the PDF reads the home; an archived home still makes one (docs/adr/0089).
    archived_home_writes = True

    @extend_schema(
        request=LogbookRequestSerializer,
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> HttpResponse:
        serializer = LogbookRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        home = self.get_home()
        room = item = None
        if data["usage"] == Usage.CLAIM:
            if data.get("item"):
                item = rooms.items_of(home).filter(id=data["item"]).first()
                if item is None:
                    raise exceptions.NotFound
            elif data.get("room"):
                room = rooms.rooms_of(home).filter(id=data["room"]).first()
                if room is None:
                    raise exceptions.NotFound
        options = content.Options(
            usage=data["usage"],
            personal=data["personal"],
            year=data.get("year") if data["usage"] == Usage.YEAR else None,
            room=room,
            item=item,
            damage=data["damage"] if data["usage"] == Usage.CLAIM else Damage.OTHER,
        )
        return pdf_response(services.make(request.user, home, options), options.usage)
