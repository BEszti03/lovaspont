# Bizonyítékok (EVIDENCE)

Ez a dokumentum pontozási szempontonként mutatja meg, hol és mivel
bizonyított a működés. A naplók a [`../evidence/`](../evidence/) mappában
vannak, a hivatkozott commitok a Git-történetben.

- **Futtatás dátuma:** 2026-12-12
- **Környezet:** Linux, Docker 29.9.3, Docker Compose v5.7.1,
  kind node v1.34.11, Argo CD v3.5.3
- **Utolsó alkalmazás-commit:** `1afc2f2` (a deploy commitok ettől
  származtatott image taget használnak)
- **Deployolt image:** `lovaspont/api:1afc2f2`, digest
  `sha256:cb16b5166bc7d9f4821a4a442dafd8b919a190e6bdb1e706646bbeb0924c3550`
  ([`11-image-digest.txt`](../evidence/11-image-digest.txt))
- **GitHub repository:** <https://github.com/BEszti03/lovaspont>
- **Zöld CI-futás:** <https://github.com/BEszti03/lovaspont/actions/runs/49122163665>
- **Szándékosan piros PR-futás:**
  <https://github.com/BEszti03/lovaspont/actions/runs/49122474955>
  (a PR-t nem merge-eltük; a `CI required` check elutasította)
- **Release (GHCR push) futás:**
  <https://github.com/BEszti03/lovaspont/actions/runs/49123197102>
  — image: `ghcr.io/beszti03/lovaspont/api:v0.1.0`, digest
  `sha256:ef32e02bbc4845391fe42144eb2265140008416c2c42aef6a684763b31060037`
- **Branch protection:** alkalmazva a `main` ágra, export:
  [`24-branch-protection-applied.json`](../evidence/24-branch-protection-applied.json)
  (részletek: [`BRANCH_PROTECTION.md`](BRANCH_PROTECTION.md)).

## Összefoglaló ponttérkép

| Terület | Pont | Bizonyíték |
| --- | --- | --- |
| Alap – rendszerhatár | 5 | [`ARCHITECTURE.md`](ARCHITECTURE.md), [`diagrams/`](diagrams/) |
| Alap – setup és repo | 5 | [`README.md`](../README.md), [`01-clean-machine.log`](../evidence/01-clean-machine.log), [`.env.example`](../.env.example) |
| Szállítás – CI | 9 | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`07-ci-local.log`](../evidence/07-ci-local.log), [`06-red-run.log`](../evidence/06-red-run.log) |
| Szállítás – artifact és security | 7 | [`09-security-scan.log`](../evidence/09-security-scan.log), [`10-secret-scan-red-run.log`](../evidence/10-secret-scan-red-run.log), [`10b-trivy-critical-red-run.log`](../evidence/10b-trivy-critical-red-run.log), [`sbom.spdx.json`](../evidence/sbom.spdx.json), [`11-image-digest.txt`](../evidence/11-image-digest.txt) |
| Szállítás – deployment és rollback | 9 | [`12-deploy-staging.log`](../evidence/12-deploy-staging.log), [`13-deploy-production.log`](../evidence/13-deploy-production.log), [`14-failed-release-and-rollback.log`](../evidence/14-failed-release-and-rollback.log) |
| Üzemeltetés – GitOps | 5 | [`deploy/`](../deploy/), [`11-argocd-applications.txt`](../evidence/11-argocd-applications.txt), [`11-argocd-staging.yaml`](../evidence/11-argocd-staging.yaml) |
| Üzemeltetés – IaC | 5 | [`infra/terraform/`](../infra/terraform/), [`15-terraform-plan.log`](../evidence/15-terraform-plan.log), [`16-terraform-apply.log`](../evidence/16-terraform-apply.log) |
| Üzemeltetés – observability és SLO | 7 | [`SLO.md`](SLO.md), [`17-load-test.log`](../evidence/17-load-test.log), [`18-prometheus-slo.txt`](../evidence/18-prometheus-slo.txt), [`19-prometheus-alerts.json`](../evidence/19-prometheus-alerts.json), [`20-grafana-dashboard.png`](../evidence/20-grafana-dashboard.png) |
| Üzemeltetés – recovery | 4 | [`21-backup.log`](../evidence/21-backup.log), [`22-restore.log`](../evidence/22-restore.log), [`RUNBOOK.md`](RUNBOOK.md) |
| AI-audit | 4 | [`AI_AUDIT.md`](AI_AUDIT.md) |

## 1. Alap

### 1.1 Rendszerhatár

- C4 context és container diagram: [`ARCHITECTURE.md`](ARCHITECTURE.md),
  [`diagrams/c4-context.mmd`](diagrams/c4-context.mmd),
  [`diagrams/c4-container.mmd`](diagrams/c4-container.mmd).
- A dokumentum külön felsorolja, mi van a rendszerhatáron belül (API,
  PostgreSQL, migrációk, image, deploy, IaC, observability), mi van kívül
  (auth, fizetés, e-mail, felhő), és mit mockolunk/miért (Alertmanager
  receiver, helyi Git szerver).
- Az adatmodell: [`diagrams/er-model.mmd`](diagrams/er-model.mmd).
- Négy dokumentált felhasználói folyamat, köztük hiba/rollback és restore:
  [`USER_FLOWS.md`](USER_FLOWS.md).

### 1.2 Tiszta gépes setup

- README: `git clone` → `docker compose up -d --build` → `scripts/wait-for-health.sh`
  → `curl localhost:8000/health`.
- Friss clone-ból, külön portokon futtatott próba:
  [`01-clean-machine.log`](../evidence/01-clean-machine.log). Ebben a
  clone commitja, a compose indítás, a health válasz, az E2E teszt és a
  futó konténerek listája szerepel.
- A repository struktúrája: `app/`, `tests/`, `infra/`, `deploy/`, `docs/`,
  `observability/`, `scripts/`, `.github/workflows/`.
- Nincs valódi secret: [`.env.example`](../.env.example) és
  [`deploy/base/secret.yaml`](../deploy/base/secret.yaml) csak dokumentált
  dummy értékeket tartalmaz; a gitleaks a teljes történetet vizsgálja.

## 2. Szállítás

### 2.1 CI

A [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) lépései:

1. `Lint` – ruff check + format check;
2. `Unit tests` – tiszta szabálytesztek;
3. `Integration tests (real PostgreSQL)` – GitHub Actions service container;
4. `E2E user journey (compose)` – valódi API + PostgreSQL, a kötelező út;
5. `Image build, SBOM and security scans` – build, gitleaks, Trivy fs/image,
   Syft SBOM, artifact feltöltés;
6. `CI required` (`ci-ok`) – minden fentit kötelezővé tesz.

A lokális megfelelő teljes zöld futása:
[`07-ci-local.log`](../evidence/07-ci-local.log). Ebben a lint, a 8 unit,
a 10 integrációs és az 1 E2E teszt, valamint a security scan is sikeres.
A kötelező felhasználói út külön naplója:
[`05-e2e-test.log`](../evidence/05-e2e-test.log).

**GitHub-hosted zöld futás:** <https://github.com/BEszti03/lovaspont/actions/runs/49122163665>
(a lint, unit, integráció, E2E, security és `CI required` job is zöld).
A korábbi, Syft-szintaxis hibát találó piros futás:
<https://github.com/BEszti03/lovaspont/actions/runs/49121910602>.

**Szándékosan piros futás:** egy külön PR-branchben elrontott unit teszt:
<https://github.com/BEszti03/lovaspont/actions/runs/49122474955>
(`Unit tests` és `CI required` failure). A PR-t nem merge-eltük, így a
`main` zöld maradt. Helyi, azonnal reprodukálható piros futás:
[`06-red-run.log`](../evidence/06-red-run.log) (`1 failed, 7 passed`,
exit 1).

**Branch protection:** alkalmazva a GitHubon. A `CI required` check
kötelező, PR szükséges (0 jóváhagyó review, mert egyéni projekt), force push
és branch törlés tiltott, adminokra is érvényes. Export:
[`24-branch-protection-applied.json`](../evidence/24-branch-protection-applied.json),
konfiguráció: [`branch-protection.json`](branch-protection.json),
leírás: [`BRANCH_PROTECTION.md`](BRANCH_PROTECTION.md).

### 2.2 Artifact és security

- A saját image commit-sha taggel épül (`lovaspont/api:1afc2f2`), a base
  image-ek tag + digest formában rögzítettek a `Dockerfile`-ban és a
  compose/manifestekben.
- A release workflow GHCR-be pushol, és a **digestet** írja a deploy
  overlaybe; `latest` sehol nincs. A release futás sikeres volt:
  <https://github.com/BEszti03/lovaspont/actions/runs/49123197102>.
  Pusholt artifact: `ghcr.io/beszti03/lovaspont/api:v0.1.0` és
  `:sha-4eee08231eb5`, digest
  `sha256:ef32e02bbc4845391fe42144eb2265140008416c2c42aef6a684763b31060037`
  ([`25-ghcr-release.txt`](../evidence/25-ghcr-release.txt)).
- Image digest bizonyíték: [`11-image-digest.txt`](../evidence/11-image-digest.txt)
  (Docker image ID + containerd manifest digest `sha256:cb16b516...`).
- SBOM: [`sbom.spdx.json`](../evidence/sbom.spdx.json) (Syft, SPDX 2.3).
- Trivy fs + image: [`09-security-scan.log`](../evidence/09-security-scan.log),
  [`trivy-fs.json`](../evidence/trivy-fs.json),
  [`trivy-image.json`](../evidence/trivy-image.json). A saját image nem
  tartalmaz CRITICAL sebezhetőséget; a kapu CRITICAL esetén megbukik.
- Secret scan: [`gitleaks.json`](../evidence/gitleaks.json) (üres),
  [`09-security-scan.log`](../evidence/09-security-scan.log) „no leaks found”.
- **Piros security futás:** szándékosan generált AWS-kulcs külön
  teszt-repóban → gitleaks exit 1:
  [`10-secret-scan-red-run.log`](../evidence/10-secret-scan-red-run.log).
  Szándékosan sebezhető base image → Trivy 7 CRITICAL, exit 1:
  [`10b-trivy-critical-red-run.log`](../evidence/10b-trivy-critical-red-run.log).

### 2.3 Deployment és rollback

- Két környezet: `lovaspont-staging` (2 replica) és `lovaspont-prod`
  (3 replica), külön PostgreSQL StatefulSet + PVC.
- Sikeres staging deploy, image `1afc2f2`:
  [`12-deploy-staging.log`](../evidence/12-deploy-staging.log).
- Ugyanaz az immutábilis tag productionbe:
  [`13-deploy-production.log`](../evidence/13-deploy-production.log).
- **Szándékosan hibás release** (`sha-missing-...` tag): a rollout nem lett
  egészséges, a script észlelte, `git revert`-tel visszaállt az előző jó
  commitra, majd a régi verzió health és smoke ellenőrzése sikeres:
  [`14-failed-release-and-rollback.log`](../evidence/14-failed-release-and-rollback.log).
- A rollback mechanizmus: `scripts/rollback.sh <env>` (`git revert` +
  push + Argo sync + health gate). Leírás: [`RUNBOOK.md`](RUNBOOK.md) 4. szakasz.
- A health gate nem csak az Argo státuszt nézi, hanem a commit revisiont, a
  futó image tagjét/digestjét, a `rollout status`-t és a smoke tesztet
  (commit `08991b6`).

## 3. Üzemeltetés

### 3.1 GitOps

- Kívánt állapot Gitben: [`deploy/base`](../deploy/base),
  [`deploy/overlays/staging`](../deploy/overlays/staging),
  [`deploy/overlays/production`](../deploy/overlays/production).
- Argo CD AppProject + két Application:
  [`deploy/argocd/`](../deploy/argocd/). Automatikus sync, prune, self-heal.
- Az Argo CD állapota: [`11-argocd-applications.txt`](../evidence/11-argocd-applications.txt)
  (mindkét app `Synced/Healthy`), részletes staging Application:
  [`11-argocd-staging.yaml`](../evidence/11-argocd-staging.yaml).
- A deploy nem kézi `kubectl apply`: a `scripts/deploy.sh` commitolja a kívánt
  image-et, pusholja, majd az Argo szinkronizál. A commitok:
  `2321168` (staging), `cbfab30` (production), `a1f73f9` (a digest-kísérlet
  visszavonása után a tiszta tag-alapú állapot). A deploy commitok a
  `1afc2f2` alkalmazás-commitból épült image-et rögzítik.

### 3.2 IaC

- [`infra/terraform/main.tf`](../infra/terraform/main.tf): névterek,
  AppProject, staging és production Application, a `repo_url` változóval.
- [`infra/terraform/versions.tf`](../infra/terraform/versions.tf): pinelt
  provider és `terraform.lock.hcl`.
- `terraform plan` (5 erőforrás hozzáadása):
  [`15-terraform-plan.log`](../evidence/15-terraform-plan.log).
- `terraform apply` (5 hozzáadva, 0 változás, 0 törlés):
  [`16-terraform-apply.log`](../evidence/16-terraform-apply.log).
- Teljes újraépítés egy paranccsal: `REPO_URL=... make bootstrap`
  ([`scripts/bootstrap-all.sh`](../scripts/bootstrap-all.sh)), amely kindet +
  Argo CD-t telepít, image-et buildel/loadol, majd Terraformmal létrehozza a
  névtereket és Argo Applicationöket. Részletek:
  [`RUNBOOK.md`](RUNBOOK.md) 3. szakasz.

### 3.3 Observability és SLO

- `/metrics` Prometheus-formátumban; a metrikákra épülő dashboard és
  riasztások a [`observability/`](../observability/) alatt.
- Strukturált JSON logok request ID-vel: minta
  [`23-structured-log-sample.jsonl`](../evidence/23-structured-log-sample.jsonl);
  a formázó: [`app/logging_setup.py`](../app/logging_setup.py).
- Grafana dashboard provisioning:
  [`observability/grafana/dashboards/lovaspont.json`](../observability/grafana/dashboards/lovaspont.json).
  Terhelés közbeni screenshot:
  [`20-grafana-dashboard.png`](../evidence/20-grafana-dashboard.png).
- SLO-k és error budget számítás: [`SLO.md`](SLO.md).
  - `POST /bookings`: 99,5% nem 5xx, 30 nap;
  - p99 < 500 ms;
  - 30 napos hibakeret 216 perc (3 óra 36 perc).
- Terhelés: [`17-load-test.log`](../evidence/17-load-test.log) (326 kérés,
  40 szándékos 5xx). Prometheus értékek:
  [`18-prometheus-slo.txt`](../evidence/18-prometheus-slo.txt)
  (5xx arány 16,3%, burn rate 32,5x).
- **Aktív riasztás:** [`19-prometheus-alerts.json`](../evidence/19-prometheus-alerts.json)
  (`LovasPontHighErrorBudgetBurn`, state `firing`) és
  [`19-alertmanager-alerts.json`](../evidence/19-alertmanager-alerts.json)
  (`status: active`). A riasztás szándékos hibával lett kiváltva.

### 3.4 Recovery

- Mentés: [`21-backup.log`](../evidence/21-backup.log) (3 ló, 3 oktató,
  120 foglalás; dump méret és sha256).
- **Kipróbált visszaállítás üres adatbázisba**: [`22-restore.log`](../evidence/22-restore.log)
  (azonos darabszámok, azonos foglalás-checksum, 1 s).
- Automatizált mentés: `docker compose --profile ops up -d backup` óránkénti
  loop; k8s opcionális CronJob: [`deploy/ops/backup-cronjob.yaml`](../deploy/ops/backup-cronjob.yaml).
- RPO 1 óra, RTO 15 perc, a runbook a 6. szakaszban. A helyben mért restore
  1 s, a 15 perces RTO konzervatív (dokumentáció, ellenőrzés, újraindítás).

## 4. AI-audit

[`AI_AUDIT.md`](AI_AUDIT.md) 10 bejegyzést tartalmaz, ebből 7
elutasított/módosított javaslat. Minden bejegyzésnél szerepel a javaslat, a
döntés, az indok és a bizonyíték (commit, fájl, teszt vagy scan).

Példák:

- `latest` tag → elutasítva, commit-sha tag + digest;
- Testcontainers → elutasítva, CI service container + compose;
- async SQLAlchemy → elutasítva, szinkron + sorzárolás;
- csak Argo státusz health gate → elutasítva, commit/image/rollout ellenőrzés
  (commit `08991b6`);
- backup CronJob az Argo appban → elutasítva, külön ops manifest
  (commit `f89faa2`);
- digest-only pinning a helyi kind image-re → elutasítva, mert a kubelet
  `ImagePullBackOff`-ba futott; helyben commit tag, registryben digest.

## 5. Reprodukciós parancsok

```bash
# teljes helyi stack
docker compose up -d --build
scripts/wait-for-health.sh

# lokális CI (lint, unit, integráció, E2E, security)
make ci

# bizonyítékok újragenerálása
scripts/load.sh
.venv/bin/python scripts/screenshot-dashboard.py
scripts/backup.sh
scripts/restore.sh "$(ls -t backups/*.dump | head -1)"

# GitOps (kind + Argo CD)
scripts/bootstrap-cluster.sh
REPO_URL=<elérhető git url> KUBE_CONTEXT=kind-lovaspont scripts/bootstrap-gitops.sh
KIND_CLUSTER=lovaspont scripts/deploy.sh staging
KIND_CLUSTER=lovaspont SKIP_BUILD=1 scripts/deploy.sh production <tag>
KIND_CLUSTER=lovaspont scripts/demo-rollback.sh
```

## 6. Ismert korlátok / következő lépés

- A GitHub Actions futáslinkek a repó publikálása után pótolhatók; a
  workflow-k és a branch protection konfiguráció készen állnak.
- A helyi kind labor Git-szervere (`infra/local-kind/`) csak a bemutatóhoz
  kell; élesben a GitHub remote-ot kell használni.
- A digest-only deploy a helyi `kind load` image-re nem működik
  (`ImagePullBackOff`), ezért a helyi overlay commit taget használ; a GHCR
  release workflow digestet pinel. Ezt a kísérletet a `8e433a4` commit és
  annak `a1f73f9` revertje dokumentálja.
- **GitHub-oldali deploy:** a release workflow deploy jobjai szándékosan
  `ENABLE_GITOPS_DEPLOY=true` mögé vannak kapuzva, mert a GitHub-hosted
  runner nem éri el a helyi kind klasztert. A valódi kétkörnyezetes deploy,
  health check és rollback a helyi kind + Argo CD útvonalon bizonyított
  (`12–14` naplók); a klaszter-hozzáférés beállítása után ugyanazok a
  scriptek futnának a GitHubon is.
- **GHCR package láthatóság:** az artifact push bizonyított; ha a tanárnak
  névtelenül is látnia kell, a package visibility-t a GitHub Packages
  beállításban public-ra kell állítani (a repó public, a package alapból
  privát lehet).
