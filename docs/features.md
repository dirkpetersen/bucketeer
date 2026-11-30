---
title: Features
description: Everything Bucketeer can do, by category, with who can use it.
---

<div class="osu-hero" markdown>
<span class="osu-kicker">What Bucketeer does</span>

# Features

Every feature of Bucketeer, grouped by what it is for. A flag says who uses it; a feature
without a flag is there for everyone who can log in.
</div>

| Flag | Meaning |
|---|---|
| *(no flag)* | Every user, always visible. |
| <span class="osu-pill adv">Advanced</span> | Shown only with the **Advanced** switch on (top of the page, remembered per person). |
| <span class="osu-pill admin">Sysadmin</span> | For administrators: the **Administration** page, the server's `.env`, or a command run on the server. |
| <span class="osu-pill cloud">Cloud</span> | Only when cloud (AWS) storage is set up, and for people working in **Cloud**. |

## Sign-in and account

| Feature | What it does | Flag |
|---|---|---|
| Active Directory login | Log in with your university username, email address or user principal name and your normal password, over LDAPS. Only members of the required AD group may log in. | |
| S3 account on first login | Your S3 (Ceph) account is created automatically the first time you log in, with no overall storage limit. | |
| Default budget number | Everyone saves a default budget number (index or worktag) in their profile first; it is prefilled for new buckets. | |
| Personal greeting | The workspace greets you by your first name. | |
| Light and dark mode | Follows your system or your choice, on every page. | |
| My activity | Your own timeline: your sign-ins and changes, and what Bucketeer or an administrator did to your account, keys and buckets. Never shows other people's names. | |
| Login protection | Wrong passwords are throttled per login, per account and per address, below the AD lockout limit. | |
| Admin users | Members of the admin AD group, or the usernames in `ADMIN_USERS`, get the Administration page. | <span class="osu-pill admin">Sysadmin</span> |

## Setting up a computer and keys

| Feature | What it does | Flag |
|---|---|---|
| Set up this computer | One command (macOS, Linux, Windows) installs your keys as an AWS profile (`s3-onprem`, or `s3-cloud` in Cloud) and tests the connection. The link works once and for 15 minutes; files it changes are backed up. | |
| Setup file download | The same setup as a file to double-click, for people who prefer not to paste commands. | |
| S3 client guide | A page comparing 22 S3 tools (Cyberduck, rclone, AWS CLI and more), with settings for each. | |
| Access keys and config files | See your access keys, reveal a secret for 60 seconds, and copy ready-made `~/.aws/config` and `~/.aws/credentials` text. | <span class="osu-pill adv">Advanced</span> |
| Create, rotate and delete keys | Up to 5 keys; rotate makes the new key before removing the old one. | <span class="osu-pill adv">Advanced</span> |
| Subusers | Up to 5 extra identities with read, write, read-write or full-control access to all your buckets, each with up to 2 keys. | <span class="osu-pill adv">Advanced</span> |
| Key age | Each key shows its age, and a "Rotate soon" chip once it is older than the limit (365 days by default). | <span class="osu-pill adv">Advanced</span> |
| Old key reminders | An email when a key is older than the limit, at most once a month per key. | |

## Buckets

| Feature | What it does | Flag |
|---|---|---|
| Create a bucket | Name (lowercase letters, digits, hyphens), budget number and quota. The name is checked as you type. | |
| Versioning by default | New buckets keep old versions of overwritten or deleted files, and delete them after 30 days by default. Pause or resume per bucket. | |
| Bucket list | Each bucket shows its size against its quota, object count, monthly cost and budget number. | |
| Copyable list command | Under each bucket: `aws --profile s3-onprem s3 ls s3://<bucket>/`, ready to copy. | |
| Delete a bucket | You type the bucket's name to confirm; the dialog says how many objects and how much data go. Large buckets are emptied in the background with progress. Locked objects are never forced. | |
| Change budget number | Change the budget number a bucket is charged to; the change is recorded. | |
| Simple lifecycle rules | Delete files after N days, delete old versions after N days, and clean up unfinished uploads. | |
| Bucket facts as tags | Bucketeer records owner, budget number, quota and product as tags on each bucket. | |
| Placement choice | Pick a storage placement for a new bucket, when admins allow more than one. | <span class="osu-pill adv">Advanced</span> |
| Object lock | Create a bucket with object lock (cannot be undone), set default retention, and set retention or legal hold on single objects. | <span class="osu-pill adv">Advanced</span> |
| Full lifecycle editor | Rules with prefix, tag and size filters, expiry dates, and how many old versions to keep. | <span class="osu-pill adv">Advanced</span> |
| Bucket policy editor | Edit the raw JSON policy; it refuses public and self-lockout statements and warns before you change Bucketeer's own entries. | <span class="osu-pill adv">Advanced</span> |
| ACLs | Bucket and object permissions for named people. Public grants are refused. | <span class="osu-pill adv">Advanced</span> |
| CORS rules | Let web pages on other sites use the bucket, with presets and checks. | <span class="osu-pill adv">Advanced</span> |
| Tags | Your own tags on a bucket, next to Bucketeer's protected ones. | <span class="osu-pill adv">Advanced</span> |
| Notifications | Send bucket events to an endpoint your admins have approved. | <span class="osu-pill adv">Advanced</span> |
| Unfinished uploads | List and abort multipart uploads that never completed. | <span class="osu-pill adv">Advanced</span> |

## Quotas and costs

| Feature | What it does | Flag |
|---|---|---|
| Bucket quotas | Every bucket has a quota in whole TiB (at least 1), set when you create it and changed later with **More, Change quota**. | |
| Weekly limit | All the quota one person adds in any 7 days is capped (100 TiB unless admins change it). Lowering is always allowed. The dialog says how much you can still add and when more frees up. | |
| Live monthly cost | Every quota choice shows what it costs per month, for example "10 TiB x $8 = $80 per month". | |
| Nearly full warning | A "Nearly full" chip and an email when a bucket reaches 90% of its quota (writes stop at 100%). | |
| Growth forecast | "Full in about N weeks" on a bucket that will reach its quota within two months at its current growth. | |
| Quota settings | The default quota of a new bucket and the weekly limit per person. | <span class="osu-pill admin">Sysadmin</span> |

## Sharing

| Feature | What it does | Flag |
|---|---|---|
| Share a bucket | Give a colleague read-only or read-write access. Find them by first name, last name or username; they get an invitation email. | |
| Shared with you | A list of buckets others shared with you, with the command to list each one. | |
| Share links | A download link for one file, valid up to 7 days. | |
| Bucket keys | A key that reaches only one bucket, read-only or read-write, for a script or instrument. | |
| Sharing cloud buckets | Share a cloud bucket read-only or read-write, the same way. | <span class="osu-pill cloud">Cloud</span> |

## Cloud (AWS)

| Feature | What it does | Flag |
|---|---|---|
| Cloud / On Premises switch | Choose where you work. Your choice stays when Advanced is turned off. | <span class="osu-pill adv">Advanced</span> <span class="osu-pill cloud">Cloud</span> |
| Cloud buckets | Create buckets in the shared AWS account as Intelligent-Tiering (Cloud-S3) or Glacier Deep Archive (Archive-S3), with quota and budget number. Name availability is checked, and free names are suggested. | <span class="osu-pill cloud">Cloud</span> |
| Cloud keys | Your own AWS user with up to two keys; the secret is shown once. | <span class="osu-pill adv">Advanced</span> <span class="osu-pill cloud">Cloud</span> |
| Cloud setup | Set up this computer installs the `s3-cloud` profile, and waits until a new AWS key works. | <span class="osu-pill cloud">Cloud</span> |
| Cloud costs | Cloud buckets are billed at their real AWS cost; the list shows an estimate. | <span class="osu-pill cloud">Cloud</span> |
| Over-quota email | AWS does not stop uploads at the quota, so the owner gets an email when a cloud bucket holds more. | <span class="osu-pill cloud">Cloud</span> |
| Cloud bucket delete | Emptied in the background with a temporary key; Deep Archive's 180-day fee is shown. | <span class="osu-pill cloud">Cloud</span> |
| Default location | Whether people start On Premises or in Cloud. | <span class="osu-pill admin">Sysadmin</span> |
| Cloud for administrators only | A checkbox that hides every cloud option from everyone except administrators. | <span class="osu-pill admin">Sysadmin</span> |
| AWS account setup | `tools/aws-setup` creates the policies, Bucketeer's own AWS user and the cost export. | <span class="osu-pill admin">Sysadmin</span> |

## Administration

| Feature | What it does | Flag |
|---|---|---|
| Users | Every S3 user with status, bucket count and quota; set quotas, suspend and unsuspend (with their bucket keys and cloud keys). | <span class="osu-pill admin">Sysadmin</span> |
| Buckets | Every bucket on premises and in the cloud, with owner, budget number, usage, quota and "Full in" forecast; filter by location; change quotas; write Bucketeer tags in bulk. | <span class="osu-pill admin">Sysadmin</span> |
| Bucket keys | Every bucket key with its owner and state; revoke any of them. | <span class="osu-pill admin">Sysadmin</span> |
| Audit log | Every change, who made it and when; filter, page and export to CSV. | <span class="osu-pill admin">Sysadmin</span> |
| Offboarding | A daily check that suspends (never deletes) people whose AD account is disabled or who left the group. A disabled AD account loses access within about 15 minutes, even in report-only mode. It starts in report-only mode, stops when AD looks wrong, and undoes itself when the person logs in again. | <span class="osu-pill admin">Sysadmin</span> |
| Bucket naming | Rules and an optional prefix for new bucket names. | <span class="osu-pill admin">Sysadmin</span> |
| Budget number format | A pattern and an example that budget numbers must follow. | <span class="osu-pill admin">Sysadmin</span> |
| Placements | Which storage placements users may choose. | <span class="osu-pill admin">Sysadmin</span> |
| User id mappings | Link an AD name to an existing S3 account. | <span class="osu-pill admin">Sysadmin</span> |
| Notification endpoints | The list of endpoints users may send bucket events to. | <span class="osu-pill admin">Sysadmin</span> |
| User notices | The nearly-full percentage (90%) and the key age limit (365 days). | <span class="osu-pill admin">Sysadmin</span> |
| Alert emails | Who is told about failed backups, failed restore tests, failed offboarding runs and missing backups. | <span class="osu-pill admin">Sysadmin</span> |

## Billing and finance

| Feature | What it does | Flag |
|---|---|---|
| Prices and products | The products (Tier-3-S3, Cloud-S3, Archive-S3), their price per TiB-month, the currency and the fiscal year start. | <span class="osu-pill admin">Sysadmin</span> |
| Monthly charges | What each bucket and person costs per month, for the last 12 months and the fiscal year, with CSV export. | <span class="osu-pill admin">Sysadmin</span> |
| Chargeback sheet | The month's sheet for finance, as `.xlsx` (with a Problems sheet) or CSV in the finance layout. | <span class="osu-pill admin">Sysadmin</span> |
| Monthly billing email | The sheet emailed to the billing contacts on a chosen day (1 to 28, or the last day of the month). | <span class="osu-pill admin">Sysadmin</span> |
| Spend per budget number | The month's charges summed per budget number, on premises and in the cloud, with CSV. | <span class="osu-pill admin">Sysadmin</span> |
| Cloud billing | Real AWS costs per bucket from the AWS billing export. | <span class="osu-pill admin">Sysadmin</span> <span class="osu-pill cloud">Cloud</span> |
| Chargeback CSV of all buckets | One row per bucket with owner, budget number, usage, quota and location. | <span class="osu-pill admin">Sysadmin</span> |

## Backups and recovery

| Feature | What it does | Flag |
|---|---|---|
| Nightly backup | The database and `.env` every night to a locked bucket on the cluster and, with cloud, to an AWS bucket of the same name. Nobody can delete a backup before its retention ends. | <span class="osu-pill admin">Sysadmin</span> |
| Backup settings | The backup time and the retention (only ever lengthened), and **Back up now**. | <span class="osu-pill admin">Sysadmin</span> |
| Restore test | Downloads the newest backup from each place and checks it fully, without touching the live data; every 30 days and on demand. | <span class="osu-pill admin">Sysadmin</span> |
| Restore | `python3 app.py --restore-backup latest` brings back the database (from the cluster, from AWS, or from an older bucket). | <span class="osu-pill admin">Sysadmin</span> |
| Rebuild from Ceph | Rebuilds bucket, key and share records from the cluster's tags and policies after a data loss. | <span class="osu-pill admin">Sysadmin</span> |
| Safe database upgrades | A copy of the database is kept before every upgrade, and a failed upgrade stops with a clear message. | <span class="osu-pill admin">Sysadmin</span> |

## Running Bucketeer

| Feature | What it does | Flag |
|---|---|---|
| appmotel deployment | Runs on [appmotel](https://dirkpetersen.github.io/appmotel/) with HTTPS, and new versions are deployed automatically about every 2 minutes. | <span class="osu-pill admin">Sysadmin</span> |
| One settings file | Every setting is in `.env`, documented in `.env.default`; the app refuses to start and names what is missing. | <span class="osu-pill admin">Sysadmin</span> |
| RGW Admin Ops backend | Manages Ceph through the RGW Admin Ops API with a dedicated service user; no croit token needed. | <span class="osu-pill admin">Sysadmin</span> |
| LDAP certificate | Fetches the directory's CA certificate itself and can pin it. | <span class="osu-pill admin">Sysadmin</span> |
| Email | Direct delivery or through a relay, for invitations, notices, the billing sheet and alerts. | <span class="osu-pill admin">Sysadmin</span> |
| Demo mode | `mock/demo.py` runs everything with fake users and a pretend cluster and AWS account, nothing real touched. | <span class="osu-pill admin">Sysadmin</span> |
| Security | Strict browser protections, secrets never logged, every change audited. See [Security](security.md). | |
