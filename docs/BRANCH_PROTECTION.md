# Branch protection és kötelező CI

A `main` ágra a következő szabály vonatkozik (a repó publikálása után):

- a `CI / CI required` (`ci-ok`) check kötelező és zöld kell legyen;
- legalább 1 jóváhagyó review szükséges PR-hez;
- force push és branch törlés tiltott;
- adminokra is érvényes.

A konfiguráció géppel olvasható formája:
[`branch-protection.json`](branch-protection.json).

Alkalmazás:

```bash
REPO=<owner>/<repo> scripts/configure-branch-protection.sh
```

Ellenőrzés:

```bash
gh api repos/<owner>/<repo>/branches/main/protection \
  --jq '{checks: .required_status_checks.contexts, reviews: .required_pull_request_reviews.required_approving_review_count}'
```

A `ci-ok` job minden szükséges job eredményét ellenőrzi (lint, unit,
integration, E2E, container-security), és elbukik, ha bármelyik nem
`success`.

A release workflow a `GITOPS_TOKEN` repository secretet használja a main-re
történő deploy commitokhoz. Ha a main védett, ennek a PAT-nek bypass joggal
kell rendelkeznie (vagy a deploy commit PR-en keresztül megy). Enélkül a
`GITHUB_TOKEN` érvényes, de a védett ágra nem tud pusholni.

> A repository egyelőre nem lett GitHubra publikálva, ezért a beállítás
> éles GitHub-oldali screenshotja/exportja nem készült el. A workflow és a
> JSON konfiguráció készen áll; publikálás után egy paranccsal alkalmazható.
