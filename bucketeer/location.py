"""Storage location: On Premises or Cloud (AWS), Phase 6 (P6-8).

- **Global default** (admin, settings key `location` `{default: onprem|cloud}`, absent =
  `onprem`): `GET /api/admin/settings/location` -> `{default, configured, region,
  bucketPrefix, check: {ok, accountId, region, reason, checkedAt}|null}` (runs a fresh
  connection check when cloud is configured); `PUT {default}` -> the same. `cloud` is
  refused with 422 unless cloud is configured and a fresh check passes. Audited
  `admin.settings.location` (before/after) when changed.
- **Cloud for administrators only** (`cloudAdminsOnly` in the same setting, default off):
  when on, only administrators get Cloud (AWS) at all. `cloud_open_to(app, is_admin)` is
  the one check: for everyone else cloud is not available, so their location is On Premises,
  the switch and the cloud pages stay hidden, and the cloud endpoints answer 503.
- **Per user** (`user_profiles.location`, NULL = follow the default): the saved choice
  always applies. Advanced mode only decides whether the switch can be changed, so turning
  Advanced off keeps the location the user had.
  `view()` gives `/api/me` and `/api/profile` `{location (effective), locationChoice,
  defaultLocation, cloudAvailable}`. Cloud is effective only while `cloudAvailable`
  (configured and the last connection check passed); else on premises.

Later items (cloud buckets, keys, backups) read `effective_location`.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from .admin import Admin, Db, _audit
from .auth import current_user, require_admin

LOCATION_KEY = "location"
LOCATIONS = ("onprem", "cloud")
DEFAULT_LOCATION = "onprem"


def load_default_location(settings_store) -> str:
    stored = settings_store.get(LOCATION_KEY, None) or {}
    value = stored.get("default") if isinstance(stored, dict) else None
    return value if value in LOCATIONS else DEFAULT_LOCATION


def cloud_available(app) -> bool:
    cloud = getattr(app.state, "cloud", None)
    return cloud is not None and cloud.available


ADMINS_ONLY = "cloudAdminsOnly"


def load_cloud_admins_only(settings_store) -> bool:
    stored = settings_store.get(LOCATION_KEY, None) or {}
    return isinstance(stored, dict) and stored.get(ADMINS_ONLY) is True


def session_is_admin(request) -> bool:
    user = current_user(request)
    return bool(user and user.is_admin)


def cloud_open_to(app, is_admin: bool) -> bool:
    """Cloud is offered to this person: AWS is available and, while cloud is for
    administrators only, they are an administrator."""
    if not cloud_available(app):
        return False
    return is_admin or not load_cloud_admins_only(app.state.db.settings)


def effective_location(choice: str | None, default: str, available: bool) -> str:
    loc = choice if choice in LOCATIONS else default
    return loc if loc != "cloud" or available else "onprem"


def view(app, profile: dict, is_admin: bool) -> dict[str, Any]:
    """Location fields for /api/me and /api/profile (sync: one settings read)."""
    db = app.state.db
    default = load_default_location(db.settings)
    available = cloud_open_to(app, is_admin)
    return {
        "location": effective_location(profile.get("location"), default, available),
        "locationChoice": profile.get("location"),
        "defaultLocation": default,
        "cloudAvailable": available,
    }


# -- admin setting ---------------------------------------------------------------------

router = APIRouter(prefix="/admin/settings/location", tags=["admin-settings"],
                   dependencies=[Depends(require_admin)])


async def _admin_view(request: Request, db, check: dict | None = None) -> dict[str, Any]:
    cloud = request.app.state.cloud
    s = request.app.state.settings
    if cloud is not None and check is None:
        check = await cloud.check()
    return {
        "default": await db.run(load_default_location, db.settings),
        ADMINS_ONLY: await db.run(load_cloud_admins_only, db.settings),
        "configured": cloud is not None,
        "region": s.cloud_region,
        "bucketPrefix": s.cloud_bucket_prefix,
        "check": check,
    }


@router.get("")
async def get_location(request: Request, _a: Admin, db: Db):
    return await _admin_view(request, db)


@router.put("")
async def set_location(request: Request, body: Annotated[dict[str, Any], Body()],
                       admin: Admin, db: Db):
    value = body.get("default")
    if not set(body) <= {"default", ADMINS_ONLY} or "default" not in body \
            or value not in LOCATIONS:
        raise HTTPException(422, "default must be \"onprem\" or \"cloud\"")
    if ADMINS_ONLY in body and not isinstance(body[ADMINS_ONLY], bool):
        raise HTTPException(422, f"{ADMINS_ONLY} must be true or false")
    cloud = request.app.state.cloud
    check = None
    if value == "cloud":
        if cloud is None:
            raise HTTPException(422, "Cloud is not set up: set the CLOUD_* variables in "
                                     ".env first (see the admin guide).")
        check = await cloud.check()
        if not check["ok"]:
            raise HTTPException(422, f"The AWS connection check failed: {check['reason']}")
    before = await db.run(load_default_location, db.settings)
    before_admins = await db.run(load_cloud_admins_only, db.settings)
    after_admins = body.get(ADMINS_ONLY, before_admins)
    if value != before or after_admins != before_admins:
        await db.run(db.settings.set, LOCATION_KEY,
                     {"default": value, ADMINS_ONLY: after_admins}, admin.username)
        await _audit(db, admin, "admin.settings.location", "setting", LOCATION_KEY,
                     {"before": before, "after": value,
                      "cloudAdminsOnlyBefore": before_admins,
                      "cloudAdminsOnlyAfter": after_admins})
    return await _admin_view(request, db, check)
