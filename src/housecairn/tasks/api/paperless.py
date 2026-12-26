"""API v1 of the documents kept in Paperless-ngx (docs/adr/0114).

- `POST homes/<id>/paperless/webhook/`: what the workflow of Paperless sends, a document at
  a time. A token with the `events` scope is enough: Paperless reads nothing of the home.
- `GET`, `PUT` and `PATCH homes/<id>/paperless/`: whether the home receives them, and where
  Paperless is. Read by the members; changed by a manager signed in, never by a token.
- `homes/<id>/paperless-documents/`: the papers that are such documents, to list, read and
  take away.
"""

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, mixins, serializers, status, viewsets
from rest_framework.parsers import FormParser, JSONParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.reverse import reverse

from housecairn.accounts.api import PersonOnlyToChange
from housecairn.apitokens.authentication import CodedPermissionDenied
from housecairn.apitokens.models import Scope
from housecairn.homes.scoping import HomeScopedMixin
from housecairn.rooms.api import HomeResourceMixin, _uuid_param, _validation
from housecairn.tasks import paperless
from housecairn.tasks.models import (
    PAPERLESS_ID_MAX,
    PaperlessConnection,
    PaperlessDocument,
)


def _off() -> CodedPermissionDenied:
    return CodedPermissionDenied(
        "This home does not receive documents from Paperless-ngx: a manager turns it on "
        "in Advanced settings.",
        paperless.PAPERLESS_OFF,
    )


class DocumentNumberField(serializers.IntegerField):
    """A whole number, as text or as a number; never `true`, which Python counts as 1."""

    def to_internal_value(self, data: Any) -> int:
        if isinstance(data, bool):
            self.fail("invalid")
        return int(super().to_internal_value(data))


class WebhookSerializer(serializers.Serializer[Any]):
    """What the workflow sends, every value as text as Paperless writes it."""

    document = DocumentNumberField(
        min_value=1,
        max_value=PAPERLESS_ID_MAX,
        help_text="The number of the document in Paperless-ngx: `{{ doc_id }}`.",
    )
    target = serializers.CharField(
        max_length=paperless.TARGET_MAX_LENGTH,
        trim_whitespace=True,
        help_text="The address of the sheet of a piece of equipment or of the home, as the "
        "browser shows it, or the id of either; kept in a custom field of the document.",
    )
    title = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=1000,
        help_text="The title of the document, `{{ doc_title }}`; cut to 128 characters.",
    )
    kind = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=100,
        help_text="`invoice`, `manual`, `warranty`, `proof` or `other`; anything else is "
        "left unset.",
    )


class WebhookResultSerializer(serializers.Serializer[Any]):
    """The paper kept, and nothing of what it belongs to: an `events` token reads nothing."""

    id = serializers.UUIDField()
    document = serializers.IntegerField()
    created = serializers.BooleanField(help_text="False when the document had come before.")


class PaperlessWebhookView(HomeScopedMixin, generics.GenericAPIView[PaperlessDocument]):
    serializer_class = WebhookSerializer
    token_scope = Scope.EVENTS
    # Paperless sends its parameters as JSON or as a form; a file is never taken.
    parser_classes = [JSONParser, FormParser]

    @extend_schema(
        request=WebhookSerializer,
        responses={201: WebhookResultSerializer, 200: WebhookResultSerializer},
        description=(
            "Receive a document of Paperless-ngx as a paper of a piece of equipment or of the "
            "home (docs/adr/0114). Its number is kept, never the file. 201 for a new paper, "
            "200 for a document already received: its title, type and place follow what was "
            "sent. 400 for a number out of range, or a target that is not the sheet of a "
            "piece of equipment or of the home, of this home; 403 `paperless_off` while the "
            "home does not receive documents. A token with the `events` scope is enough."
        ),
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        home = self.get_home()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            received = paperless.receive(
                request.user,
                home,
                document=data["document"],
                target=data["target"],
                title=data.get("title", ""),
                kind=data.get("kind", ""),
            )
        except paperless.PaperlessOffError as exc:
            raise _off() from exc
        except DjangoValidationError as exc:
            raise _validation(exc) from exc
        result = {
            "id": received.document.id,
            "document": received.document.document,
            "created": received.created,
        }
        return Response(
            WebhookResultSerializer(result).data,
            status=status.HTTP_201_CREATED if received.created else status.HTTP_200_OK,
        )


class ConnectionSerializer(serializers.Serializer[Any]):
    enabled = serializers.BooleanField(
        help_text="Whether the home receives documents from Paperless-ngx; off by default."
    )
    url = serializers.CharField(
        allow_blank=True,
        max_length=300,
        help_text="The address of Paperless-ngx, which the papers link to; needed to turn on.",
    )
    webhook = serializers.CharField(
        read_only=True, help_text="The address the workflow of Paperless sends to."
    )


class PaperlessConnectionView(
    PersonOnlyToChange, HomeScopedMixin, generics.GenericAPIView[PaperlessConnection]
):
    serializer_class = ConnectionSerializer

    def _answer(self, request: Request, connection: PaperlessConnection | None) -> Response:
        home = self.get_home()
        data = {
            "enabled": bool(connection and connection.enabled),
            "url": connection.url if connection else "",
            "webhook": reverse(
                "api-v1:home-paperless-webhook", kwargs={"home_id": home.id}, request=request
            ),
        }
        return Response(ConnectionSerializer(data).data)

    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return self._answer(request, paperless.connection_of(self.get_home()))

    def put(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return self._change(request, partial=False)

    def patch(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return self._change(request, partial=True)

    def _change(self, request: Request, *, partial: bool) -> Response:
        home = self.get_home()
        serializer = self.get_serializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        before = paperless.connection_of(home)
        enabled = serializer.validated_data.get("enabled", bool(before and before.enabled))
        url = serializer.validated_data.get("url", before.url if before else "")
        try:
            connection = paperless.set_connection(request.user, home, enabled=enabled, url=url)
        except DjangoValidationError as exc:
            raise _validation(exc) from exc
        return self._answer(request, connection)


class PaperlessDocumentSerializer(serializers.ModelSerializer[PaperlessDocument]):
    link = serializers.SerializerMethodField(
        help_text="The page of the document in Paperless-ngx; empty without its address."
    )

    class Meta:
        model = PaperlessDocument
        fields = ["id", "item", "document", "title", "kind", "link", "created_at", "updated_at"]
        read_only_fields = fields

    def get_link(self, paper: PaperlessDocument) -> str:
        return paperless.document_url(self.context.get("connection"), paper)


class PaperlessDocumentViewSet(
    HomeResourceMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet[PaperlessDocument],
):
    """The papers that are documents of Paperless-ngx: received by the webhook only, and
    taken away here; the document itself stays in Paperless (docs/adr/0114)."""

    serializer_class = PaperlessDocumentSerializer
    queryset = PaperlessDocument.objects.none()
    lookup_field = "id"
    lookup_url_kwarg = "document_id"

    def get_queryset(self) -> models.QuerySet[PaperlessDocument]:
        rows = paperless.documents_of(self.get_home())
        item = _uuid_param(self.request, "item")
        if item is not None:
            rows = rows.filter(item_id=item)
        if self.request.query_params.get("home") == "true":
            rows = rows.filter(item__isnull=True)
        return rows

    def get_serializer_context(self) -> dict[str, Any]:
        context = super().get_serializer_context()
        if not getattr(self, "swagger_fake_view", False):
            context["connection"] = paperless.connection_of(self.get_home())
        return context

    @extend_schema(
        parameters=[
            OpenApiParameter("item", OpenApiTypes.UUID, description="Those of this equipment."),
            OpenApiParameter(
                "home", OpenApiTypes.BOOL, description="`true`: those of the home itself."
            ),
        ]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)

    def perform_destroy(self, instance: PaperlessDocument) -> None:
        paperless.delete_document(self.request.user, instance)
