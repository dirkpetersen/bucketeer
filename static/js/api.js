// The ONLY way the frontend talks to /api. It always sends the CSRF header
// (`X-Requested-With: bucketeer`, required on state-changing requests) and the
// session cookie, and turns failures into ApiError. A 401 on any call except
// login announces "bucketeer:unauthorized" so app.js can show the login view.

export class ApiError extends Error {
  constructor(status, message, { retryAfter = null, body = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryAfter = retryAfter; // seconds, from Retry-After on 429
    this.body = body; // the parsed JSON error body (extra fields such as requiresConfirmation)
  }
}

export async function api(path, { method = "GET", json, signal, announce401 = true } = {}) {
  const headers = { "X-Requested-With": "bucketeer", Accept: "application/json" };
  const init = { method, headers, credentials: "same-origin", signal };
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(json);
  }
  let res;
  try {
    res = await fetch(`/api${path}`, init);
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new ApiError(0, "Cannot reach the server. Check your connection.");
  }
  let body = null;
  try {
    body = await res.json();
  } catch {
    /* empty or non-JSON body */
  }
  if (res.ok) return body;
  if (res.status === 401 && announce401) {
    window.dispatchEvent(new CustomEvent("bucketeer:unauthorized"));
  }
  if (body?.budgetMissing) window.dispatchEvent(new CustomEvent("bucketeer:budget-missing"));
  const detail = typeof body?.detail === "string" ? body.detail : `Request failed (${res.status}).`;
  const ra = Number.parseInt(res.headers.get("Retry-After") ?? "", 10);
  throw new ApiError(res.status, detail, { retryAfter: Number.isFinite(ra) ? ra : null, body });
}

// {demo: bool}; true only when mock/demo.py wrapped the app (never in production).
export const getDemo = () => api("/demo", { announce401: false });
export const getMe = () => api("/me", { announce401: false });
export const login = (loginName, password) =>
  api("/login", { method: "POST", json: { login: loginName, password }, announce401: false });
export const logout = () => api("/logout", { method: "POST", announce401: false });

// The signed-in user's RGW account: {uid, status, reason, message, displayName, quota, created}.
// status: ready | suspended | creation_failed | unavailable. Never carries keys.
export const getAccount = () => api("/account");

// The signed-in user's S3 keys and snippet values: {profile, region, endpointUrl,
// addressingStyle, keys: [{accessKey}]}. No secrets.
export const getCredentials = () => api("/credentials");
// The secret of one of the user's own access keys: {accessKey, secretKey}. Audited
// server-side. Keep the result in memory only, for as short a time as possible.
export const revealSecret = (accessKey) => api("/credentials/reveal", { method: "POST", json: { accessKey } });

// A one-time command that installs the user's key as an AWS profile on a computer:
// {url, command, expiresAt, expiresIn, os, location}. The url is a bearer token: keep it in
// memory only. The server picks what to install from the user's storage location: on premises
// the on-premises profile only, in cloud the Cloud (AWS) profile only (a fresh key is made
// when the command runs; with two keys already, the oldest one is replaced).
export const createSetupLink = (os) =>
  api("/credentials/setup-link", { method: "POST", json: { os } });

// Cloud (AWS) keys. GET -> {profile, region, iamUser|null, keys: [{accessKey, status,
// createdAt}], maxKeys}. create/rotate answer {accessKey, secretKey, ...}: AWS shows a secret
// only once, so that answer is the only time it exists in the browser; never store it.
export const getCloudCredentials = () => api("/cloud/credentials");
export const createCloudKey = () => api("/cloud/credentials/keys", { method: "POST" });
export const rotateCloudKey = (accessKey) => api(`/cloud/credentials/keys/${enc(accessKey)}/rotate`, { method: "POST" });
export const deleteCloudKey = (accessKey) => api(`/cloud/credentials/keys/${enc(accessKey)}`, { method: "DELETE" });

// Key management (the server holds the secrets; none of these returns one).
// create -> {accessKey}; rotate -> {accessKey, oldKeyRemoved, message?}; delete -> {accessKey}.
export const createKey = () => api("/credentials/keys", { method: "POST" });
export const rotateKey = (accessKey) => api(`/credentials/keys/${enc(accessKey)}/rotate`, { method: "POST" });
export const deleteKey = (accessKey) => api(`/credentials/keys/${enc(accessKey)}`, { method: "DELETE" });

// Subusers (Advanced): extra identities of the account, each with one permission across all the
// user's buckets and up to 2 keys. list -> {subusers: [{name, permission, keys: [{accessKey}]}],
// permissions, limits: {maxSubusers, maxKeys}}. create/update with full-control need
// `confirm: true` (else 409 with body.detail.requiresConfirmation). reveal is audited server-side.
const sub = (name) => `/subusers/${enc(name)}`;
export const listSubusers = () => api("/subusers");
export const createSubuser = (name, permission, confirm = false) =>
  api("/subusers", { method: "POST", json: { name, permission, confirm } });
export const updateSubuser = (name, permission, confirm = false) =>
  api(sub(name), { method: "PATCH", json: { permission, confirm } });
export const deleteSubuser = (name) => api(sub(name), { method: "DELETE" });
export const createSubuserKey = (name) => api(`${sub(name)}/keys`, { method: "POST" });
export const rotateSubuserKey = (name, accessKey) => api(`${sub(name)}/keys/${enc(accessKey)}/rotate`, { method: "POST" });
export const deleteSubuserKey = (name, accessKey) => api(`${sub(name)}/keys/${enc(accessKey)}`, { method: "DELETE" });
export const revealSubuserKey = (name, accessKey) => api(`${sub(name)}/reveal`, { method: "POST", json: { accessKey } });

// The signed-in user's profile: {username, displayName, email, defaultBudgetNumber|null}.
// Saving "" or null clears the default budget number; a 422 carries the message to show.
export const getProfile = () => api("/profile");
// Partial update: pass only the fields to change ({defaultBudgetNumber}, {advancedMode}).
export const saveProfile = (fields) => api("/profile", { method: "PUT", json: fields });

// The signed-in user's own buckets. list -> {buckets: [{name, tenant, createdAt, objects, bytes,
// quota, versioning, budgetNumber, budgetMissing, tagPending}]}; options -> {naming, placements,
// defaultPlacement, defaultBudgetNumber, budgetRequired, budgetExample}; create -> {name, ..., warning?}.
// A delete of a non-empty bucket without confirmName fails with 409 and err.body.requiresConfirmation.
export const listBuckets = () => api("/buckets");
export const bucketOptions = () => api("/buckets/options");
export const createBucket = (body) => api("/buckets", { method: "POST", json: body });
export const reconcileBuckets = () => api("/buckets/reconcile", { method: "POST" });
export const setBucketVersioning = (name, enabled) =>
  api(`/buckets/${encodeURIComponent(name)}/versioning`, { method: "PUT", json: { enabled } });
// Simple lifecycle rules (loaded on demand). get -> {expireCurrentDays, expireNoncurrentDays,
// abortMultipartDays (days or null), foreignRules, versioning}. put sends all three (null removes)
// plus confirm:true for enabling or shortening expireCurrentDays (else 409 requiresConfirmation).
export const getBucketLifecycle = (name) => api(`/buckets/${encodeURIComponent(name)}/lifecycle`);
export const setBucketLifecycle = (name, rules) =>
  api(`/buckets/${encodeURIComponent(name)}/lifecycle`, { method: "PUT", json: rules });
// Full lifecycle editor (Advanced). get -> {rules: [{id, status, filter: {prefix?, tags?, sizeGreaterThan?,
// sizeLessThan?}, expiration, noncurrentExpiration, abortMultipartDays, transitions (read only), managed}],
// etag, warnings, versioning}. put sends {rules, etag, confirmManaged?}; 422 carries errors
// [{rule, field, message}], 409 {etagMismatch, current} or {requiresConfirmation, managedChanges}.
export const getLifecycleRules = (name) => api(`/buckets/${encodeURIComponent(name)}/lifecycle/rules`);
export const putLifecycleRules = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/lifecycle/rules`, { method: "PUT", json: body });
// Share links. objects (read-only autocomplete, one page, NOT a browser) -> {prefix, entries:
// [{key, size, lastModified}], prefixes: [{prefix}], truncated}. shareLink -> {url, expiresAt};
// expiresIn is 60..604800 seconds. The url is a secret-bearing link: keep it in memory only.
export const listBucketObjects = (name, prefix, limit = 20) =>
  api(`/buckets/${encodeURIComponent(name)}/objects?prefix=${encodeURIComponent(prefix)}&limit=${limit}`);
export const createShareLink = (name, key, expiresIn) =>
  api(`/buckets/${encodeURIComponent(name)}/share-link`, { method: "POST", json: { key, expiresIn } });
// Delete jobs (rgw backend): a non-empty bucket is emptied in the background. deleteBucket answers
// {job} (202) for those; a job is {id, bucket, state: queued|running|done|blocked|failed,
// deletedObjects, deletedBytes, remainingObjects, objectsHint, bytesHint, message}.
export const listDeleteJobs = () => api("/buckets/delete-jobs");
export const retryDeleteJob = (id) => api(`/buckets/delete-jobs/${encodeURIComponent(id)}/retry`, { method: "POST" });
export const deleteBucket = (name, confirmName) =>
  api(`/buckets/${encodeURIComponent(name)}`, { method: "DELETE", json: confirmName ? { confirmName } : {} });

// Administrator endpoints (the server enforces the role on each of them).
const enc = encodeURIComponent;
export const adminUsers = () => api("/admin/users");
export const adminBuckets = () => api("/admin/buckets");
export const adminBucketKeys = (state = "all") => api(`/admin/bucket-keys?state=${enc(state)}`);
// Audit log viewer. `params` are the filter fields (actor, action, target_type, target_contains, since, until, before_id, limit).
export const auditQuery = (params = {}) => {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== ""));
  return q.toString();
};
export const adminAudit = (params) => api(`/admin/audit?${auditQuery(params)}`);
export const adminAuditFacets = () => api("/admin/audit/facets");
export const auditExportUrl = (params) => `/api/admin/audit/export.csv?${auditQuery(params)}`;
export const adminRevokeBucketKey = (id) => api(`/admin/bucket-keys/${Number(id)}`, { method: "DELETE" });
export const setUserQuota = (uid, quota) =>
  api(`/admin/users/${enc(uid)}/quota`, { method: "PUT", json: quota });
export const writeAllBucketTags = () => api("/admin/buckets/write-tags", { method: "POST" });
export const setBucketQuota = (bucket, quota) =>
  api(`/admin/buckets/${enc(bucket)}/quota`, { method: "PUT", json: quota });
// Cloud bucket quota by an admin (Q19): whole TiB, full AWS name -> {bucket, quotaTiB, changed, monthlyCost, tagSynced, warning?}
export const setAdminCloudBucketQuota = (name, quotaTiB) =>
  api(`/admin/cloud-buckets/${enc(name)}/quota`, { method: "PUT", json: { quotaTiB } });
export const getOffboarding = () => api("/admin/offboarding");
export const runOffboarding = () => api("/admin/offboarding/run", { method: "POST" });
export const saveOffboardingSettings = (body) => api("/admin/offboarding/settings", { method: "PUT", json: body });
export const suspendUser = (uid) => api(`/admin/users/${enc(uid)}/suspend`, { method: "POST" });
export const unsuspendUser = (uid) => api(`/admin/users/${enc(uid)}/unsuspend`, { method: "POST" });

// Admin settings (naming rules, placement, bucket quotas, uid mappings, notification endpoints).
export const getSettings = () => api("/admin/settings");
// Global "Default location" (onprem|cloud): the GET runs a fresh AWS connection check.
export const getLocationSetting = () => api("/admin/settings/location");
export const getNoticeSettings = () => api("/admin/settings/notices");
export const saveNoticeSettings = (body) => api("/admin/settings/notices", { method: "PUT", json: body });
export const saveLocationSetting = (value, cloudAdminsOnly) =>
  api("/admin/settings/location", { method: "PUT", json: { default: value, cloudAdminsOnly } });
export const saveNaming = (rules) => api("/admin/settings/naming", { method: "PUT", json: rules });
export const testNaming = (body) => api("/admin/settings/naming/test", { method: "POST", json: body });
export const saveBudgetNumber = (rules) => api("/admin/settings/budget-number", { method: "PUT", json: rules });
export const testBudgetNumber = (body) => api("/admin/settings/budget-number/test", { method: "POST", json: body });
export const savePlacement = (body) => api("/admin/settings/placement", { method: "PUT", json: body });
// {defaultQuotaTiB?, maxWeeklyQuotaIncreaseTiB?} (partial) -> the bucketQuota view of getSettings.
export const saveBucketQuotaSettings = (body) => api("/admin/settings/bucket-quota", { method: "PUT", json: body });
export const saveUidMapping = (ad, rgwUid) =>
  api(`/admin/settings/uid-mappings/${enc(ad)}`, { method: "PUT", json: { rgwUid } });
export const deleteUidMapping = (ad) => api(`/admin/settings/uid-mappings/${enc(ad)}`, { method: "DELETE" });
export const saveEndpoint = (name, body) =>
  api(`/admin/settings/notification-endpoints/${enc(name)}`, { method: "PUT", json: body });
export const deleteEndpoint = (name) =>
  api(`/admin/settings/notification-endpoints/${enc(name)}`, { method: "DELETE" });

// Bucket keys: S3 keys that work for one bucket only (own buckets; the server checks).
// list -> {keys: [{id, label, access: read|readwrite, uid, accessKey, bucket, createdAt, suspended,
// status: active|suspended|pending|failed}]}; reveal -> {accessKey, secretKey} (audited).
export const listBucketKeys = (bucket) => api(`/buckets/${encodeURIComponent(bucket)}/keys`);
export const createBucketKey = (bucket, label, access) =>
  api(`/buckets/${encodeURIComponent(bucket)}/keys`, { method: "POST", json: { label, access } });
export const revealBucketKey = (id) => api(`/bucket-keys/${Number(id)}/reveal`, { method: "POST" });
export const revokeBucketKey = (id) => api(`/bucket-keys/${Number(id)}`, { method: "DELETE" });

// Sharing a bucket with people. lookup -> {username, displayName, isYou} (exact match, rate
// limited); shares -> {shares: [{id, recipient, displayName, uid, access, createdAt, status}], checked}.
const shareBase = (bucket) => `/buckets/${encodeURIComponent(bucket)}/shares`;
export const searchPeople = (q) => api(`/people/search?q=${encodeURIComponent(q)}`);
export const lookupShareRecipient = (bucket, q) => api(`/buckets/${encodeURIComponent(bucket)}/share-lookup?q=${encodeURIComponent(q)}`);
export const listBucketShares = (bucket) => api(shareBase(bucket));
export const createBucketShare = (bucket, login, access) => api(shareBase(bucket), { method: "POST", json: { login, access } });
export const updateBucketShare = (bucket, id, access) => api(`${shareBase(bucket)}/${encodeURIComponent(id)}`, { method: "PUT", json: { access } });
export const revokeBucketShare = (bucket, id) => api(`${shareBase(bucket)}/${encodeURIComponent(id)}`, { method: "DELETE" });
export const sharedWithMe = () => api("/shared-with-me");
// The share dialog's calls, by location (`shareDialog({ api })`). Cloud (AWS) buckets: the same
// shapes under /cloud/buckets/{short name}, plus `iamUser` per share; `accountCreated` is the
// recipient's cloud account. cloudSharedWithMe -> {shares: [{bucket (full AWS name), owner,
// access, sharedAt}], profile, region, location} (empty unless the effective location is cloud).
export const bucketShares = {
  lookup: lookupShareRecipient, list: listBucketShares, create: createBucketShare,
  update: updateBucketShare, revoke: revokeBucketShare,
};
const cloudShareBase = (bucket) => `/cloud/buckets/${encodeURIComponent(bucket)}/shares`;
export const cloudShares = {
  lookup: (bucket, q) => api(`/cloud/buckets/${encodeURIComponent(bucket)}/share-lookup?q=${encodeURIComponent(q)}`),
  list: (bucket) => api(cloudShareBase(bucket)),
  create: (bucket, login, access) => api(cloudShareBase(bucket), { method: "POST", json: { login, access } }),
  update: (bucket, id, access) => api(`${cloudShareBase(bucket)}/${encodeURIComponent(id)}`, { method: "PUT", json: { access } }),
  revoke: (bucket, id) => api(`${cloudShareBase(bucket)}/${encodeURIComponent(id)}`, { method: "DELETE" }),
};
export const cloudSharedWithMe = () => api("/cloud/shared-with-me");
// Raw bucket policy editor (Advanced). get -> {policy|null, managedSids, etag}. put sends the
// parsed policy object + the etag it was loaded with (+ confirmManaged:true after a 409
// requiresConfirmation {managedChanges}; a 409 etagMismatch carries {current}). del removes the policy.
export const getBucketPolicy = (name) => api(`/buckets/${encodeURIComponent(name)}/policy`);
export const putBucketPolicy = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/policy`, { method: "PUT", json: body });
export const deleteBucketPolicy = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/policy`, { method: "DELETE", json: body });

// ACLs (Advanced). get -> {scope, key?, owner, grants: [{kind: owner|user|unknown|group, id, uri, email,
// name, permission, scope: public|signed_in|logs|null, removable}], etag, permissions}. put sends
// {etag, keep: [{id|uri|email, permission}], add: [{login, permission}]}; a 409 etagMismatch carries
// {current}; adding group (public) grants is refused with 422. Objects are chosen by key.
const aclBase = (bucket, key) => key == null
  ? `/buckets/${encodeURIComponent(bucket)}/acl`
  : `/buckets/${encodeURIComponent(bucket)}/objects/acl?key=${encodeURIComponent(key)}`;
export const getAcl = (bucket, key) => api(aclBase(bucket, key));
export const putAcl = (bucket, key, body) => api(aclBase(bucket, key), { method: "PUT", json: body });

// CORS rules (Advanced). get -> {rules: [{id?, allowedOrigins, allowedMethods, allowedHeaders,
// exposeHeaders, maxAgeSeconds|null}], etag, warnings: [{rule, message}]}. put sends {rules, etag}
// (an empty list deletes the configuration); a 422 body has errors: [{rule, field, message}], a 409
// etagMismatch carries {current}.
export const getBucketTags = (name) => api(`/buckets/${encodeURIComponent(name)}/tags`);
// body: {tags: [{key, value}] (user tags only), etag}; 422 carries errors [{tag, field, message}],
// 409 {etagMismatch, current}.
export const putBucketTags = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/tags`, { method: "PUT", json: body });
// {budgetNumber: string|null} -> {name, budgetNumber, changed, tagSynced, warning?}
export const setBucketBudget = (name, budgetNumber) =>
  api(`/buckets/${encodeURIComponent(name)}/budget`, { method: "PUT", json: { budgetNumber } });
// {quotaTiB} -> {name, quotaTiB, changed, monthlyCost, tagSynced, warning?}; 409 over the weekly
// limit carries {remainingTiB, freesUpAt} on ApiError.body.
export const setOwnBucketQuota = (name, quotaTiB) =>
  api(`/buckets/${encodeURIComponent(name)}/quota`, { method: "PUT", json: { quotaTiB } });
// Cloud (AWS) buckets, P6-10. list -> {buckets: [{name, fullName, storageClass, product, quotaTiB,
// monthlyCost, bytes|null, sizeAsOf|null, estimatedCost|null, overQuota, createdAt, budgetNumber,
// budgetMissing, tagPending}], region, currency}. options -> {prefix, maxNameLength, region,
// refused, storageClasses: [{id, awsClass, product}], defaultStorageClass, defaultBudgetNumber,
// budgetRequired, budgetExample, quota}. check -> {name, fullName, available, status, message,
// suggestions: [{name, fullName}]}. Delete without confirmName answers 409 {requiresConfirmation,
// objects, bytes|null, more, sizeAsOf, countsMayLag, storageClass}; with it 200 (empty) or 202
// {job} (a background job empties it; jobs as for on premises, `bucket` = short name).
export const listCloudBuckets = () => api("/cloud/buckets");
export const cloudBucketOptions = () => api("/cloud/buckets/options");
export const checkCloudBucketName = (name) => api(`/cloud/buckets/check?name=${encodeURIComponent(name)}`);
export const createCloudBucket = (body) => api("/cloud/buckets", { method: "POST", json: body });
export const setCloudBucketQuota = (name, quotaTiB) =>
  api(`/cloud/buckets/${encodeURIComponent(name)}/quota`, { method: "PUT", json: { quotaTiB } });
export const setCloudBucketBudget = (name, budgetNumber) =>
  api(`/cloud/buckets/${encodeURIComponent(name)}/budget`, { method: "PUT", json: { budgetNumber } });
export const deleteCloudBucket = (name, confirmName) =>
  api(`/cloud/buckets/${encodeURIComponent(name)}`, { method: "DELETE", json: confirmName ? { confirmName } : {} });
export const listCloudDeleteJobs = () => api("/cloud/buckets/delete-jobs");
export const retryCloudDeleteJob = (id) => api(`/cloud/buckets/delete-jobs/${encodeURIComponent(id)}/retry`, { method: "POST" });
// Bucket notifications (Advanced). get -> {notifications: [{id, endpoint|null, managed, kind, topic,
// events, prefix|null, suffix|null}], endpoints: [{name, type}], etag}. put sends {notifications, etag}:
// managed {id, endpoint, events, prefix?, suffix?}, external kept as {id, external: true}. A 422 body has
// errors [{item, field, message}], a 409 etagMismatch carries {current}.
export const getBucketNotifications = (name) => api(`/buckets/${encodeURIComponent(name)}/notifications`);
export const putBucketNotifications = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/notifications`, { method: "PUT", json: body });
export const getBucketCors = (name) => api(`/buckets/${encodeURIComponent(name)}/cors`);
export const putBucketCors = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/cors`, { method: "PUT", json: body });

// Object lock (Advanced). Default retention: get -> {enabled, defaultRetention: {mode, days|years}|null,
// etag}; put sends {defaultRetention|null, etag, confirm?}; a COMPLIANCE default answers 409
// {requiresConfirmation} until confirm is true, a stale etag 409 {etagMismatch, current}.
export const getObjectLockDefault = (name) => api(`/buckets/${encodeURIComponent(name)}/object-lock`);
export const putObjectLockDefault = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/object-lock`, { method: "PUT", json: body });
// One object, chosen by key (versionId optional = latest). get -> {key, versionId, retention:
// {mode, retainUntil}|null, legalHold: "ON"|"OFF"}. Retention put sends {mode|null, retainUntil,
// confirm?, bypassGovernance?}; 409 carries requiresConfirmation / requiresBypass / locked.
const lockQuery = (key, versionId) =>
  `key=${encodeURIComponent(key)}${versionId ? `&versionId=${encodeURIComponent(versionId)}` : ""}`;
export const getObjectLock = (name, key, versionId) =>
  api(`/buckets/${encodeURIComponent(name)}/objects/lock?${lockQuery(key, versionId)}`);
export const putObjectRetention = (name, key, versionId, body) =>
  api(`/buckets/${encodeURIComponent(name)}/objects/retention?${lockQuery(key, versionId)}`, { method: "PUT", json: body });
export const putObjectLegalHold = (name, key, versionId, status) =>
  api(`/buckets/${encodeURIComponent(name)}/objects/legal-hold?${lockQuery(key, versionId)}`, { method: "PUT", json: { status } });

// Unfinished multipart uploads (Advanced). params: {prefix, keyMarker, uploadIdMarker, limit} ->
// {uploads: [{key, uploadId, initiated, initiator?, storageClass?}], truncated, nextKeyMarker,
// nextUploadIdMarker, totalShown}. One S3 page per call; no part counts or sizes.
export const listMultipartUploads = (name, params = {}) => {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) q.set(k, String(v));
  const qs = q.toString();
  return api(`/buckets/${encodeURIComponent(name)}/multipart${qs ? `?${qs}` : ""}`);
};
// body: {uploads: [{key, uploadId}]} or {olderThanDays, prefix?, confirm?}. Without confirm the
// older-than form answers 409 {requiresConfirmation, count, truncated} and writes nothing.
// 200 -> {aborted, failed: [{key, uploadId, error}], notFound, truncated}.
export const abortMultipartUploads = (name, body) =>
  api(`/buckets/${encodeURIComponent(name)}/multipart/abort`, { method: "POST", json: body });
