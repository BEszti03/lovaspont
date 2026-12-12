# Architektúra és döntések

## 1. Rendszerhatár (C4 context)


```mermaid
%% Tartalom: docs/diagrams/c4-context.mmd
flowchart LR
    Rider["Lovas"]
    Operator["Üzemeltető"]
    subgraph Boundary["LovasPont rendszerhatár"]
        API["FastAPI API"]
        DB[("PostgreSQL")]
        API --> DB
    end
    Prom["Prometheus / Alertmanager"]
    Graf["Grafana"]
    Git["Git (desired state)"]
    Argo["Argo CD"]
    CI["CI/CD"]
    Registry["Registry (image + digest)"]

    Rider -->|"HTTP JSON"| API
    Operator --> Argo
    API -->|"/metrics"| Prom
    Prom --> Graf
    Git --> Argo
    Argo --> API
    CI --> Registry
    Registry --> API
    CI -->|"deploy commit"| Git
```

**Bent van:** a foglalási szabályok, a FastAPI HTTP-réteg, a PostgreSQL séma és
tranzakciós logika, a migrációk, a Prometheus-metrikák, a konténer image,
a Kustomize/Argo CD deployment, a Terraform IaC, a backup/restore eszközök és
a CI workflow-k.

**Kint van:** valódi felhasználói hitelesítés, fizetés, e-mail-küldés,
értesítési csatorna, felhő-szolgáltató és managed adatbázis. Ezek helyett a
rendszer szándékosan a tanulmányozható delivery/operations magra fókuszál.
Az Alertmanager `default` receivere nem küld sehova; a riasztások a
Prometheus/Alertmanager API-ból ellenőrizhetők.

**Külső függőségek:** Docker/Compose a helyi futtatáshoz, valamint éles
GitHub használat esetén GitHub Actions és GHCR. A helyi labor a klaszterben
futó git daemont használ, hogy a GitOps út internet nélkül is reprodukálható
legyen. A `latest` tag sehol nem használt; a base image-ek tag + digest,
a saját image-ek commit-sha tag vagy GHCR digest formában azonosíthatók.

## 2. Konténer-szintű nézet

```mermaid
%% Tartalom: docs/diagrams/c4-container.mmd
flowchart TB
    subgraph GitOps["Git – kívánt állapot"]
        Overlay["Kustomize overlays"]
        Apps["Argo CD Applications"]
        TF["Terraform"]
    end
    subgraph Cluster["kind klaszter"]
        Argo["Argo CD"]
        subgraph Staging["lovaspont-staging"]
            SApi["api 2x"] --> SPg[("postgres")]
        end
        subgraph Prod["lovaspont-prod"]
            PApi["api 3x"] --> PPg[("postgres")]
        end
        Argo --> Staging
        Argo --> Prod
    end
    subgraph Obs["Observability"]
        Prom["Prometheus"] --> AM["Alertmanager"]
        Graf["Grafana"] --> Prom
    end
    subgraph Local["Compose"]
        CApi["api + migrate"] --> CDb[("db")]
        CProm["prometheus"] --> CApi
        CGraf["grafana"] --> CProm
    end
    Overlay --> Apps --> Argo
    TF --> Argo
    SApi --> Prom
    PApi --> Prom
    CApi --> CProm
    CI["CI/CD"] --> Image["image + digest"] --> Overlay
```

Két, egymástól izolált környezet van: `lovaspont-staging` (2 API replica,
fault injection engedélyezve a riasztás-teszthez) és `lovaspont-prod`
(3 API replica, fault injection tiltva). Mindkettő saját PostgreSQL
StatefulSetet és PVC-t kap; nincs közös adatbázis.

## 3. Adatmodell

```mermaid
erDiagram
    HORSES ||--o{ BOOKINGS : "kap"
    INSTRUCTORS ||--o{ BOOKINGS : "tart"
    HORSES { int id PK string name UK bool active timestamptz created_at }
    INSTRUCTORS { int id PK string name UK bool active timestamptz created_at }
    BOOKINGS { int id PK int horse_id FK int instructor_id FK string rider_name timestamptz start_time timestamptz end_time timestamptz created_at }
```

A `bookings` táblán check constraint védi az `end_time > start_time`
feltételt, indexek gyorsítják a ló/oktató szerinti időablak-lekérdezéseket.
A napi limit és a szünet szabálya alkalmazásszintű, mert konfigurálható és
a hibaüzenetben részletesen indokolható.

## 4. Foglalási tranzakció és párhuzamosság

A `POST /bookings` egyetlen adatbázis-tranzakcióban:

1. `SELECT ... FOR UPDATE`-tal zárolja a ló, majd az oktató sorát (mindig ebben
   a sorrendben, hogy ne alakuljon ki holtpont);
2. betölti az érintett időablakba eső foglalásokat;
3. lefuttatja a tiszta szabályfüggvényeket (`app/rules.py`);
4. ütközés esetén `409`-cel elutasít és rollbackel;
5. siker esetén beszúr, commitol, és növeli a metrikákat.

A ló sorának zárolása szerializálja az ugyanarra a lóra érkező kéréseket.
Ezt a `tests/integration/test_bookings_api.py::test_concurrent_requests_create_exactly_one_booking`
teszt két párhuzamos kéréssel bizonyítja: pontosan egy `201`, egy `409`.

A migrációk PostgreSQL advisory lockot használnak (`alembic/env.py`), így
több replika egyszerre történő indulása sem futtatja egyszerre a sémaváltást.

## 5. Komponensek és felelősségek

| Komponens | Felelősség | Miért ez |
| --- | --- | --- |
| FastAPI (sync SQLAlchemy) | HTTP API, validáció, OpenAPI | Kis, jól dokumentált felület; a szinkron DB-hívás egyszerűbb, mint az async, és a terhelés DB-kötött |
| PostgreSQL 16 | tartós adat, tranzakciók, sorzárolás | Az ütközésvédelemhez valódi tranzakciós szemantika kell; SQLite nem elég |
| Alembic | sémaverziók | reprodukálható, verziózott migráció |
| Docker Compose | helyi futtatás, observability stack | egy paranccsal indul, nem igényel klasztert |
| Kustomize | base + staging/production overlay | két környezet, kis különbségek; nincs Helm template komplexitás |
| Argo CD | GitOps sync, self-heal, státusz | a kívánt állapot commit, nem kézi `kubectl apply` |
| Terraform | névterek + Argo Applicationök | a környezet kódból épül, lock file rögzíti a providert |
| Prometheus + Alertmanager | metrikák, SLO riasztás | a `/metrics` natív, a burn-rate szabály átlátható |
| Grafana | dashboard | provisionált JSON, verziózott a repóban |
| GitHub Actions | CI, scanek, release | a repóhoz natív; lokálisan `make ci` megfelelő |
| GHCR | verziózott image + digest | a deploy digestet rögzít, nem `latest`-et |
| gitleaks / Trivy / Syft | secret-, CVE- és SBOM-kapu | a build megbukik valódi secret vagy CRITICAL CVE esetén |

## 6. Fontos döntések (ADR-rövid)

### D1 – Docker Compose a helyi futtatásra, kind + Argo a szállításra

A compose stack gyors, egygépes és mindenki számára elérhető; a Kubernetes
réteg a GitOps, health check és rollback bizonyítására kell. A kettő ugyanazt
az image-et és ugyanazt az adatbázis-sémát használja, így a helyi teszt valódi
bizonyíték a szállított artifactra. Nem próbáltuk a klasztert kötelezővé tenni
a helyi fejlesztéshez.

### D2 – Kustomize, nem Helm

Két környezet van, a különbség replica-szám, namespace, image és egy
ConfigMap-kulcs. A Kustomize overlay ezt olvashatóan fejezi ki, és az Argo CD
natívan támogatja. Helmre akkor lenne szükség, ha sok paraméterezhető
komponens vagy külső chart lenne.

### D3 – Argo CD, nem Flux

A labor környezetben Argo CD volt elérhető, és a UI/CLI státusz jó
bizonyítékot ad a syncről. A kívánt állapot forrása mindkettőnél Git; a
`deploy/argocd/` Applicationök és a Terraform ezt deklarálják.

### D4 – Terraform a környezetre, shell bootstrap a klaszterre

A kind klaszter létrehozása és az Argo CD telepítése egyszeri bootstrap
(`scripts/bootstrap-cluster.sh`), a névterek és Argo Applicationök már
Terraformban vannak. Így a napi környezetváltozás `terraform apply`, a teljes
újraépítés pedig egy dokumentált, kétparancsos folyamat. A provider lock file
commitolva van.

### D5 – Tranzakciós sorzárolás, nem alkalmazásszintű „check then insert”

Ellenőrzés és beszúrás között versenyhelyzet lenne. A ló sorának zárolása
egyszerű, jól olvasható és a valódi PostgreSQL-lel tesztelt megoldás. Nagyobb
terhelésnél később PostgreSQL exclusion constraint vagy dedikált lock service
jöhet szóba; ezt a jelenlegi méret nem indokolja.

### D6 – Secret-kezelés

A repóban csak hamis, nyilvánvalóan fejlesztői értékek vannak. A gitleaks
allowlist kizárólag ezekre a konkrét sztringekre enged, nem a fájlokra
általában. Éles használatnál External Secrets / Sealed Secrets / SOPS és
rövid életű DB-jelszó szükséges. A CI secretjei GitHub Secrets-ben lennének,
nem a repóban.

### D7 – Migráció az init konténerben

A `migrate` init konténer előbb megvárja a PostgreSQL elérhetőségét, majd
advisory lockkal futtatja az Alembic migrációt és az idempotens seedet.
Kis rendszernél ez elfogadható; nagy rendszernél külön migrációs Job és
`PreSync` hook lenne a jobb választás. A compose-ban külön `migrate` service
tölti be ugyanezt a szerepet.

### D8 – Logikai backup, nem WAL-archívum

Az óránkénti `pg_dump -Fc` egyszerű, hordozható és a visszaállítás könnyen
ellenőrizhető. RPO 1 óra, RTO 15 perc (mért restore 1 s helyben). Nagyobb
rendszernél PITR (WAL) és managed backup lenne a következő lépés.

## 7. Hibakezelés és rollback

A deploy health gateje egyszerre ellenőrzi:

1. az Argo CD sync revisionje megegyezik-e a pusholt committal;
2. az Application `Synced` és `Healthy`;
3. a Deployment image-e tartalmazza-e a kért taget/digestet;
4. a `kubectl rollout status` sikeres;
5. a service `/health` és az olvasási smoke tesztek mennek.

Ha bármelyik elbukik, a script `git revert`-tel visszaállítja az előző jó
kívánt állapotot, pusholja, megvárja az Argo syncet, majd ellenőrzi a régi
verzió egészségét. A hibás release bizonyítéka:
[`evidence/14-failed-release-and-rollback.log`](../evidence/14-failed-release-and-rollback.log).

## 8. Reprodukálhatóság

- Minden runtime függőség pinelt (`requirements.txt`, base image digestek).
- A `docker compose up` nem igényel `.env` fájlt; minden alapérték helyi.
- A tesztadatbázis külön `lovaspont_test`, a compose init script hozza létre.
- A Terraform provider lock commitolva van.
- A CI ugyanazokat a parancsokat futtatja, mint a `make` célok.
- A clean-machine próba egy friss clone-ból, külön portokon futott:
  [`evidence/01-clean-machine.log`](../evidence/01-clean-machine.log).
