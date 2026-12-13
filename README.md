# LovasPont

[![CI](https://github.com/BEszti03/lovaspont/actions/workflows/ci.yml/badge.svg)](https://github.com/BEszti03/lovaspont/actions/workflows/ci.yml)
[![Release](https://github.com/BEszti03/lovaspont/actions/workflows/release.yml/badge.svg)](https://github.com/BEszti03/lovaspont/actions/workflows/release.yml)

Istálló- és lovaglóóra-foglaló rendszer, amelynek a hangsúlya nem az üzleti
logikán, hanem a **reprodukálható szállítási és üzemeltetési folyamaton** van:
konténerizált alkalmazás, valódi PostgreSQL, automatizált tesztek, CI,
verziózott artifact, sebezhetőség- és secret-scan, két környezet, GitOps
kiadás, rollback, metrikák, SLO-riasztás, mentés és kipróbált visszaállítás.

A részletes rendszerhatár és döntések: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).  
Bizonyítékok pontozási szempontonként: [`docs/EVIDENCE.md`](docs/EVIDENCE.md).  
Felhasználói folyamatok: [`docs/USER_FLOWS.md`](docs/USER_FLOWS.md).  
Üzemeltetési lépések: [`docs/RUNBOOK.md`](docs/RUNBOOK.md).  
AI-használat: [`docs/AI_AUDIT.md`](docs/AI_AUDIT.md).

## Gyors indítás tiszta gépen (Docker)

Előfeltétel: Docker Engine és Docker Compose v2. Nem kell Python a futtatáshoz.

```bash
git clone https://github.com/BEszti03/lovaspont.git lovaspont
cd lovaspont

docker compose up -d --build
scripts/wait-for-health.sh

curl -s http://localhost:8000/health
# {"status":"ok","database":"ok","version":"0.1.0"}
```

Ez elindítja az API-t, a PostgreSQL-t, a migrációs/seed jobot, a Prometheust,
az Alertmanagert és a Grafana dashboardot. A tiszta gépes próba kimenete:
[`evidence/01-clean-machine.log`](evidence/01-clean-machine.log).

| Szolgáltatás | URL |
| --- | --- |
| API | http://localhost:8000 |
| OpenAPI/Swagger | http://localhost:8000/docs |
| Prometheus | http://localhost:9090 |
| Alertmanager | http://localhost:9093 |
| Grafana (anonim viewer) | http://localhost:3000 |

A portok a `.env` fájlban felülírhatók; `.env` nélkül is működik, mert minden
értéknek biztonságos, helyi fejlesztői alapértéke van. A `.env.example` csak
nyilvánvalóan hamis értékeket tartalmaz.

Leállítás: `docker compose down`, adatokkal együtt: `docker compose down -v`.

## Kötelező felhasználói út

A feladat 4. pontja szerinti út valódi HTTP-n, valódi PostgreSQL-lel fut:

1. lovas lekérdezi a szabad lovakat (`GET /horses/available`),
2. foglal (`POST /bookings` → 201),
3. a foglalás megjelenik a listában (`GET /bookings`),
4. ugyanarra az időpontra a második foglalás `409`-cel elutasításra kerül.

```bash
make test-e2e      # futó compose stack ellen
# vagy:
.venv/bin/pytest tests/e2e -m e2e -q
```

Bizonyíték: [`evidence/05-e2e-test.log`](evidence/05-e2e-test.log). A CI
ugyanezt a tesztet futtatja a `docker compose` stack ellen, és a pipeline
bukik, ha bármely lépés elromlik.

## API

| Metódus | Útvonal | Leírás | Válasz |
| --- | --- | --- | --- |
| GET | `/horses` | lovak listája | 200 |
| GET | `/horses/available?start=&end=` | adott időszakban szabad lovak | 200 / 422 |
| GET | `/instructors` | oktatók listája | 200 |
| POST | `/bookings` | új foglalás | 201 / 409 / 422 |
| GET | `/bookings` | foglalások listája | 200 |
| DELETE | `/bookings/{id}` | foglalás törlése | 204 / 404 |
| GET | `/health` | életjel + adatbázis-ellenőrzés | 200 / 503 |
| GET | `/live` | liveness (adatbázis nélkül) | 200 |
| GET | `/metrics` | Prometheus-metrikák | 200 |

Példa foglalásra:

```bash
curl -s -X POST http://localhost:8000/bookings \
  -H 'content-type: application/json' \
  -d '{
    "horse_id": 1,
    "instructor_id": 1,
    "rider_name": "Kis Anna",
    "start_time": "2027-06-01T09:00:00Z",
    "end_time": "2027-06-01T10:00:00Z"
  }'
```

Üzleti szabályok (környezeti változóval konfigurálhatók):

- egy ló és egy oktató ugyanabban az időszakban nem foglalható kétszer;
- egy ló legfeljebb `MAX_DAILY_HOURS` (alapértelmezés 4) órát kaphat naponta;
- két foglalás között ugyanazon lónál legalább `MIN_GAP_MINUTES` (30) perc szünet kell;
- egy foglalás legfeljebb `MAX_BOOKING_HOURS` (4) óra, és ugyanarra az UTC-napra esik;
- a ló és az oktató sorai tranzakción belül zárolódnak, így párhuzamos kérés sem
  tud dupla foglalást létrehozni (integrációs teszt bizonyítja).

## Tesztek és minőség

```bash
make venv            # .venv + requirements-dev.txt
make lint            # ruff check + format check
make test            # unit + integráció valódi PostgreSQL-lel
make test-e2e        # futó stack ellen
make security        # gitleaks + Trivy fs/image + Syft SBOM
make ci              # a GitHub Actions lokális megfelelője
```

A tesztek három szinten futnak:

- **unit**: tiszta szabályfüggvények (átfedés, 30 perces határ, napi limit);
- **integráció**: valódi PostgreSQL, migráció, API és párhuzamosság;
- **E2E**: a 4. pont felhasználói útja valódi HTTP-n és futó konténeren.

A négy dokumentált folyamat (foglalás, ütközés, törlés, hiba/rollback és
restore): [`docs/USER_FLOWS.md`](docs/USER_FLOWS.md).

## CI/CD és biztonság

A GitHub Actions workflow-k a `.github/workflows/` alatt vannak:

- `ci.yml`: lint, unit, integráció (PostgreSQL service), E2E (compose),
  image build, gitleaks, Trivy fs/image, Syft SBOM, artifact feltöltés,
  kötelező `ci-ok` kapu;
- `release.yml`: verziózott GHCR image **digesttel**, scan gate a publikálás
  előtt, staging → production GitOps promóció, health gate, hiba esetén rollback;
- `rollback.yml`: manuális, Git-revert alapú rollback.

Az alkalmazás és a támogató szolgáltatások base image-ei tag + digest
kombinációval rögzítettek, a deploy pedig commit-sha taget használ (`latest`
sehol). A secret-scan a teljes Git-történetet vizsgálja; a megtalált valódi
secret vagy CRITICAL sebezhetőség megbuktatja a buildet. A scanekhez
`gitleaks 8.30.1`, `trivy 0.77.0` és `syft 1.57.2` szükséges (a CI ezeket
pineli); ezek nélkül a `make test` és a compose út továbbra is működik. Bizonyítékok: [`evidence/09-security-scan.log`](evidence/09-security-scan.log),
[`evidence/10-secret-scan-red-run.log`](evidence/10-secret-scan-red-run.log),
[`evidence/10b-trivy-critical-red-run.log`](evidence/10b-trivy-critical-red-run.log),
[`evidence/sbom.spdx.json`](evidence/sbom.spdx.json).

A repó: <https://github.com/BEszti03/lovaspont>.
Zöld CI-futás: <https://github.com/BEszti03/lovaspont/actions/runs/49122163665>.
Szándékosan piros (elutasított) PR-futás:
<https://github.com/BEszti03/lovaspont/actions/runs/49122474955>.
Release (GHCR push): <https://github.com/BEszti03/lovaspont/actions/runs/49123197102>
— `ghcr.io/beszti03/lovaspont/api:v0.1.0`, digest
`sha256:ef32e02bbc...` ([`evidence/25-ghcr-release.txt`](evidence/25-ghcr-release.txt)).
A `main` ágon a `CI required` check kötelező, a force push és a törlés
tiltott; az alkalmazott beállítás exportja:
[`evidence/24-branch-protection-applied.json`](evidence/24-branch-protection-applied.json).

## Deployment, GitOps, IaC

A helyi fejlesztés **Docker Compose**, a szállítási bizonyíték **kind +
Argo CD + Kustomize**, a környezet pedig **Terraform** leírásából épül.
A delivery útvonalhoz `kind >= 0.26`, `kubectl` és `terraform >= 1.6`
szükséges; az Argo CD-t a bootstrap script telepíti.

```bash
# egy paranccsal: kind + Argo CD + kezdő image + Terraform + Argo appök
REPO_URL=git://.../lovaspont.git make bootstrap

# későbbi kiadás: build + kind load + Git commit + Argo sync + health gate
KIND_CLUSTER=lovaspont scripts/deploy.sh staging
KIND_CLUSTER=lovaspont SKIP_BUILD=1 scripts/deploy.sh production <tag>

# szándékosan hibás release észlelése és automatikus rollback
scripts/demo-rollback.sh
```

A `deploy/` a kívánt állapot (Kustomize base + staging/production overlay +
Argo CD Applicationök), a `infra/terraform/` a névtereket és az Argo CD
Applicationöket kezeli, a `scripts/` a build/deploy/rollback/backup eszközöket.
Részletek: [`docs/RUNBOOK.md`](docs/RUNBOOK.md). Bizonyítékok:
[`evidence/12-deploy-staging.log`](evidence/12-deploy-staging.log),
[`evidence/13-deploy-production.log`](evidence/13-deploy-production.log),
[`evidence/14-failed-release-and-rollback.log`](evidence/14-failed-release-and-rollback.log),
[`evidence/15-terraform-plan.log`](evidence/15-terraform-plan.log),
[`evidence/16-terraform-apply.log`](evidence/16-terraform-apply.log).

## Megfigyelhetőség és SLO

- `/metrics` Prometheus-formátumban; strukturált JSON logok request ID-vel.
- Grafana dashboard: kérésszám, 5xx arány, POST /bookings p50/p95/p99,
  foglalási kimenetek, hibakeret-égetés, API up.
- SLO: a `POST /bookings` kérések 99,5%-a nem 5xx, 30 napos ablakban;
  a p99 latencia 500 ms alatt. Számítás és riasztási logika:
  [`docs/SLO.md`](docs/SLO.md).
- Riasztás: `LovasPontHighErrorBudgetBurn` (14.4x burn rate) és
  `LovasPontBookingLatencyHigh`. Szándékos hibával kiváltott, aktív riasztás:
  [`evidence/19-prometheus-alerts.json`](evidence/19-prometheus-alerts.json).
- Dashboard terhelés közben: [`evidence/20-grafana-dashboard.png`](evidence/20-grafana-dashboard.png).

## Mentés és helyreállítás

```bash
scripts/backup.sh
scripts/restore.sh backups/lovaspont-<időbélyeg>.dump
```

A restore egy üres adatbázisba tölt, majd darabszámot és checksumot ellenőriz.
Bizonyíték: [`evidence/21-backup.log`](evidence/21-backup.log),
[`evidence/22-restore.log`](evidence/22-restore.log). RPO/RTO és runbook:
[`docs/RUNBOOK.md`](docs/RUNBOOK.md).

## Repository struktúra

```text
app/                 FastAPI alkalmazás, modellek, szabályok, metrikák
alembic/             séma-migrációk (advisory lockkal)
tests/               unit / integration / e2e
observability/       Prometheus, Alertmanager, Grafana provisioning
deploy/              Kustomize base + staging/production + Argo CD apps
infra/terraform/     IaC: névterek és Argo CD Applicationök
infra/kind/          kind klaszter konfiguráció
infra/local-kind/    csak helyi laborhoz: Git-szerver
scripts/             build, deploy, rollback, backup, restore, security, load
docs/                architektúra, SLO, runbook, evidence, AI-audit
evidence/            futtatott parancsok kimenetei, scan-ek, screenshot
.github/workflows/   CI, release, rollback
```

## Szándékos korlátok

Fizetés, e-mail és valódi bejelentkezés nincs a rendszerben (a feladat
3.4 pontja). Az API-t hitelesítés nélkül, de kontrollált hálózaton kell
futtatni; ez egy tanuló/bemutató rendszer, nem éles lovarda szolgáltatás.
A `deploy/base/secret.yaml` és `.env.example` értékei nem valódi titkok.
Éles használat előtt External Secrets / SOPS / Sealed Secrets szükséges.
