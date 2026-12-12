# AI-audit

A projekt AI-asszisztenssel készült. Ez a napló a fontosabb javaslatokat, a
döntést (elfogadva / módosítva / elutasítva), az indoklást és a bizonyítékot
rögzíti. A napló nem azt bizonyítja, hogy az AI mindent jól javasolt, hanem
azt, hogy a javaslatokat a kód, a tesztek és a scanek alapján ellenőriztük,
és több javaslatot elutasítottunk vagy módosítottunk.

## 1. `latest` image tag használata – ELUTASÍTVA

**Javaslat:** a compose és a deployment használjon `latest` taget az egyszerű
frissítéshez.

**Döntés:** elutasítva. Minden saját image commit-sha taget kap, a base
image-ek tag + digest formában rögzítettek; a release workflow GHCR digestet
pinel. A deploy soha nem használ `latest`-et.

**Indok:** a `latest` nem reprodukálható, nem azonosítja egyértelműen a futó
artefaktot, és a rollback sem lenne determinisztikus.

**Bizonyíték:** [`Dockerfile`](../Dockerfile),
[`compose.yaml`](../compose.yaml),
[`deploy/base/deployment.yaml`](../deploy/base/deployment.yaml),
[`.github/workflows/release.yml`](../.github/workflows/release.yml)
(digest output), commit `0e53f09`.

## 2. Testcontainers az integrációs tesztekhez – ELUTASÍTVA

**Javaslat:** az integrációs tesztek indítsanak PostgreSQL-t
Testcontainersszel.

**Döntés:** elutasítva. A CI GitHub Actions service containerként indítja a
PostgreSQL-t, lokálisan pedig a compose `db` szolgáltatását használjuk külön
`lovaspont_test` adatbázissal.

**Indok:** így nincs plusz Docker-socket jogosultság és plusz könyvtár a
tesztekben; a CI-ban a service container natív, a helyi futtatás pedig
ugyanazt a compose stacket használja, amit a felhasználó is indít. A teszt
továbbra is valódi PostgreSQL-t használ, nem mockot.

**Bizonyíték:** [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
`integration` job, [`tests/integration/conftest.py`](../tests/integration/conftest.py),
[`evidence/04-integration-tests.log`](../evidence/04-integration-tests.log).

## 3. Async SQLAlchemy – ELUTASÍTVA

**Javaslat:** teljes async SQLAlchemy + asyncpg stack a jobb teljesítményért.

**Döntés:** elutasítva. Szinkron SQLAlchemy 2.0-t használunk, FastAPI
threadpoolban futtatja a szinkron végpontokat, a párhuzamosságot pedig
tranzakciós `SELECT ... FOR UPDATE` biztosítja.

**Indok:** a rendszer terhelése kicsi és DB-kötött; az async csak bonyolítaná
a tranzakció- és session-kezelést, miközben a helyes versenykezeléshez
továbbra is adatbázis-zárolás kell. A döntést a párhuzamos foglalási teszt
igazolja.

**Bizonyíték:** [`app/service.py`](../app/service.py),
[`tests/integration/test_bookings_api.py`](../tests/integration/test_bookings_api.py)
(`test_concurrent_requests_create_exactly_one_booking`), commit `a19f88a`.

## 4. Kubernetes kötelezővé tétele a helyi fejlesztéshez – MÓDOSÍTVA

**Javaslat:** minden futtatás kind klaszterben történjen, hogy a helyi és az
éles környezet azonos legyen.

**Döntés:** módosítva. A helyi fejlesztés és a clean-machine követelmény
Docker Compose; a Kubernetes + Argo CD a szállítási/GitOps bizonyíték.
Mindkettő ugyanazt az image-et és sémát használja.

**Indok:** a feladat kritikus minimuma a `git clone` + `docker compose up`
út; a klaszter kötelezővé tétele ezt elrontaná, és a vizsgáztatást is
nehezítené. A delivery követelményeket külön, reprodukálható kind útvonal
teljesíti.

**Bizonyíték:** [`README.md`](../README.md),
[`evidence/01-clean-machine.log`](../evidence/01-clean-machine.log),
commit `8e2d8db`.

## 5. „Elég az Argo `Synced/Healthy` státusz” – ELUTASÍTVA (hiba javítva)

**Javaslat:** a deploy health gateje csak azt nézze, hogy az Argo Application
`Synced` és `Healthy`.

**Döntés:** elutasítva. A gate megköveteli a pusholt commit revisiont, a
futó Deployment image tagjét/digestjét, a `rollout status` sikerét és a smoke
tesztet is.

**Indok:** a deploy során kiderült, hogy az Argo előző revisionhöz tartozó
státusza még `Synced/Healthy` lehet, miközben az új commit még nem futott ki.
A lazább gate tévesen sikert jelentett és rossz image-et hagyott futni. A
szigorítás után a hibás release-t a rendszer észlelte és visszagörgette.

**Bizonyíték:** commit `08991b6`,
[`evidence/12-deploy-staging.log`](../evidence/12-deploy-staging.log),
[`evidence/14-failed-release-and-rollback.log`](../evidence/14-failed-release-and-rollback.log).

## 6. Backup CronJob az Argo Applicationben – ELUTASÍTVA

**Javaslat:** a k8s backup CronJob és PVC legyen a Kustomize base része, így
az Argo automatikusan telepítse.

**Döntés:** elutasítva, külön `deploy/ops/backup-cronjob.yaml` manifestbe
került. A bizonyított mentés/visszaállítás a compose script.

**Indok:** a `WaitForFirstConsumer` PVC az első CronJob futásig `Pending`
maradt, emiatt az Argo Application health státusza tartósan `Progressing`
volt. Ez elfedte volna a valódi deployment-hibákat. Az ops manifest külön
alkalmazható, a health gate pedig tiszta marad.

**Bizonyíték:** commit `f89faa2`,
[`deploy/ops/backup-cronjob.yaml`](../deploy/ops/backup-cronjob.yaml),
[`evidence/11-argocd-applications.txt`](../evidence/11-argocd-applications.txt),
[`evidence/21-backup.log`](../evidence/21-backup.log).

## 7. Strukturált JSON log és request ID – ELFOGADVA

**Javaslat:** minden kérés kapjon request ID-t, a logok pedig JSON-ban
menjenek stdoutra, hogy gépi feldolgozás és korreláció lehetséges legyen.

**Döntés:** elfogadva. A middleware request ID-t generál (vagy átvesz
`x-request-id` headerből), a válaszba visszateszi, és a JSON log tartalmazza
a method/path/status/duration mezőket.

**Indok:** a hibakereséshez és a Prometheus metrikákkal való korrelációhoz
közvetlenül használható; nincs plusz loggyűjtő függőség.

**Bizonyíték:** [`app/main.py`](../app/main.py),
[`app/logging_setup.py`](../app/logging_setup.py),
[`evidence/09-security-scan.log`](../evidence/09-security-scan.log) melletti
futó API log minta, commit `a19f88a`.

## 8. Image frissítés `TAG`/`IMAGE` környezeti változóval – MÓDOSÍTVA

**Javaslat:** a deploy script a `TAG` és `IMAGE` környezeti változókat adja
át az image-frissítőnek.

**Döntés:** módosítva. Az első verzió valóban így hívta a scriptet, de a
script a változókat nem olvasta, ezért a `newTag` kiesett, és a deploy a régi
image-en maradt. A hívást explicit `--name`/`--tag` argumentumokra cseréltük,
és a deploy ellenőrzi a futó image-et.

**Indok:** a néma visszaesés a legveszélyesebb hiba: zöldnek látszó deploy
rossz artefaktal. A javítás után a script hibát jelez, ha a futó image nem
egyezik.

**Bizonyíték:** commit `44688d0`, commit `08991b6`,
[`scripts/update-image.py`](../scripts/update-image.py),
[`scripts/deploy.sh`](../scripts/deploy.sh).

## 9. Base image-ek digestre pinelése – ELFOGADVA

**Javaslat:** a `python:3.12-slim`, `postgres`, `prometheus`, `grafana` és
`alertmanager` image-ek legyenek digesttel rögzítve.

**Döntés:** elfogadva. A Dockerfile, a compose és a k8s manifestek
`tag@sha256:...` formát használnak.

**Indok:** a tag önmagában mozoghat; a digest reprodukálható buildet és
kisebb supply-chain kockázatot ad. A Trivy image scan a saját image-en fut,
a base image-ek digestje pedig a Dockerfile-ban látható.

**Bizonyíték:** [`Dockerfile`](../Dockerfile), [`compose.yaml`](../compose.yaml),
[`deploy/base/postgres-statefulset.yaml`](../deploy/base/postgres-statefulset.yaml),
[`evidence/09-security-scan.log`](../evidence/09-security-scan.log), commit `a19f88a`.

## 10. Digest-only pinning a helyi kind overlayben – ELUTASÍTVA

**Javaslat:** a staging/production overlay közvetlenül
`lovaspont/api@sha256:...` digestet tartalmazzon, ne commit taget.

**Döntés:** elutasítva a helyi kind laborban, a GHCR-es release útvonalon
viszont elfogadva. A helyi kísérlet során a kubelet `ImagePullBackOff`-ba
futott, mert a `kind load` a image-et tag alapján tette a containerd store-ba,
digest alapján nem tudta feloldani. A helyi overlay ezért commit taget használ
(`lovaspont/api:6b618b8`), a release workflow pedig GHCR digestet pinel.

**Indok:** a cél a reprodukálható, azonosítható artifact. A commit-sha tag
helyben is egyedi és a digest a bizonyítékban szerepel; registryből történő
pull esetén a digest a helyes, platformfüggetlen azonosító.

**Bizonyíték:** commit `8e433a4` (kísérlet) és `a1f73f9` (revert),
[`../evidence/11-image-digest.txt`](../evidence/11-image-digest.txt),
[`../.github/workflows/release.yml`](../.github/workflows/release.yml).

## Összegzés

| # | Javaslat | Döntés |
| --- | --- | --- |
| 1 | `latest` tag | elutasítva |
| 2 | Testcontainers | elutasítva |
| 3 | async SQLAlchemy | elutasítva |
| 4 | k8s kötelező lokálisan | módosítva |
| 5 | csak Argo státusz health gate | elutasítva |
| 6 | backup CronJob az Argo appban | elutasítva |
| 7 | JSON log + request ID | elfogadva |
| 8 | image frissítés env változóval | módosítva |
| 9 | digest pinning | elfogadva |
| 10 | digest-only helyi kind deploy | elutasítva |

A napló 10 bejegyzést tartalmaz, ebből 7 elutasított/módosított javaslat.
