# Bucketeer
Self-service S3 bucket and credential portal for Ceph clusters, powered by the RGW Admin Ops API

**[Documentation](https://dirkpetersen.github.io/bucketeer/)** · **[Which S3 client should I use? Compare 22 tools](https://dirkpetersen.github.io/bucketeer/clients/)** · [Install](https://dirkpetersen.github.io/bucketeer/install/) · [User guide](https://dirkpetersen.github.io/bucketeer/user-guide/) · [Admin guide](https://dirkpetersen.github.io/bucketeer/admin-guide/)

<img width="776" height="1104" alt="image" src="https://github.com/user-attachments/assets/2944d1fb-3adc-45b2-b489-0950b50eccbd" />


## What it does

- **For users:** log in with Active Directory, connect a computer with one setup command,
  and create, share, version and clean up their own buckets. Each bucket has a quota in TiB
  with its monthly cost; quota increases are capped per person per week (default 100 TiB,
  set by admins). Users also get **My activity** (their own audit timeline) and emails when
  a bucket is nearly full or a key is old.
- **Cloud (optional):** the same self-service for AWS S3 buckets in one shared AWS
  account (Intelligent-Tiering or Deep Archive), with per-person IAM users, cloud sharing,
  and real AWS costs passed through. Admins can limit cloud to administrators.
- **For admins:** users and buckets, quotas, offboarding of people who left, the audit log,
  the monthly chargeback sheet (`.xlsx` and CSV, emailed to finance), spend per budget
  number, a storage growth forecast, and alert emails.
- **Backups:** the database and settings are backed up every night to an object-locked
  bucket on the cluster and, with cloud, to AWS, and are restore-tested automatically.

## Setup

Bucketeer manages S3 users, keys, quotas and bucket lists through the RGW Admin Ops API, signed with the key of a dedicated RGW service user. It needs `RGW_ADMIN_URL`, `RGW_ADMIN_ACCESS_KEY`, `RGW_ADMIN_SECRET_KEY` and `S3_ENDPOINT_URL`. Buckets are created, versioned and deleted over S3 with the user's own keys (a non-empty delete runs as a background job), and admins type the allowed placements on the Settings tab.

The app refuses to start, naming the missing variables, when these are not set. `.env.default` documents every setting.

Setup (service user and caps, an internal `RGW_ADMIN_URL`, TLS, key rotation, placements): [docs/admin-ops-setup.md](docs/admin-ops-setup.md).

Optional: `BACKUP_BUCKET` turns on the nightly backup, and the `CLOUD_*` settings (made by
`tools/aws-setup`) turn on cloud storage. See the [admin guide](https://dirkpetersen.github.io/bucketeer/admin-guide/).

## Documentation

The docs (software stack, architecture, security, deployment) are in `docs/` and build with Zensical: `pip install zensical && zensical serve`.

## Try it locally

No Active Directory or Ceph needed:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # once
.venv/bin/python3 mock/demo.py
```

Add `--cloud --backup` for a pretend AWS account and backups. Open http://127.0.0.1:8000/ and sign in with `alice`, `bob`, `dana` (administrator) or `erin` (no S3 account yet, created on first login), all with the password `demo`, by username or email. The command runs Bucketeer on the default `rgw` backend against a mock of the RGW Admin Ops API and an in-memory S3 server (moto), so every feature works end to end (buckets made or deleted in the UI show up in the admin lists; the placements `default-placement` and `nvme-placement` are pre-filled on the Settings tab). It prints the URLs, users and a throwaway recipe for using the revealed keys with the aws CLI (download the files into the demo's temp folder and point `AWS_CONFIG_FILE` / `AWS_SHARED_CREDENTIALS_FILE` there; your real `~/.aws` is never touched). A "Demo mode" pill is shown in the UI. Everything is bound to 127.0.0.1, uses a temporary data directory (deleted on exit; `--keep-data` keeps it) and ignores your `.env`. Ports: `--port`, `--moto-port`, `--admin-ops-port`. Ctrl+C stops it all.
