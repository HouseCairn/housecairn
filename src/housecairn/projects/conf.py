"""The setting of the preview of links, paired with its variable (docs/adr/0035, 0050).

The limits of a preview are constants of `projects.preview`, not settings. Added to
`housecairn.instance.registry` at the end of that module; like it, this module imports no
model, since `housecairn.settings` reads it before the database exists.
"""

from django.utils.translation import gettext_lazy as _

from housecairn.instance.registry import Kind, Section, Setting

SETTINGS: tuple[Setting, ...] = (
    Setting(
        "link_preview_enabled",
        "HOUSECAIRN_LINK_PREVIEW_ENABLED",
        "HOUSECAIRN_LINK_PREVIEW_ENABLED",
        Kind.BOOL,
        Section.PROJECTS,
        _("Preview of inspiration links"),
        _("The server then reads each linked page. Public addresses only."),
        False,
        detail=_(
            "Once, for its title and picture, just after the link is added to a project. "
            "Private networks and cloud metadata stay refused."
        ),
    ),
)
