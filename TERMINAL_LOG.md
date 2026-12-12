# TERMINAL_LOG.md

> **Note:** `docker`, `kubectl`, `kind`, and `wsl` are not installed in the current Windows environment where the codebase was developed, so cluster execution could not be run here. Paste the real before/after output from running against your local `kind` cluster below before submitting.

## Before fixes

Run against the unedited `k8s/` manifests on `kind`:

```bash
kubectl -n haven describe pod -l app=photo-api
```

```text
<!-- Paste BEFORE output here -->
```

## After fixes

Run after applying the fixed `k8s/` manifests (`./scripts/verify_b0.sh`):

```bash
kubectl -n haven describe pod -l app=photo-api
```

```text
<!-- Paste AFTER output here -->
```
