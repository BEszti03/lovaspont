# Runbook

Ez a dokumentum a rendszer indítását, deployolását, rollbackjét, mentését és
helyreállítását írja le. A bizonyítékok a [`../evidence/`](../evidence/) mappában
vannak.

## 1. Helyi futtatás (tiszta gép)

```bash
git clone <repository-url> lovaspont
cd lovaspont
docker compose up -d --build
scripts/wait-for-health.sh
curl -s http://localhost:8000/health
```

Elvárt: `{"status":"ok","database":"ok","version":"0.1.0"}`.

Ha a 8000/5432/9090/3000/9093 port foglalt, másolj `.env.example`-t `.env`
néven, és írd át a portokat, majd `docker compose up -d`. A stack neve
`lovaspont`; több stack esetén `COMPOSE_PROJECT_NAME` is állítható (a
top-level `name` helyett a compose verziótól függően a `-p` kapcsoló a
legegyszerűbb).

```bash
docker compose ps
docker compose logs -f api
docker compose down          # megállítás
docker compose down -v       # adatok és volume-ok törlése
```

## 2. Tesztek és scanek

```bash
make venv
make lint
make test                    # compose db + valódi PostgreSQL teszt DB
make test-e2e                # futó stack ellen
make security                # gitleaks, trivy, syft
make ci                      # lokális CI teljes lánc
```

A `make test` a `lovaspont_test` adatbázist használja; ezt a compose db init
scriptje hozza létre. A tesztek a séma előtt `alembic upgrade head`-et
futtatnak.

## 3. Deploy helyi kind klaszterre

### 3.1 Klaszter és Argo CD

```bash
scripts/bootstrap-cluster.sh
```

Ez létrehozza a `lovaspont` kind klasztert, telepíti az Argo CD-t (pinelt
`v3.5.3`), és kiírja az admin jelszót. A jelszó nem kerül a repóba.

### 3.2 Git remote

Az Argo CD-nek egy általa elérhető Git repository kell. Éles/iskolai
használatnál ez a GitHub remote. A repóban lévő helyi laborhoz (internet
nélkül) a `infra/local-kind/git-server.yaml` manifest szolgál:

```bash
# 1) git-daemon image (csak a laborhoz)
docker build -f infra/local-kind/git-daemon.Dockerfile \
  -t lovaspont/git-daemon:0.1.0 .
docker save lovaspont/git-daemon:0.1.0 \
  | docker exec -i <kind-node> ctr -n k8s.io images import -

# 2) szerver
kubectl apply -f infra/local-kind/git-server.yaml
kubectl -n gitops-system rollout status deployment/lovaspont-git

# 3) üres bare repo bemásolása a szerverre
git init --bare /tmp/lovaspont.git
kubectl -n gitops-system cp /tmp/lovaspont.git \
  <git-pod>:/srv/git/lovaspont.git
kubectl -n gitops-system exec <git-pod> -- \
  git --git-dir=/srv/git/lovaspont.git symbolic-ref HEAD refs/heads/main

# 4) push egy port-forwardon keresztül
kubectl -n gitops-system port-forward svc/lovaspont-git 9419:9418 &
git remote add origin git://localhost:9419/lovaspont.git
git push -u origin main
```

Az Argo CD által használt URL ekkor:

```text
git://lovaspont-git.gitops-system.svc.cluster.local/lovaspont.git
```

Ez a szakasz **csak a lokális GitOps-bemutatóhoz** kell; GitHub remote
esetén egyszerűen a `REPO_URL`-t kell megadni.

### 3.3 IaC és Argo Applicationök

```bash
export KUBECONFIG="$HOME/.kube/config"
REPO_URL="git://lovaspont-git.gitops-system.svc.cluster.local/lovaspont.git" \
KUBE_CONTEXT="kind-lovaspont" \
scripts/bootstrap-gitops.sh
```

Ez `terraform init` + `apply`-jel létrehozza a `lovaspont-staging` és
`lovaspont-prod` névtereket, az AppProjectet és a két Applicationt. A
Terraform state lokális, a `.gitignore` kizárja.

### 3.4 Image és deploy

```bash
# staging: build + kind load + Git commit + Argo sync + health gate
KIND_CLUSTER=lovaspont scripts/deploy.sh staging

# production: ugyanaz az immutábilis tag
KIND_CLUSTER=lovaspont SKIP_BUILD=1 scripts/deploy.sh production <tag>

# vagy egyszerre
KIND_CLUSTER=lovaspont make deploy
```

A script a `deploy/overlays/<env>/kustomization.yaml` `newTag` mezőjét
frissíti, commitol és pushol. Az Argo CD automatikusan szinkronizál; a script
megvárja a **konkrét** commit revisiont és a futó Deployment image-et, majd
smoke tesztet futtat. Ha bármi eltér, automatikusan rollbackel.

## 4. Rollback

### 4.1 Automatikus (deploy közben)

Ha a health gate elbukik, a `scripts/deploy.sh` meghívja a
`scripts/rollback.sh <env>`-et. Ez a legutóbbi `deploy(...)` commitot
`git revert`-tel visszavonja, pusholja, és megvárja az előző verzió
egészségét. A teljes napló:
[`../evidence/14-failed-release-and-rollback.log`](../evidence/14-failed-release-and-rollback.log).

### 4.2 Manuális

```bash
# a HEAD legyen a rollbackelni kívánt deploy/release commit
git log --oneline -5
scripts/rollback.sh staging
scripts/rollback.sh production
```

Ha a HEAD nem deploy commit, a script biztonsági okból leáll. Ilyenkor a
kívánt commitot előbb `git revert <sha>`-val kell visszavonni.

GitHubon ugyanez a `Rollback` workflow (`workflow_dispatch`) vagy a
`release.yml` health gate automatikus revertje.

### 4.3 Szándékos hibás release bizonyítása

```bash
KIND_CLUSTER=lovaspont scripts/demo-rollback.sh
```

Nem létező image tagot deployol; a rollout nem lesz egészséges, a script
észleli, revertel, majd ellenőrzi a régi verziót. Elvárt: nem nulla exit
kód a hibás release-re, majd sikeres rollback.

## 5. Megfigyelhetőség és riasztás

```bash
scripts/load.sh                 # forgalom + szándékos 5xx (staging/dev)
curl -s localhost:9090/api/v1/alerts | jq .
curl -s localhost:9093/api/v2/alerts | jq .
```

Dashboard: <http://localhost:3000/d/lovaspont-overview>. A screenshot
elkészítése:

```bash
.venv/bin/python scripts/screenshot-dashboard.py
```

Riasztás kiváltása: a load script 40 db 5xx választ küld a `POST /bookings`
végpontra (az `ENABLE_FAULT_INJECTION=true` és az `x-fault-inject: 500`
header esetén). A burn rate > 14,4x, a riasztás 1 perc után aktív.
Részletek: [`SLO.md`](SLO.md).

Ha az API-t nem éri el a Prometheus:

```bash
curl -s localhost:9090/api/v1/targets | jq '.data.activeTargets[] | {health,lastError}'
docker compose logs prometheus
```

## 6. Mentés és visszaállítás

### 6.1 Mentés

```bash
scripts/backup.sh
# -> backups/lovaspont-YYYYmmdd-HHMMSS.dump + sha256
```

Automatikus, óránkénti mentés a compose `ops` profile-lal:

```bash
docker compose --profile ops up -d backup
docker compose logs -f backup
```

A k8s klaszterben a [`../deploy/ops/backup-cronjob.yaml`](../deploy/ops/backup-cronjob.yaml)
órákénti CronJobot és 1 GiB-os PVC-t definiál. Ez szándékosan nincs az Argo
Applicationben, mert a `WaitForFirstConsumer` PVC az első jobig `Pending`,
és az Application health státuszát `Progressing`-en tartaná. Alkalmazás:
`kubectl apply -f deploy/ops/backup-cronjob.yaml`.

### 6.2 Visszaállítás üres adatbázisba

```bash
DUMP=$(ls -t backups/*.dump | head -1)
scripts/restore.sh "$DUMP"
```

A script:

1. létrehozza a `lovaspont_restore` adatbázist (vagy a `TARGET_DB`-t);
2. `pg_restore --no-owner --no-privileges`-szel betölt;
3. összeveti a lovak/oktatók/foglalások darabszámát és a foglalások
   md5 checksumját a forrással;
4. csak egyezés esetén lép ki 0-val.

Mért eredmény: 3 ló, 3 oktató, 120 foglalás, azonos checksum, 1 s alatt
([`../evidence/22-restore.log`](../evidence/22-restore.log)).

### 6.3 RPO / RTO

| Cél | Érték | Indok |
| --- | --- | --- |
| RPO | 1 óra | óránkénti logikai mentés (compose ops / k8s CronJob) |
| RTO | 15 perc | dokumentált restore + ellenőrzés; helyben mért 1 s |
| Mentés megőrzés | 2 nap (script) / 24 óra (CronJob) | kis rendszer, kevés adat |

A `scripts/backup.sh` manuálisan is futtatható; a leghosszabb adatvesztés
a legutolsó sikeres mentés óta eltelt idő.

### 6.4 Helyreállítási forgatókönyv

1. Állítsd le a hibás API-t (rollback vagy scale 0), hogy ne írjon a sérült DB-be.
2. Válaszd ki a legutolsó jó dumpot, ellenőrizd a sha256-ot.
3. `scripts/restore.sh <dump>` egy **üres** adatbázisba.
4. Ellenőrizd a darabszámot/checksumot, majd indítsd el az API-t az új
   `DATABASE_URL`-lel.
5. Futtass smoke tesztet és egy foglalást; nézd meg a dashboardot.
6. Írj rövid postmortemot: idővonal, gyökér ok, megelőzés.

## 7. Incident checklist

1. Riasztás: `LovasPontHighErrorBudgetBurn`, `LovasPontBookingLatencyHigh`
   vagy `LovasPontApiDown`.
2. Dashboard: 5xx arány, p99, melyik végpont romlott.
3. `kubectl -n <ns> get pods` / `describe` / `logs`; Argo Application health.
4. Ha új release-hez köthető → `scripts/rollback.sh <env>`.
5. Ha DB/adat hiba → restore a 6. szakasz szerint.
6. Ellenőrzés: `/health`, smoke, egy valódi foglalás, riasztás megszűnése.
7. Utólagos dokumentálás az `evidence/` mappába.

## 8. Hibaelhárítás

| Tünet | Ok / megoldás |
| --- | --- |
| `port is already allocated` | `.env`-ben állítsd át az `API_PORT`/`DB_PORT`/stb. értékeket |
| `kind load` „failed to detect containerd snapshotter” | a `build-image.sh` automatikusan `docker save | ctr import` fallbacket használ |
| Argo Application `Progressing` | hiányzó image, nem kész PostgreSQL, vagy Pending PVC; `kubectl describe` |
| `failed to resolve host 'postgres'` | a migrate init konténer megvárja a DB-t; ha tartós, nézd a postgres StatefulSetet |
| Deploy „running image” hiba | az image tag nem került be a kind node-ba; futtasd a buildet `KIND_CLUSTER`-rel |
| Gitleaks a dummy jelszóra panaszkodik | a `.gitleaks.toml` csak a két dokumentált dummy értékre enged; valódi secretet ne adj hozzá |
| Trivy CRITICAL | frissítsd a base image-et vagy a függőséget; ne kapcsold ki a kaput |

## 9. Secret-kezelés

- A repóban nincs valódi secret; a `.env` gitignore-olt.
- A Kubernetes Secret manifest csak hamis, helyi értékeket tartalmaz.
- Élesben: External Secrets / Sealed Secrets / SOPS, rövid életű DB-jelszó,
  és a secret soha nem kerül a Git-történetbe.
- A `gitleaks` a teljes történetet vizsgálja; a CI megbukik találat esetén.

## 10. Takarítás

```bash
docker compose --profile ops down -v
kind delete cluster --name lovaspont
rm -rf infra/terraform/.terraform infra/terraform/terraform.tfstate*
```

A lokális labor git szerver erőforrásai a klaszterrel együtt törlődnek.
