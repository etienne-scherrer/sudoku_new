import sentry_sdk
from sentry_sdk.integrations.argv import ArgvIntegration
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sentry_sdk.transport import Transport

# Since SDK 3 every category is collected unless turned off.
_OFF = {"mode": "off"}
_NO_PERSONAL_DATA = {
    "user_info": False,
    "cookies": _OFF,
    "http_headers": {"request": _OFF},
    "http_bodies": [],
    "url_query_params": _OFF,
    "stack_frame_variables": False,
}


def start_reporting(dsn: str | None, release: str | None, transport: Transport | None = None) -> bool:
    """Sends errors to GlitchTip: what broke and where in the code, nothing about the visitor."""
    if not dsn or not dsn.strip():
        return False
    sentry_sdk.init(
        dsn=dsn.strip(),
        release=release or None,
        transport=transport,
        data_collection=_NO_PERSONAL_DATA,
        max_breadcrumbs=0,
        auto_enabling_integrations=False,
        integrations=[StarletteIntegration(), FastApiIntegration()],
        disabled_integrations=[ArgvIntegration()],
    )
    sentry_sdk.set_tag("component", "api")
    return True
