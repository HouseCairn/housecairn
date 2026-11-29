"""gunicorn's logger, with the secrets of `SECRET_ROUTES` masked in its two logs.

Used as `--logger-class=housecairn.core.gunicorn_logging.Logger` by the entrypoint. A format
string cannot do this: it prints the request line as received. Every text atom of the access
line is redacted, so a custom `--access-logformat` (`%(U)s`, `%(r)s`, `{referer}i`...) is
covered as well; the error log ("Error handling request <uri>" and its traceback) goes
through the same filter as the logs of the application.
"""

from typing import Any

from gunicorn.glogging import Logger as GunicornLogger

from housecairn.core.log_redaction import RedactSecrets, redact_atoms


class Logger(GunicornLogger):  # type: ignore[misc]
    def setup(self, cfg: Any) -> None:
        super().setup(cfg)
        for log in (self.error_log, self.access_log):
            for handler in log.handlers:
                if not any(isinstance(f, RedactSecrets) for f in handler.filters):
                    handler.addFilter(RedactSecrets())

    def atoms(self, resp: Any, req: Any, environ: Any, request_time: Any) -> dict[str, Any]:
        return redact_atoms(super().atoms(resp, req, environ, request_time))
