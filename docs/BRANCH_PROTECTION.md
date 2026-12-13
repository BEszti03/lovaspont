# Branch protection és kötelező CI

A `main` ágra a következő szabály vonatkozik (a repó publikálása után):

- a `CI required` (`ci-ok`) check kötelező és zöld kell legyen;
- PR szükséges; egyéni projekt lévén 0 jóváhagyó review is elég;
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

A beállítás a <https://github.com/BEszti03/lovaspont> repository `main`
ágán **alkalmazva van**. A GitHub API által visszaadott export:
[`../evidence/24-branch-protection-applied.json`](../evidence/24-branch-protection-applied.json)
(`required_status_checks.contexts = ["CI required"]`, `enforce_admins = true`,
`allow_force_pushes = false`).

A szándékosan piros, nem merge-elt PR bizonyítja, hogy a check blokkol:
<https://github.com/BEszti03/lovaspont/actions/runs/49122474955>.
