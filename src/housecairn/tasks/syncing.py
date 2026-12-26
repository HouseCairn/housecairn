"""What of an attachment, a stock draw and an occurrence the sync API sends (docs/adr/0077,
0079, 0090, 0091, 0092)."""

from typing import Any

from housecairn.sync import files, rows
from housecairn.tasks.models import Attachment, Contractor, MaterialDraw, Occurrence


def attachment_file(attachment: Attachment) -> dict[str, Any]:
    """The file reference of an attachment, as ADR 0077 (need 10) writes it.

    As for a photo, a file a phone sent is named by the phone's id, an attachment made on the
    web by its own id, and the size, type and dimensions of the stored file go in the
    reference, not as fields.
    """
    return {"file": files.reference_of(attachment, files.HOLDERS["tasks.attachment"])}


def register() -> None:
    rows.register(
        Attachment,
        rows.Spec(
            skip=frozenset({"content_type", "size_bytes", "width", "height"}),
            virtual=attachment_file,
        ),
    )
    # The unit price a draw was taken at is the server's (docs/adr/0090): a phone that pushes
    # it is refused (`forbidden`), and the server sets it when the draw is made or comes back.
    # The phone reads it, for the real cost (docs/adr/0092).
    rows.register(MaterialDraw, rows.Spec(read_only=frozenset({"unit_price"})))
    # So is the plan an occurrence keeps when it is marked done (docs/adr/0091): set by the
    # server when it becomes done, on the web or by a push, and emptied when it is not; read
    # by the phone as well (docs/adr/0092).
    # Who takes a task in charge and the day of its appointment are kept by the server and
    # shown by the web and the API only; the protocol is unchanged (docs/adr/0110).
    rows.register(
        Occurrence,
        rows.Spec(
            skip=frozenset({"taken_by", "appointment_on"}),
            read_only=frozenset({"planned_labour", "planned_material"}),
        ),
    )
    # The verdict on a contractor stays on the server as well.
    rows.register(Contractor, rows.Spec(skip=frozenset({"standing"})))
