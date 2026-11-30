# Questions for the owner

The build loop adds questions here instead of stopping. Answer by writing on
the `**Answer:**` line, in any form. You can answer while the loop runs. On
each pass, the loop:
- picks up answered questions
- records the decision in CLAUDE.md
- unblocks the TODO item
- moves the question to "Resolved"

Each question has a recommendation. Answering "ok" accepts it.

## Open

### Q16: Should OSU-specific details stay in PLAN.md?

- **Blocks:** nothing.
- **Context:** the owner wrote "any osu specific details should be in PLAN.md". It may
  mean they should stay there, or that they should not be there (the repo is public).
  PLAN.md holds the product names `Tier-3-S3`, `Archive-S3`, `Cloud-S3`, the example
  index `DN002480 AC02619` and the example email `Jane.Doe@university.edu`.
- **Default being built:** keep them in PLAN.md as written. In code they are only
  defaults of admin settings (the product names) or examples, never hard-coded rules.
- **Recommendation:** keep them; they are not secrets.

**Answer:** keep the product names and the index example; names and emails use `@university.edu` (2026-11-25). Done in PLAN.md.

### Q17: Remove the first plan commit from the public history?

- **Blocks:** nothing.
- **Context:** commit `956c475` (already pushed) still has IAM user names and the AWS
  setup-status section (no account ids). Removing it means rewriting `main` and a force
  push.
- **Default being built:** history left as it is.
- **Recommendation:** leave it; the names carry no credentials, and the setup script now
  takes them as arguments.

**Answer:** ok (2026-11-28): the recommendation and the defaults above stand.

### Q18: Push and deploy while the build loop runs?

- **Blocks:** nothing.
- **Context:** the loop works through TODO Phase 6 one item at a time.
- **Default being built:** each finished item is committed locally; nothing is pushed or
  deployed (`appmo update`) until the owner says so.
- **Recommendation:** push after each item that passes its tests; deploy by hand.

**Answer:** "push once you are ready" (2026-11-25): push when the merged work passes its tests; deploying stays by hand.

### Q19: Should cloud buckets appear on the admin Buckets tab and in the chargeback CSV?

- **Blocks:** nothing.
- **Context:** the admin Buckets tab and the CSV chargeback export list the buckets the
  on-prem admin plane (Ceph) reports. Cloud buckets show up only in the user's own list
  and in the monthly .xlsx (through the AWS data export). Rebuild-from-Ceph also skips
  cloud buckets (their facts are in their AWS tags).
- **Default being built:** unchanged for now.
- **Recommendation:** add cloud buckets to the admin Buckets tab with a "Cloud" badge,
  size from CloudWatch and quota from SQLite, and add a rebuild step that reads cloud
  bucket tags from AWS.

**Answer:** yes (2026-11-25).

### Q20: Backup safety defaults (restore test, alert emails)

- **Blocks:** nothing.
- **Context:** the restore test, `--backup-bucket` and the admin alert emails (2026-11-28).
- **Default being built:**
  - A restore test runs after a successful scheduled backup every 30 days (`restoreTestDays`, 0 = off); a failed test is tried again after the next good backup.
  - A backup is never blocked by a running restore test, but a restore test waits for a running backup.
  - Alerts go out for manual runs as well as scheduled ones.
  - Alerts are sent before the request answers, so a failing "Back up now" waits for the email.
  - With email off or no contacts, alerts are only logged.
  - "No backup for 48 hours" is checked by the backup loop and mailed at most once a day.
- **Recommendation:** keep these.

**Answer:** ok (2026-11-28): the recommendation and the defaults above stand.

### Q21: User notice defaults (near-full buckets, key age)

- **Blocks:** nothing.
- **Context:** the daily notices (`notices.py`).
- **Default being built:**
  - The pass runs at 07:00 server time; a failed pass is retried after an hour.
  - Near-full means 90 % of the quota, mailed at most weekly per bucket; suspended owners get no email.
  - Keys older than 180 days get a reminder at most monthly per key: one email per person, separately for on-premises and cloud keys. (Changed by the owner on 2026-11-30: the default is 365 days, and a disabled AD account loses access at once, also in report-only mode.)
  - On-premises keys made before this change count from the first time Bucketeer sees them ("at least N days").
  - The key list GETs record that first sighting: the one exception to "GETs never change state".
- **Recommendation:** keep these.

**Answer:** ok (2026-11-28): the recommendation and the defaults above stand.

### Q22: My activity defaults

- **Blocks:** nothing.
- **Context:** `GET /api/activity` and the `#/activity` page.
- **Default being built:**
  - The page shows your own actions, plus actions by Bucketeer or an admin on your account, keys and buckets, plus shares you received.
  - Admins appear as "An administrator", share owners as "The bucket's owner"; no other person's name is shown.
  - Your own sign-ins are listed. Failed sign-ins with your username are not, because anyone can type a username.
  - Rows written about your bucket names by other people (for example a previous owner of a reused name) are never shown.
- **Recommendation:** keep these.

**Answer:** ok (2026-11-28): the recommendation and the defaults above stand.

### Q23: Cloud sharing defaults

- **Blocks:** nothing.
- **Context:** sharing cloud (AWS) buckets read-only or read-write (`cloud_sharing.py`). This reverses the earlier "cloud v1 has no sharing" decision for sharing only; share links and bucket keys stay on premises only.
- **Default being built:**
  - Only read-write recipients may start Deep Archive restores, since a restore costs the owner money.
  - The recipient gets their cloud IAM user (and an on-premises account) on the spot, but no key.
  - New shares are refused while the bucket is being deleted.
  - Cloud "Shared with you" shows only while the person works in Cloud.
- **Recommendation:** keep these.

**Answer:** ok (2026-11-28): the recommendation and the defaults above stand.

### Q24: Finance defaults (spend per budget number, growth forecast)

- **Blocks:** nothing.
- **Context:** the Billing tab's "By budget number" view and the "Full in" forecast.
- **Default being built:**
  - Grouping follows the chargeback sheet's Index column, so a number that doesn't match the pattern counts as "no budget number".
  - Cloud amounts are USD. They are left out of the total when the billing currency is not USD.
  - The forecast uses the last 30 days and needs at least 7 readings.
  - Admins see buckets that will fill within 90 days; users see their own within 60 days.
- **Recommendation:** keep these.

**Answer:** ok (2026-11-28): the recommendation and the defaults above stand.

## Resolved

### Q14: Offboarding abort threshold on small installations

- **Blocks:** nothing. The offboarding job ships in report-only mode, and the
  current rule applies until you answer.
- **Context:** Q10 set the safety limit as "abort if more than 10% of known
  users, or more than 20 people, would be suspended in one run". With fewer
  than 10 known people, a single genuine leaver is already more than 10%, so
  every run aborts and enforce mode can never suspend anyone. Example: 4
  known people, 1 left the group = 25%, run aborted. The 10% rule protects
  against a misconfigured AD making many people look gone, which matters most
  on large installations.
- **Options:**
  1. Keep it as is: more than 10% or more than 20 people aborts.
  2. Add a floor: the 10% rule only applies above a minimum count, e.g. abort
     only when more than 10% AND more than 3 people would be suspended, or
     when more than 20 would be.
  3. Make both numbers admin settings (percent and absolute cap), defaulting
     to option 2's values.
- **Recommendation:** 3, defaulting to 10%, at least 4 people for the
  percentage rule, and 20 people absolute. One or two real leavers then go
  through, while a mass misreading of AD is still stopped.

**Answer:** yes

**Decision:** recommendation 3 accepted: the thresholds become admin settings, defaulting to 10 %, at least 4 people for the percentage rule, and 20 people absolute. Added as a TODO item. Recorded in CLAUDE.md.

### Q15: Subusers: how many, which permissions, and how many keys?

- **Blocks:** TODO "Subusers (read/write/readwrite/full) and their keys".
- **Context:** a subuser (`uid:name`) is a second identity under a user's
  own account, with its own keys and a permission that applies to *all* of
  that user's buckets: read, write, read-write or full-control. croit
  supports creating, changing and deleting them and their keys. CLAUDE.md
  already says they are Advanced-only, but not how many a user may have.
  Things to settle:
  1. **Limits:** subusers per user, and keys per subuser. (Bucket keys are 10
     per user and 5 per bucket, Q9; a user's own keys are capped at 5.)
  2. **Full-control:** a full-control subuser can do everything the user can,
     including bucket policies, ACLs and deleting buckets. Offer it, or stop
     at read-write?
  3. **Names:** like bucket-key labels: `[a-z0-9-]`, 1-20 characters, never
     reused after deletion?
- **Recommendation:**
  1. At most 5 subusers per user, and 2 keys per subuser (so a key can be
     rotated).
  2. Offer full-control, with a warning and an extra confirmation.
  3. Names as for bucket-key labels, never reused. Subusers are suspended
     with their user (RGW does this itself) and show the same reveal and
     config snippets as the user's own keys, with profile
     `bucketeer-sub-<name>`. A cluster check is still needed on whether RGW
     enforces subuser permissions for S3 requests, not only for Swift.

**Answer:** yes

**Decision:** recommendations accepted: 5 subusers per user, 2 keys each, full-control offered with a warning and an extra confirmation, names like bucket-key labels and never reused, profile `bucketeer-sub-<name>`. Subusers item unblocked. Recorded in CLAUDE.md.

### Q10: Offboarding: how careful should the daily suspension job be?

- **Blocks:** TODO "Offboarding job"
- **Context:** CLAUDE.md says that, once a day, Bucketeer suspends the S3
  account (and its bucket keys) of anyone whose AD account is disabled or
  who has left the AD group, and never deletes anything. Before it does that
  automatically, four details need settling:
  1. **Which S3 accounts are in scope?** The cluster may hold S3 users that
     don't belong to people, such as service accounts or legacy users that
     Bucketeer never linked to AD.
  2. **What if a person comes back,** for example rejoining the group or
     getting their AD account re-enabled?
  3. **What if AD looks wrong,** for example unreachable, or a
     misconfiguration that makes everyone look like they left?
  4. **Trial run first?** Should it report what it would do before it
     actually suspends anyone?
- **Recommendations:**
  1. Only accounts Bucketeer knows belong to a person: those it created or
     linked at login, and admin mappings. Anything else is never touched.
  2. Unsuspend automatically on that person's next successful login, but
     only for suspensions the job itself made. Suspensions an admin made by
     hand are never undone automatically.
  3. Abort the whole run, suspending nobody, if AD can't be read, or if more
     than 10% of known users (or more than 20 people) would be suspended in
     one run. Show the reason on the admin page and audit it.
  4. Yes. The job starts in report-only mode, showing on the admin page who
     would be suspended. An admin switches it to "enforce" in Settings.
     It runs at 03:00 local time by default, and an admin can also start it
     by hand.

**Answer:** yes

**Decision:** all four recommendations accepted: known accounts only, automatic unsuspend on the next login for job-made suspensions only, abort on AD errors or more than 10% / 20 people, report-only until an admin enables enforce (03:00 daily, plus run now). Recorded in CLAUDE.md.

### Q11: Group shares: which groups, and how big?

- **Blocks:** TODO "Group shares". Sharing with individual people is being
  built now.
- **Context:** this is the unanswered part 3 of Q8. A bucket policy can't name
  an AD group, so a group share is turned into one share per member at the
  moment you share. People who join the group later don't get access until
  the group is shared again.
- **Options:**
  1. Any AD group, found by name, with a cap of 50 members; larger groups
     are refused with a message. The share list shows the members that were
     added, and sharing the group again adds new members.
  2. Only groups an admin has put on an allowlist in Settings, with the same
     cap.
  3. No group shares; people share with individuals only.
- **Recommendation:** 1.

**Answer:** 3, deferred feature

**Decision:** option 3, no group shares; people share with individuals only. Group shares are a deferred feature, listed under "Roadmap" in TODO.md. Recorded in CLAUDE.md.

### Q12: Public buckets and self-lockout in the raw policy editor

- **Blocks:** nothing. The editor currently accepts both cases below, with
  the usual warning for Bucketeer-managed statements.
- **Context:** with Advanced on, users can edit their bucket's raw policy.
  1. **Public buckets:** a statement with `"Principal": "*"` makes a bucket
     readable (or writable) by anyone, and RGW accepts it.
  2. **Locking yourself out:** an explicit Deny on `s3:*` (or on the policy
     actions) for everyone also stops the owner; only an admin can then fix
     it in RGW, and Bucketeer's sharing, keys and lifecycle on that bucket
     start failing.
  Important: users have their own S3 keys, so they can set any policy with
  the AWS CLI regardless of what Bucketeer allows. Bucketeer can warn and
  guide; real enforcement would need RGW/cluster settings.
- **Options:**
  1. Allow both, with a clear warning and an extra confirmation in the
     editor, and audit them so admins can see them.
  2. Refuse them in the editor (users could still do it with the CLI).
  3. Also add an admin-page list of buckets with public statements.
- **Recommendation:** 1 plus 3: warn, confirm and audit in the editor, and
  give admins a "public buckets" list, since refusing in the UI alone gives a
  false sense of safety.

**Answer:** 2, deferred feature, add to phase 2

**Decision:** option 2, the raw policy editor refuses new or changed public (`Principal: "*"`) and self-lockout statements; existing ones can only be kept as stored or removed. Added as a Phase 2 TODO item. Public buckets as a feature (options 1 and 3) are deferred to the roadmap. Recorded in CLAUDE.md.

### Q13: May lifecycle rules move data to another storage class?

- **Blocks:** TODO "Lifecycle transitions". The rest of the full lifecycle
  editor is being built now without them.
- **Context:** a lifecycle "transition" moves objects older than N days to a
  different storage class, typically a cheaper, slower tier such as an
  erasure-coded or HDD pool. Q6 decided users never pick a storage class for
  new data. Moving data later is a related but separate choice, and it can
  affect cost and performance on the cluster.
- **Options:**
  1. No transitions in Bucketeer; admins handle tiering.
  2. Transitions allowed, but only to storage classes an admin enables for
     this purpose on the Settings tab (default: none).
  3. Transitions to any storage class of the bucket's placement.
- **Recommendation:** 2. Admins decide which tiers are open for automatic
  moves, and users can use them without seeing the rest.

**Answer:** 1, move to roadmap future

**Decision:** option 1, no lifecycle transitions in Bucketeer; admins handle tiering. Moved to "Roadmap" in TODO.md. Recorded in CLAUDE.md.

### Q1: How does a user choose the object for a presigned share link?

- **Blocks:** TODO "Presigned share links" (Phase 2)
- **Context:** there is no file browser (decision 3), but a share link points
  to one object.
- **Options:**
  1. A text field for the object key, with prefix autocomplete from a
     read-only listing
  2. A read-only tree listing (browse only, no upload or delete) with a
     "Share" action per object
  3. A key field only, with no listing
- **Recommendation:** 1. It is fast for users who know their paths, and it
  avoids building something close to a file browser.

**Answer:** 1)

**Decision:** option 1, a key field with prefix autocomplete. Recorded in CLAUDE.md.

### Q2: Budget numbers (index/worktag) on buckets: format and handling

- **Blocks:** TODO "User profile" and "Bucket list ... Create bucket" (Phase 2)
- **Decided by the owner:** every new bucket needs a budget number
  (index/worktag). Users can save a default in their profile, and the
  create-bucket form prefills it.
- **Open points**, with a recommendation for each:
  1. **Format and validation:** what does a valid budget number look like
     (pattern or example)? Is there a system Bucketeer could check it
     against? *Recommendation: an admin-editable regex on the admin page, plus
     an optional example shown as the hint. No live lookup for now.*
  2. **Where it is stored:** *Recommendation: in SQLite, and also as a
     Bucketeer-managed bucket tag (`bucketeer-budget=<value>`) on RGW, so
     that S3 tooling can see it and it survives if the database is lost. The
     tagging editor under Advanced will protect `bucketeer-*` tags.*
  3. **Changing it later:** can the owner change a bucket's budget number
     after creation? *Recommendation: yes, with an audit-log entry recording
     the old and new values.*
  4. **Existing buckets** that have no budget number: *Recommendation: flag
     them in the bucket list and on the admin page, and ask the owner to fill
     one in. Don't block their use.*
  5. **Reporting:** do admins need a chargeback export (bucket, owner,
     budget number, usage)? *Recommendation: yes, a CSV export on the admin
     page.*

**Answer:** yes to all, but 4. only admins can create a buckets if there is no tag

**Decision:** recommendations 1, 2, 3 and 5 accepted. For 4: users must always enter a budget number, and only admins can create a bucket without one. Existing buckets without one are flagged but not blocked. Recorded in CLAUDE.md.

### Q3: What should users see when an account's login limit is reached?

- **Blocks:** nothing. Current behavior stays until you answer.
- **Context:** after 5 failed logins on one AD account within 15 minutes,
  Bucketeer stops trying passwords for that account, to protect it from AD
  lockout. Today it answers "Too many attempts, try again later" (HTTP 429).
  An attacker who has already spent 5 real attempts on an account can use
  that message to tell that the account exists. That costs 5 attempts per
  account, so it can't be used to check many accounts cheaply.
- **Options:**
  1. Keep "Too many attempts". This is clearer for real users who mistype
     their password.
  2. Answer "Invalid username or password" for the first few blocked
     attempts, then "Too many attempts", the same way for real and unknown
     accounts. This closes the leak, but a user who types the right password
     while blocked is told it's wrong.
- **Recommendation:** 1. The leak is expensive to use, and option 2
  confuses legitimate users.

**Answer:** 1 but we want 10 attempts

**Decision:** option 1, keep "Too many attempts", but allow 10 attempts instead of 5. Added as a TODO item.

### Q4: How are AD accounts mapped to RGW users, and created on first login?

- **Blocks:** TODO "RGW user resolution", and the items that need a
  resolved uid: "Credentials API and screen" and "Key management"
- **Context:** CLAUDE.md says the RGW uid is the AD `sAMAccountName`, with
  admin mappings for exceptions, and that the first login auto-creates the
  RGW user with the default quota from the admin page. Three details are
  open:
  1. **Case.** AD names are case-insensitive (`JDoe` and `jdoe` are the same
     account), but RGW uids are case-sensitive. Existing RGW users may use
     either case.
  2. **No default quota set yet.** What happens on first login before an
     admin has set the default quota on the admin page?
  3. **Email collision.** RGW rejects an email address that another RGW user
     already has, for example a legacy account with the same address, so
     auto-create would fail.
- **Also revisit once answered:** the admin page finds a user's bucket keys by
  treating their RGW uid as their AD username (`bucketeer/admin.py`). Adjust
  that to the chosen mapping.
- **Recommendations:**
  1. New uids are the lowercased `sAMAccountName`. At login, if an existing
     RGW user matches case-insensitively (checked against croit's uid list),
     use that one and write an audit entry. Admin mappings always win.
  2. Create the user **without** a quota, show a "default quota not set"
     warning on the admin page, and audit the creation, so admins can tidy
     up later. The alternative is to refuse auto-create until a default is
     set (safer on cost, but it blocks users on day one).
  3. Retry the creation without an email, and write an audit warning naming
     the conflicting address, so the user still gets access.

**Answer:** 1. yes 2. the default quota is hardcoded 1TB and can be changed. 3. We want to allow email address login but what actually happens is that if an email address is used this may or may not be the User principal name it may be the email So then we have to search Active Directory for that email and then look up the associated user SAM account name We would never create an account based on an email address

**Decision:** 1 accepted. 2: the default quota defaults to 1 TiB and admins can change it. 3: the answer clarified email login. An email address is resolved through AD to the sAMAccountName, and a uid is never derived from an email address. The original sub-question (RGW rejecting a duplicate email on create) moves to Q5. Recorded in CLAUDE.md.

### Q5: What should happen when RGW rejects a new user's email address?

- **Blocks:** nothing. The current safe behavior is described below.
- **Context:** this is not about logging in with an email address; that is
  settled in Q4. When Bucketeer auto-creates the RGW user on first login, it
  passes the user's AD email to croit. RGW refuses an email that another RGW
  user already has, for example an old or shared S3 account registered with
  the same address, so the create fails.
- **Current behavior (safe placeholder):** the login succeeds, but the user
  sees "Your S3 account couldn't be created, contact your administrator", and
  an audit entry names the conflict. No account is created.
- **Options:**
  1. Keep it that way: an admin resolves the conflict, for example by adding
     a uid mapping to the existing RGW user.
  2. Create the RGW user without an email and audit a warning, so the user
     gets access immediately.
- **Recommendation:** 2. The email on the RGW user is informational, and
  blocking the user helps nobody.

**Answer:** OK , But only if Kroid actually requires an email if Kroid only requires a user then emails should never be passed there instead we should look up the username by the email address and then pass that to But of course if Croyd requires username and email then we should provide both The username is also always a valid email

**Decision:** croit's `NewUserRequest` requires only `uid` and `name` (email is optional), so Bucketeer never sends an email address when creating an RGW user. The uid always comes from the sAMAccountName; an email login is resolved through AD first. If croit ever requires an email, pass both. Recorded in CLAUDE.md; added as a TODO item.

### Q6: Storage classes and notification broker logins

- **Blocks:** TODO "Bucket notifications" (Phase 4), for part 2 only.
- **Context:** the admin Settings tab is being built now.
  1. **Storage class:** in S3 a storage class is chosen per object at upload.
     Bucketeer has no upload, so users only pick a placement for a new bucket,
     and storage classes are shown read-only. Should users ever choose a
     storage class, for example as a default?
  2. **Broker logins:** bucket notifications can go to HTTP(S), AMQP or Kafka
     endpoints on the admin allowlist. Do your AMQP or Kafka brokers need a
     username and password? If they do, Bucketeer would store them write-only:
     saved, never shown again or sent to the browser.
- **Recommendations:** 1. No, placement only. 2. Only if your brokers need
  them; otherwise leave credentials out of v1.

**Answer:** OK

**Decision:** recommendations accepted. Users choose a placement only, never a storage class, and there are no broker credentials in v1. Recorded in CLAUDE.md; bucket notifications unblocked.

### Q7: Should versioning be on by default for new buckets?

- **Blocks:** nothing. New buckets currently default to versioning **off**,
  as plain S3 does.
- **Context:** versioning keeps every overwritten or deleted object version,
  which protects against accidents. But old versions count toward the quota,
  and users must add lifecycle rules (expire noncurrent versions) to clean
  them up. The create dialog has a checkbox either way.
- **Options:**
  1. Default off, as now.
  2. Default on, with the simple "expire noncurrent versions after N days"
     lifecycle rule suggested once that feature exists.
- **Recommendation:** 2, on by default. Accidental deletes are the most
  common data-loss case, and the quota cost is visible in the bucket list.

**Answer:** On by default and expire non current versins after 30 days

**Decision:** versioning is on by default for new buckets, and a new versioned bucket gets the lifecycle rule "expire noncurrent versions after 30 days". Recorded in CLAUDE.md; added as a TODO item.

### Q8: Sharing a bucket: who can receive a share, and how?

- **Blocks:** TODO "Sharing"
- **Context:** sharing adds a bucket-policy statement that grants another
  person's S3 user read-only or read-write access. To do that, Bucketeer has
  to find the person in AD and know their S3 user.
  1. **Recipient has no S3 account yet:** they have never logged in to
     Bucketeer, so they have no RGW user to name in the policy.
  2. **Recipient outside the required AD group:** can you share with someone
     who isn't allowed to log in to Bucketeer?
  3. **Group shares:** CLAUDE.md says a group is expanded to its members'
     S3 users when you share, so later joiners don't get access
     automatically. Which groups can be picked, and is there a size limit?
- **Recommendations:**
  1. Create their S3 account on the spot, with the default quota, the same
     as their first login would. The share then works immediately and they
     just need to log in to get keys.
  2. No. Only members of `LDAP_REQUIRED_GROUP_DN` can receive shares, so
     Bucketeer never creates accounts for people who couldn't use them.
  3. Any AD group, found by name, with a cap of 50 members; larger groups
     are refused with a message. The share list shows which members were
     added, and re-sharing the group adds new members.

**Answer:** 2. if LDAP_REQUIRED_GROUP_DN is set, 1. if it is not set. if not set everyone can login

**Decision:** recipients are exactly the people who could log in: members of `LDAP_REQUIRED_GROUP_DN` when it is set (recommendation 2), anyone in AD when it is empty (recommendation 1); a recipient without an S3 account gets one created on the spot. Group shares (part 3) were not answered and moved to Q11. Recorded in CLAUDE.md; individual sharing unblocked.

### Q9: How many bucket keys can one user create?

- **Blocks:** nothing. The default below is used until you answer.
- **Context:** a bucket key is a separate S3 user that can only reach one
  bucket, read-only or read-write. Each key adds an RGW user to the cluster.
- **Default being built:** at most **10 live bucket keys per user** (revoked
  keys don't count), and at most 5 per bucket.
- **Recommendation:** keep 10 per user and 5 per bucket. Admins can always
  see and revoke them.

**Answer:** OK

**Decision:** keep 10 live bucket keys per user and 5 per bucket. Recorded in CLAUDE.md.
