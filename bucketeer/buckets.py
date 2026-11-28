"""Bucket API under /api/buckets: list, create, delete the signed-in user's buckets.

Every route uses `require_active_rgw_user` (uid only from the session; suspended
users get 403) and, being under the parent `/api` router, CSRF applies to mutations.
Names in URLs and responses are the user's own (short) names; the tenant of the
user's uid is added server-side (`tenant:name` in croit and SQLite). A name with `:`
or capitals never matches anything, so a user cannot address another tenant's bucket.

- `GET /api/buckets` -> `{buckets: [{name, tenant, createdAt|null, objects, bytes,
  quota: {enabled, maxSize, maxObjects}, versioning: off|enabled|suspended|null,
  budgetNumber|null, budgetMissing, tagPending, keyCount, quotaTiB|null, monthlyCost|null,
  nearFull}],
  product: {id, name, pricePerTiBMonth, currency, advertised, billedOn}}` (`keyCount`: live
  bucket keys; `quotaTiB` the bucket quota in whole TiB rounded up, null without a size
  limit; `monthlyCost` = quotaTiB x the product's price, `catalog.py`; `forecast` the
  growth forecast from the daily size readings, `forecast.py`, null when unknown;
  `nearFull`: the size is at least the admin's near-full percent of the size quota,
  `notices.py`).
  Only buckets croit lists for the
  user's uid. Read-only; it never changes state (see `reconcile`).
- `GET /api/buckets/options` -> `{naming: {prefix, hasPattern, hint}, placements: [...]
  (empty unless the user may choose), defaultPlacement, defaultBudgetNumber,
  budgetRequired, budgetExample, product, quota: {defaultTiB, maxTiB, weeklyLimitTiB,
  remainingTiB, nextReleaseAt, exempt}}` (limit fields null for administrators).
- `POST /api/buckets {name, budgetNumber, versioning (default true, Q7), objectLock,
  noncurrentDays (default 30, null = no rule), placement, quotaTiB (default: the admin's
  default bucket quota)}` -> 201 `{name, budgetNumber, versioning, objectLock, tagSynced,
  quotaTiB, quotaApplied, monthlyCost, warning?}`. The quota (1..100000 whole TiB) counts
  against the weekly increase limit (`bucket_quota.py`; checked before anything is created,
  409 `{detail, remainingTiB, freesUpAt}`; administrators exempt) and is set through the
  admin client right after the create; if that fails the bucket is kept, `quotaApplied` is
  false and a `warning` says to set it with "Change quota". Name: the admin
  naming rules (`policy_settings.validate_bucket_name`); a versioned new bucket gets the
  `bucketeer-expire-noncurrent` lifecycle rule (user's key; failure keeps the bucket and
  adds a `warning`; adopted buckets are not touched); budget number: required unless
  the session user is an admin (`budget.validate_budget_number`); placement: only from
  the admin-allowed list. The bucket is created through croit, the SQLite row written,
  and the managed tags (`bucket_facts`: budget, bucket, owner, owner email, creator,
  created, quota, product, location) set with the USER's own S3 key (`s3client`). If the
  tag call fails (or the quota is unreadable) the bucket is kept, the row gets
  `tag_synced = 0`, and the answer carries a `warning`; `POST /api/buckets/reconcile`
  (called by the UI when the list shows `tagPending`) retries those. Name taken anywhere
  in the cluster -> 409.
- `PUT /api/buckets/{name}/quota {quotaTiB}` -> `{name, quotaTiB, changed, monthlyCost,
  tagSynced, warning?}`: own bucket (croit-verified, 404 otherwise); an increase counts
  against the weekly limit (409 as above), a decrease always works; recorded in
  `quota_changes`, the `bucketeer-quota` tag updated, audit `bucket.quota` (oldTiB, newTiB).
- `POST /api/buckets/reconcile` -> `{synced: [...], pending: [...]}`: writes the managed
  tags for the user's rows with `tag_synced = 0`. A POST because it changes state.
- `DELETE /api/buckets/{name}` `{confirmName?}`: ownership is verified in croit's list for
  the user's uid (404 otherwise). EVERY delete (empty buckets too, owner 2026-11-25)
  answers 409 `{requiresConfirmation: true, objects, bytes}` (admin stats, 0 when empty)
  unless `confirmName` equals the bucket's short name exactly; then croit's confirmation
  handshake runs (`delete_bucket_and_data(user_confirmed=True)`: a plain delete first,
  the handshake only for a non-empty bucket) and all data goes.
- `PUT /api/buckets/{name}/versioning {enabled}` -> `{name, versioning, changed}`. Through
  croit's `PATCH /s3/buckets/{name}` (admin plane, `versioning` ENABLED / SUSPENDED), after
  ownership is verified in croit's list (404 otherwise). off -> enabled, enabled ->
  suspended, suspended -> enabled; versioning can never go back to off. Already in the
  requested state (including `enabled: false` on a never-versioned bucket) -> 200
  `changed: false`, no croit write. Suspending an object-lock bucket -> 409.
  The list also carries `objectLock: true|false|null` for versioned buckets (read with the
  user's own key; null = unknown).
A successful delete also revokes the bucket's bucket keys (`bucket_keys.py`): the answer
may carry `keysRevoked: n` and, if a key user could not be deleted, a `warning`.
With `ADMIN_BACKEND=rgw`, create and the versioning toggle use the S3 data plane with the
user's own key (`bucket_ops.py`).
Audited: `bucket.create`, `bucket.delete`, `bucket.tag_sync`, `bucket.versioning`
(before/after).
"""

import asyncio
import logging
import re
from typing import Annotated, Any

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from . import bucket_delete, bucket_facts, bucket_quota, catalog, forecast, notices, s3docs
from .admin import croit_http_error
from .auth import SessionUser, require_user
from .bucket_ops import S3OpError, http_error, ops_for
from .budget import BudgetNumberError, budget_example, validate_budget_number
from .croit import (
    CroitClient,
    CroitClientError,
    CroitError,
    CroitTaskError,
    CroitTaskFailed,
    CroitWarning,
)
from .policy_settings import (
    load_naming,
    load_placement,
    placement_names,
    placement_options,
    rgw_placement_ids,
    suggest_prefix,
    validate_bucket_name,
)
from .profile import require_default_budget
from .rgw_admin import RgwAdminUnsupported
from .rgw_user import RgwAccount, require_active_rgw_user, split_uid

log = logging.getLogger("bucketeer.buckets")

BUDGET_TAG = bucket_facts.BUDGET
VERSIONING_LOOKUPS = 100  # buckets per list whose versioning state is fetched
_SHORT_NAME = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]\Z")

router = APIRouter(prefix="/buckets", tags=["buckets"])  # mounted under /api

Account = Annotated[RgwAccount, Depends(require_active_rgw_user)]
User = Annotated[SessionUser, Depends(require_user)]


class CreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=256)
    budgetNumber: str | None = Field(default=None, max_length=4096)
    versioning: bool = True  # Q7: on unless the user unticks it
    objectLock: bool = False
    noncurrentDays: StrictInt | None = 30  # null: no cleanup rule
    placement: str | None = Field(default=None, max_length=256)
    quotaTiB: StrictInt | None = None  # null: the admin's default bucket quota


class QuotaBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quotaTiB: StrictInt


class BudgetBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    budgetNumber: str | None = Field(max_length=4096)


class VersioningBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class DeleteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmName: str | None = Field(default=None, max_length=256)


# -- helpers ---------------------------------------------------------------------


def _user_lock(request: Request, uid: str) -> asyncio.Lock:
    """One lock per uid, so two creates by the same user cannot overwrite each other's row."""
    state = request.app.state
    if not hasattr(state, "bucket_locks"):
        state.bucket_locks = {}
    return state.bucket_locks.setdefault(uid, asyncio.Lock())


def _full(uid: str, name: str) -> str:
    tenant, _ = split_uid(uid)
    return f"{tenant}:{name}" if tenant else name


def _short(full: str) -> str:
    return full.partition(":")[2] or full


def _own_name(name: str) -> str:
    if not _SHORT_NAME.match(name):
        raise HTTPException(404, "Bucket not found.")
    return name


def _usage(b: dict) -> tuple[int, int]:
    u = b.get("usageSum") or {}
    return int(u.get("numObjects") or 0), int(u.get("size") or 0)


def _quota(q: dict | None) -> dict[str, Any]:
    q = q or {}

    def bound(v: Any) -> int | None:
        return int(v) if isinstance(v, int | float) and v > 0 else None

    return {"enabled": bool(q.get("enabled")), "maxSize": bound(q.get("maxSize")),
            "maxObjects": bound(q.get("maxObjects"))}


def _api_error(e: CroitClientError) -> HTTPException:
    """The HTTP answer for a failed admin or S3 operation (S3 ones carry their own text)."""
    return (http_error(e) if isinstance(e, S3OpError) else None) or croit_http_error(e)


async def _own_buckets(croit: CroitClient, uid: str) -> list[dict]:
    """The buckets croit says the user owns (the ownership source of truth)."""
    try:
        rows = await croit.list_user_buckets(uid)
    except CroitClientError as e:
        raise croit_http_error(e) from None
    return [b for b in rows or [] if isinstance(b, dict) and b.get("owner") == uid]


async def _audit(request: Request, actor: str, action: str, target: str, **details):
    db = request.app.state.db
    await db.run(db.audit.add, actor, action, "bucket", target, details)


async def _audit_unsure(request: Request, actor: str, action: str, target: str, acct,
                        exc: Exception, **details) -> None:
    """Audit a failed croit mutation whose outcome is unknown (timeout, failed task, croit
    down, 5xx): the bucket may or may not have changed. A plain refusal (croit 4xx) changed
    nothing and is not audited. Never raises."""
    if isinstance(exc, RgwAdminUnsupported):
        return  # the backend cannot do this at all: a definite no-op
    request.app.state.croit.invalidate_lists()  # the change may have happened
    if isinstance(exc, CroitError) and exc.status < 500:
        return
    try:
        await _audit(request, actor, action, target, uid=acct.uid,
                     error=type(exc).__name__, **details)
    except Exception:
        log.exception("could not audit %s for %s", action, target)


def _write_noncurrent_rule(s3, bucket: str, days: int) -> None:
    rule = s3docs.expire_noncurrent_rule(days)
    s3docs.update_bucket_lifecycle(s3, bucket, lambda cfg: s3docs.upsert_rules(cfg, [rule]))


async def _try_noncurrent_rule(request: Request, uid: str, short: str, days: int) -> bool:
    try:
        await request.app.state.s3.call(uid, _write_noncurrent_rule, short, days)
        return True
    except HTTPException as e:
        log.warning("noncurrent rule not written for %s: %s", short, e.detail)
    except Exception as e:  # the bucket stays; the user can set the rule under Lifecycle
        log.warning("noncurrent rule not written for %s: %s", short, type(e).__name__)
    return False


async def _try_tag(request: Request, uid: str, full: str, user: SessionUser,
                   **over: Any) -> bool:
    """Write the bucket's managed tags (`bucket_facts`) with the user's own key. The session
    user is the owner here, so their AD mail is the owner's. False = retry later."""
    ok, _ = await bucket_facts.sync(request.app, uid, full, owner_email=user.email,
                                    creator=user.username, **over)
    return ok


def _object_lock_on(s3, bucket: str) -> bool:
    """Whether the bucket has object lock (sync, user's own client)."""
    try:
        cfg = s3.get_object_lock_configuration(Bucket=bucket)
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") in (
                "ObjectLockConfigurationNotFoundError", "NoSuchObjectLockConfiguration"):
            return False
        raise
    return (cfg.get("ObjectLockConfiguration") or {}).get("ObjectLockEnabled") == "Enabled"


_STATES = {"OFF": "off", "ENABLED": "enabled", "SUSPENDED": "suspended"}


def _task_failure(e: CroitTaskError, what: str) -> HTTPException:
    """croit's task output is free-form (hosts, commands, other tenants' names): it goes
    to the server log only, never into the response."""
    if isinstance(e, CroitTaskFailed):
        log.warning("croit task %s failed (%s): state=%s status=%s output=%r", e.task_id, what,
                    e.state, e.status_code, e.output_tail.strip()[-500:])
        return HTTPException(502, f"croit could not {what}. Try again or ask an administrator.")
    log.warning("croit task %s did not finish in time (%s)", e.task_id, what)
    return HTTPException(502, f"croit did not finish the task to {what} in time. "
                              "Check the list and try again.")


async def _placement_view(request: Request) -> dict[str, Any]:
    db, croit = request.app.state.db, request.app.state.croit
    rules = await db.run(load_placement, db.settings)
    if getattr(croit, "backend", "croit") == "rgw":  # the admin's own list; nothing to ask
        usable, invalid = rgw_placement_ids(rules)
        if invalid:
            log.warning("ignoring %d stored placement id(s) with an invalid format", len(invalid))
        return placement_options(rules, None, usable)
    try:
        resp = await croit.list_placements()
    except CroitClientError:
        # croit's list is unreadable: no choice, but the admin's configured default still applies
        return {"default": rules.get("default"), "choices": [], "userChoice": False}
    return placement_options(rules, (resp or {}).get("defaultPlacementRule"),
                             placement_names((resp or {}).get("placements") or []))


async def _product(request: Request) -> dict:
    """The catalog product of the user's buckets (on premises: Tier-3-S3)."""
    db = request.app.state.db
    return catalog.product_for(await db.run(catalog.load_catalog, db), "onprem")


def _limit_response(e: bucket_quota.LimitExceeded) -> JSONResponse:
    return JSONResponse(status_code=409, content=e.body())


# -- list / options --------------------------------------------------------------


@router.get("")
async def list_buckets(request: Request, acct: Account):
    croit, db = request.app.state.croit, request.app.state.db
    rows = await _own_buckets(croit, acct.uid)
    product = await _product(request)
    near = (await db.run(notices.load_settings, db.settings))["nearFullPercent"]
    meta = {m["name"]: m for m in await db.run(db.buckets.list, acct.uid)}
    key_counts: dict[str, int] = {}
    for k in await db.run(db.bucket_keys.list, acct.username):
        key_counts[k["bucket_name"]] = key_counts.get(k["bucket_name"], 0) + 1
    sem = asyncio.Semaphore(8)

    async def versioning(b: dict) -> str | None:
        if b.get("versioning") in _STATES:  # the rgw listing carries it: no extra call
            return _STATES[b["versioning"]]
        async with sem:
            try:
                state = (await croit.get_bucket(b["bucket"], owner=acct.uid)).get("versioning")
            except (CroitClientError, AttributeError):
                return None
        return {"OFF": "off", "ENABLED": "enabled", "SUSPENDED": "suspended"}.get(state)

    async def locked(b: dict, state: str | None) -> bool | None:
        if state not in ("enabled", "suspended"):
            return False  # object lock requires versioning
        if isinstance(b.get("objectLock"), bool):  # carried by the rgw listing
            return b["objectLock"]
        async with sem:
            try:
                return await request.app.state.s3.call(
                    acct.uid, _object_lock_on, _short(b["bucket"]))
            except Exception:
                return None

    rows.sort(key=lambda b: str(b.get("bucket", "")).lower())
    states = await asyncio.gather(*(versioning(b) for b in rows[:VERSIONING_LOOKUPS]))
    locks = await asyncio.gather(*(locked(b, s) for b, s in zip(rows, states, strict=False)))
    quotas = {b.get("bucket") or "": _quota(b.get("bucket_quota")) for b in rows}
    forecasts = await forecast.for_buckets(request.app, {  # growth forecast, one query
        name: q["maxSize"] if q["enabled"] else None for name, q in quotas.items()})
    out = []
    for i, b in enumerate(rows):
        full = b.get("bucket") or ""
        m = meta.get(full)
        objects, size = _usage(b)
        budget = (m or {}).get("budget_number")
        tib = bucket_quota.quota_tib(b.get("bucket_quota"))
        out.append({
            "name": _short(full),
            "tenant": b.get("tenant") or "",
            "createdAt": (m or {}).get("created_at") if (m or {}).get("creation_known", 1)
            else None,
            "objects": objects,
            "bytes": size,
            "quota": _quota(b.get("bucket_quota")),
            "versioning": states[i] if i < len(states) else None,
            "objectLock": locks[i] if i < len(locks) else None,
            "budgetNumber": budget,
            "budgetMissing": budget is None,
            "keyCount": key_counts.get(full, 0),
            "tagPending": bool(m and not m.get("tag_synced", 1)),
            "quotaTiB": tib,
            "monthlyCost": catalog.monthly_cost(product, tib),
            "forecast": forecasts.get(full),
            "nearFull": notices.near_full(b, near),
        })
    return {"buckets": out, "product": catalog.public(product),
            "profile": request.app.state.settings.s3_profile_name}


def _cloud_reserved_prefix(request: Request) -> str:
    """CLOUD_BUCKET_PREFIX when cloud is configured, else "": new on-prem names may not
    start with it."""
    s = request.app.state.settings
    return s.cloud_bucket_prefix if getattr(s, "cloud_configured", False) else ""


@router.get("/options")
async def options(request: Request, acct: Account, user: User):
    db = request.app.state.db
    naming = await db.run(load_naming, db.settings)
    prefix = suggest_prefix(acct.username, naming)
    pattern = bool(naming.get("pattern"))
    hint = "3-63 lowercase letters, digits and hyphens."
    if prefix:
        hint = f"Starts with \"{prefix}\". " + hint
    if pattern:
        hint += " Must also match the format set by your administrators."
    reserved = _cloud_reserved_prefix(request)
    if reserved:
        hint += f" May not start with \"{reserved}\" (cloud buckets)."
    place = await _placement_view(request)
    profile = await db.run(db.profiles.get, acct.username)
    example = await db.run(budget_example, db.settings)
    return {
        "naming": {"prefix": prefix, "hasPattern": pattern, "hint": hint},
        "placements": place["choices"] if place["userChoice"] else [],
        "defaultPlacement": place["default"],
        "defaultBudgetNumber": profile["default_budget_number"],
        "budgetRequired": not user.is_admin,
        "budgetExample": example,
        "product": catalog.public(await _product(request)),
        "quota": await bucket_quota.summary(request.app, user.username, exempt=user.is_admin),
    }


# -- create ----------------------------------------------------------------------


@router.post("", status_code=201, dependencies=[Depends(require_default_budget)])
async def create_bucket(body: CreateBody, request: Request, acct: Account, user: User):
    croit: CroitClient = request.app.state.croit
    db = request.app.state.db
    name = body.name

    rules = await db.run(load_naming, db.settings)
    problems = await asyncio.to_thread(validate_bucket_name, name, acct.username, rules)
    if problems:
        raise HTTPException(422, " ".join(problems))
    reserved = _cloud_reserved_prefix(request)
    if reserved and name.startswith(reserved):
        # cloud bucket rows share the `buckets` table (primary key: the name)
        raise HTTPException(422, f"Names starting with \"{reserved}\" are reserved for cloud "
                                 "buckets. Choose another name.")

    try:
        budget = await asyncio.to_thread(validate_budget_number, body.budgetNumber, db.settings)
    except BudgetNumberError as e:
        raise HTTPException(422, str(e)) from None
    if budget is None and not user.is_admin:
        raise HTTPException(422, "Enter a budget number for this bucket.")

    place = await _placement_view(request)
    placement = body.placement or None
    if placement is not None and placement != place["default"] and not (
        place["userChoice"] and placement in place["choices"]
    ):
        raise HTTPException(422, "That placement is not available to you.")
    placement = placement or place["default"]

    if body.quotaTiB is None:
        quota_tib = (await db.run(bucket_quota.load_settings, db.settings))["defaultQuotaTiB"]
    else:
        try:
            quota_tib = bucket_quota.check_tib(body.quotaTiB)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None

    if body.noncurrentDays is not None:
        try:
            s3docs.expire_noncurrent_rule(body.noncurrentDays)
        except s3docs.S3DocError as e:
            raise HTTPException(422, str(e)) from None

    full = _full(acct.uid, name)
    taken = ("A bucket with this name already exists. "
             "Bucket names are unique across the whole storage system.")

    async def existing() -> dict | None:
        croit.invalidate_lists()  # never judge ownership by a cached listing
        return next((b for b in await croit.list_buckets() or [] if b.get("bucket") == full), None)

    async def own_unrecorded() -> bool:
        """The existing bucket is the user's own (per croit) and has no SQLite row at all."""
        found = await existing()
        if found is None or found.get("owner") != acct.uid:
            return False
        return await db.run(db.buckets.get, full, "onprem") is None

    adopted = False
    ops = ops_for(croit, request.app.state.settings)
    versioned = body.versioning or body.objectLock
    old_tib = None
    async with _user_lock(request, acct.uid):  # also serialises the weekly quota limit
        created = None
        try:
            found = await existing()
            if found is not None:
                # e.g. an earlier create timed out after croit made the bucket: finish it
                if not await own_unrecorded():
                    if found.get("owner") == acct.uid:
                        raise HTTPException(409, "You already own this bucket.")
                    raise HTTPException(409, taken)
                adopted = True
                old_tib = bucket_quota.quota_tib(found.get("bucket_quota"))
            try:
                await bucket_quota.guard(request.app, user.username,
                                         quota_tib - (old_tib or 0), exempt=user.is_admin)
            except bucket_quota.LimitExceeded as e:
                return _limit_response(e)
            if found is None:
                try:
                    created = await ops.create(
                        request, acct, name, versioned=body.versioning or body.objectLock,
                        object_lock=body.objectLock, placement=placement)
                    versioned = created.versioned
                except CroitError as e:
                    if e.status != 409 or not await own_unrecorded():
                        raise
                    adopted = True  # lost a race with our own earlier request
        except HTTPException:
            raise
        except CroitError as e:
            if e.status == 409:
                row = await db.run(db.buckets.get, full, "onprem")
                if row is not None and row.get("owner_uid") == acct.uid:
                    raise HTTPException(409, "You already own this bucket.") from None
                raise HTTPException(409, taken) from None
            await _audit_unsure(request, user.username, "bucket.create_failed", full, acct, e)
            raise _api_error(e) from None
        except CroitTaskError as e:
            await _audit_unsure(request, user.username, "bucket.create_failed", full, acct, e)
            raise _task_failure(e, "create the bucket") from None
        except CroitClientError as e:
            await _audit_unsure(request, user.username, "bucket.create_failed", full, acct, e)
            raise _api_error(e) from None

        croit.invalidate_lists()  # the bucket now exists (S3-side creates bypass Admin Ops)
        quota_ok = True
        if old_tib != quota_tib:
            try:
                await bucket_quota.apply(croit, full, quota_tib)
            except CroitClientError as e:
                log.warning("quota of new bucket %s not set: %s", full, type(e).__name__)
                quota_ok = False
            croit.invalidate_lists()
            if quota_ok:
                await bucket_quota.record(request.app, username=user.username, uid=acct.uid,
                                          full=full, old=old_tib, new=quota_tib,
                                          actor=user.username, counted=not user.is_admin)
        recorded = True
        try:
            await db.run(db.buckets.delete, full, "onprem")  # a leftover row of an earlier bucket
            await db.run(db.buckets.create, full, acct.uid, budget, user.username,
                         False)  # tag_synced stays 0 until the tags are written
        except Exception:
            log.exception("could not record bucket %s in SQLite", full)
            recorded = False
        # without a row the budget comes from the request (the tags hold the record)
        tag_ok = await _try_tag(request, acct.uid, full, user,
                                **({} if recorded else {"budget": budget}))
        if tag_ok and recorded:
            try:
                await db.run(db.buckets.set_tag_synced, full, True)
            except Exception:
                log.exception("could not mark the tags of %s as synced", full)
                tag_ok = False
        # Adopted buckets keep whatever lifecycle they have: we did not create them, so
        # we neither enable versioning nor add a rule.
        rule_days = body.noncurrentDays if (versioned and not adopted) else None
        rule_ok = None
        if rule_days is not None:
            rule_ok = await _try_noncurrent_rule(request, acct.uid, name, rule_days)
        try:
            await _audit(request, user.username, "bucket.create", full, uid=acct.uid,
                         budget=budget, versioning=versioned,
                         noncurrentDays=rule_days, noncurrentRuleApplied=rule_ok,
                         objectLock=body.objectLock, tagSynced=tag_ok,
                         versioningApplied=None if (created is None or adopted)
                         else created.applied,
                         placement=None if adopted else placement,
                         quotaTiB=quota_tib, quotaApplied=quota_ok,
                         recorded=recorded, adopted=adopted)
        except Exception:
            log.exception("could not audit the creation of %s", full)
    out: dict[str, Any] = {
        "name": name, "budgetNumber": budget,
        "versioning": "enabled" if versioned else "off",
        "objectLock": body.objectLock, "tagSynced": tag_ok,
        "quotaTiB": quota_tib if quota_ok else old_tib, "quotaApplied": quota_ok,
        "monthlyCost": catalog.monthly_cost(await _product(request),
                                            quota_tib if quota_ok else old_tib),
    }
    if adopted:
        out["adopted"] = True
        out["note"] = ("This bucket already existed and is yours, so its budget number was "
                       "recorded now. Versioning and object lock were not changed.")
        out["versioning"] = None
        out["objectLock"] = None
    elif created is not None and created.applied is None and versioned is False:
        out["versioning"] = None  # unknown: the warning says so
    warnings = []
    if not recorded:
        warnings.append("The bucket was created, but Bucketeer could not record it. "
                        "Ask an administrator to check the budget number.")
    elif not tag_ok:
        warnings.append("The bucket was created, but its budget number could not be saved "
                        "as a bucket tag yet. It will be retried automatically.")
    if created is not None and created.warning:
        warnings.append(created.warning)
    if not quota_ok:
        warnings.append("The bucket was created, but its quota could not be set yet. "
                        "Set it with \"Change quota\" in the bucket's More menu.")
    if rule_ok is False:
        warnings.append("Versioning is on but the old-version cleanup rule could not be set. "
                        "Set it under Lifecycle.")
    if warnings:
        out["warning"] = " ".join(warnings)
    return out


# -- reconcile -------------------------------------------------------------------


@router.post("/reconcile")
async def reconcile(request: Request, acct: Account, user: User):
    croit, db = request.app.state.croit, request.app.state.db
    existing = {b.get("bucket") for b in await _own_buckets(croit, acct.uid)}
    todo = [m for m in await db.run(db.buckets.list, acct.uid)
            if not m["tag_synced"] and m["name"] in existing]
    synced, pending = [], []
    async with _user_lock(request, acct.uid):  # a concurrent budget edit must not be overwritten
        for m in todo:
            m = await db.run(db.buckets.get, m["name"], "onprem")  # fresh row: it may have changed
            if m is None or m["tag_synced"]:
                continue
            short = _short(m["name"])
            if await _try_tag(request, acct.uid, m["name"], user):
                await db.run(db.buckets.set_tag_synced, m["name"], True)
                await _audit(request, user.username, "bucket.tag_sync", m["name"], uid=acct.uid)
                synced.append(short)
            else:
                pending.append(short)
    return {"synced": synced, "pending": pending}


# -- budget number edit ------------------------------------------------------------


@router.put("/{name}/budget")
async def set_budget(name: str, body: BudgetBody, request: Request, acct: Account, user: User):
    """Change the budget number of an own bucket: SQLite row, then the managed tag (a failed
    tag write leaves `tag_synced = 0` and a warning; reconcile retries). Only administrators
    may clear it. Audit `bucket.budget` with old and new value, only when it changed."""
    db = request.app.state.db
    short = _own_name(name)
    full = _full(acct.uid, short)
    try:
        budget = await asyncio.to_thread(validate_budget_number, body.budgetNumber, db.settings)
    except BudgetNumberError as e:
        raise HTTPException(422, str(e)) from None
    if budget is None and not user.is_admin:
        raise HTTPException(422, "Enter a budget number for this bucket.")
    async with _user_lock(request, acct.uid):
        if not any(b.get("bucket") == full
                   for b in await _own_buckets(request.app.state.croit, acct.uid)):
            raise HTTPException(404, "Bucket not found.")
        row = await db.run(db.buckets.get, full, "onprem")
        old = (row or {}).get("budget_number")
        if row is not None and old == budget and row["tag_synced"]:
            return {"name": short, "budgetNumber": budget, "changed": False, "tagSynced": True}
        if row is None and await db.run(db.buckets.get, full) is not None:
            # an older on-prem bucket named like a cloud bucket: the name is the primary key
            raise HTTPException(409, "A cloud bucket has the same name, so this bucket's "
                                     "budget number can't be recorded. Ask an administrator.")
        if row is None:
            # a bucket older than this row: its creator and creation date are unknown here,
            # so neither is recorded nor written as a tag (whatever the bucket has stays)
            await db.run(db.buckets.create, full, acct.uid, budget, None, False,
                         creation_known=False)
        else:
            await db.run(db.buckets.set_budget_number, full, budget)
            await db.run(db.buckets.set_tag_synced, full, False)
        ok = await _try_tag(request, acct.uid, full, user)
        if ok:
            try:
                await db.run(db.buckets.set_tag_synced, full, True)
            except Exception:
                log.exception("could not mark the tags of %s as synced", full)
                ok = False
    if old != budget:
        await _audit(request, user.username, "bucket.budget", full, uid=acct.uid,
                     old=old, new=budget, tag_synced=ok)
    out: dict[str, Any] = {"name": short, "budgetNumber": budget, "changed": old != budget,
                           "tagSynced": ok}
    if not ok:
        out["warning"] = ("The budget number was saved, but the bucket tag could not be updated "
                          "yet. It will be retried automatically.")
    return out


# -- bucket quota ------------------------------------------------------------------


@router.put("/{name}/quota")
async def set_quota(name: str, body: QuotaBody, request: Request, acct: Account, user: User):
    """Change the quota of an own bucket (whole TiB). Increases count against the weekly
    limit (administrators exempt); decreases always work. Audit `bucket.quota`."""
    croit: CroitClient = request.app.state.croit
    short = _own_name(name)
    full = _full(acct.uid, short)
    try:
        new = bucket_quota.check_tib(body.quotaTiB)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    product = await _product(request)
    async with _user_lock(request, acct.uid):  # one check-and-record at a time per owner
        bucket = next((b for b in await _own_buckets(croit, acct.uid)
                       if b.get("bucket") == full), None)
        if bucket is None:
            raise HTTPException(404, "Bucket not found.")
        old = bucket_quota.quota_tib(bucket.get("bucket_quota"))
        q = bucket.get("bucket_quota") or {}
        exact = q.get("enabled") and q.get("maxSize") == new * bucket_quota.TIB
        if old == new and exact:
            return {"name": short, "quotaTiB": new, "changed": False,
                    "monthlyCost": catalog.monthly_cost(product, new), "tagSynced": True}
        try:
            await bucket_quota.guard(request.app, user.username, new - (old or 0),
                                     exempt=user.is_admin)
        except bucket_quota.LimitExceeded as e:
            return _limit_response(e)
        try:
            await bucket_quota.apply(croit, full, new)
        except CroitClientError as e:
            croit.invalidate_lists()
            raise _api_error(e) from None
        croit.invalidate_lists()
        await bucket_quota.record(request.app, username=user.username, uid=acct.uid, full=full,
                                  old=old, new=new, actor=user.username,
                                  counted=not user.is_admin)
        ok = await _try_tag(request, acct.uid, full, user)
        try:
            await request.app.state.db.run(request.app.state.db.buckets.set_tag_synced, full, ok)
        except Exception:
            log.exception("could not record the tag state of %s", full)
        await _audit(request, user.username, "bucket.quota", full, uid=acct.uid,
                     oldTiB=old, newTiB=new, tagSynced=ok)
    out: dict[str, Any] = {"name": short, "quotaTiB": new, "changed": True,
                           "monthlyCost": catalog.monthly_cost(product, new), "tagSynced": ok}
    if not ok:
        out["warning"] = ("The quota was changed, but the bucket's quota tag could not be "
                          "updated yet. It will be retried automatically.")
    return out


# -- versioning ------------------------------------------------------------------


@router.put("/{name}/versioning")
async def set_versioning(name: str, body: VersioningBody, request: Request, acct: Account,
                         user: User):
    croit: CroitClient = request.app.state.croit
    short = _own_name(name)
    full = _full(acct.uid, short)
    async with _user_lock(request, acct.uid):
        if next((b for b in await _own_buckets(croit, acct.uid)
                 if b.get("bucket") == full), None) is None:
            raise HTTPException(404, "Bucket not found.")
        try:
            before = _STATES.get((await croit.get_bucket(full, owner=acct.uid)).get("versioning"))
        except CroitClientError as e:
            raise croit_http_error(e) from None
        except AttributeError:
            before = None
        if before is None:
            raise HTTPException(502, "Could not read the versioning state of this bucket.")
        target = "enabled" if body.enabled else ("off" if before == "off" else "suspended")
        if target == before:
            return {"name": short, "versioning": before, "changed": False}
        if target == "suspended":
            try:
                locked = await request.app.state.s3.call(acct.uid, _object_lock_on, short)
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(502, "Could not check whether this bucket has object "
                                         "lock. Try again.") from None
            if locked:
                raise HTTPException(409, "This bucket has object lock, so versioning cannot be "
                                         "paused.")
        try:
            await ops_for(croit, request.app.state.settings).set_versioning(
                request, acct, full, short, target)
        except CroitClientError as e:
            await _audit_unsure(request, user.username, "bucket.versioning_failed", full, acct,
                                e, before=before, wanted=target)
            raise _api_error(e) from None
        croit.invalidate_lists()  # the S3-side change bypassed Admin Ops
        try:
            after = _STATES.get((await croit.get_bucket(full, owner=acct.uid)).get("versioning"))
        except Exception:
            after = target
        await _audit(request, user.username, "bucket.versioning", full, uid=acct.uid,
                     before=before, after=after)
    return {"name": short, "versioning": after, "changed": True}


# -- delete ----------------------------------------------------------------------


@router.delete("/{name}")
async def delete_bucket(name: str, request: Request, acct: Account, user: User,
                        body: DeleteBody | None = None):
    croit: CroitClient = request.app.state.croit
    db = request.app.state.db
    short = _own_name(name)
    full = _full(acct.uid, short)
    bucket = next((b for b in await _own_buckets(croit, acct.uid)
                   if b.get("bucket") == full), None)
    if bucket is None:
        raise HTTPException(404, "Bucket not found.")
    objects, size = _usage(bucket)
    confirmed = body is not None and body.confirmName == short
    if bucket_delete.uses_jobs(request.app):  # rgw: empty through S3 as a background job
        return await bucket_delete.delete_on_rgw(request, acct, user, full, short, objects,
                                                 size, confirmed)
    if not confirmed:  # every delete needs the typed name, empty buckets too
        return bucket_delete.confirmation(objects, size)
    try:
        task = await croit.delete_bucket_and_data(full, user_confirmed=True)
        await croit.wait_for_task(task)
    except CroitWarning:
        return JSONResponse(status_code=409, content={
            "detail": "This bucket still contains data. Type its name to delete it and "
                      "everything in it.",
            "requiresConfirmation": True, "objects": objects, "bytes": size,
        })
    except CroitError as e:
        await _audit_unsure(request, user.username, "bucket.delete_failed", full, acct, e,
                            confirmed=confirmed)
        raise croit_http_error(e) from None
    except CroitTaskError as e:
        await _audit_unsure(request, user.username, "bucket.delete_failed", full, acct, e,
                            confirmed=confirmed)
        raise _task_failure(e, "delete the bucket") from None
    except CroitClientError as e:
        await _audit_unsure(request, user.username, "bucket.delete_failed", full, acct, e,
                            confirmed=confirmed)
        raise croit_http_error(e) from None
    await db.run(db.buckets.delete, full, "onprem")
    await _audit(request, user.username, "bucket.delete", full, uid=acct.uid,
                 objects=objects, bytes=size, dataDeleted=confirmed and objects > 0)
    # The bucket's scoped keys have nothing left to reach: delete their RGW users.
    from .bucket_keys import revoke_for_deleted_bucket
    keys = await revoke_for_deleted_bucket(request, acct, full)
    from .sharing import revoke_for_deleted_bucket as revoke_shares
    await revoke_shares(request, user.username, full)
    out: dict[str, Any] = {"name": short}
    if keys["revoked"]:
        out["keysRevoked"] = keys["revoked"]
    if keys["failed"]:
        out["warning"] = ("The bucket was deleted, but some of its keys could not be removed "
                          "yet. Ask an administrator to check them.")
    return out
