# LovasPont – Projektmunka feladatleírás

*Istálló- és lovaglóóra-foglaló rendszer, a szállítási és üzemeltetési folyamat bizonyítására*

## 1. Cél és hangsúly

A feladat egy kis lovarda foglalási rendszerének megépítése, **szállítási (delivery) és üzemeltetési (operations) szempontból teljes körűen**. Az alkalmazás üzleti logikája szándékosan kicsi. Az értékelés a repositoryra és a **reprodukálható technikai bizonyítékra** épül, nem az eszköznevek mennyiségére. Minden állítást parancsnak, workflow-futásnak, commitnak vagy dokumentált kimenetnek kell alátámasztania.

**Pontszám:** maximum 60 pont, minimum 30 pont az elfogadáshoz.

## 2. Kritikus minimum (ennek hiányában nem fogadható el)

1. **Tiszta gépen reprodukálható.** Egy üres gépen a `git clone`, majd a README lépései alapján a rendszer elindul és működik.
2. **Nincs valódi secret** a repositoryban (a teljes Git-történetben sem). Csak `.env.example` kamu értékekkel; ezt secret-scanner futása is igazolja.
3. **Legalább egy automatikusan bizonyított felhasználói út** fut a CI-ban, és a pipeline megbukik, ha nem teljesül.

## 3. Az alkalmazás

### 3.1 Funkcionális leírás

A lovasok lovaglóórára foglalnak időpontot egy konkrét lóra és egy oktatóra.

**Entitások:** ló (`Horse`), oktató (`Instructor`), foglalás (`Booking`).

**Üzleti szabályok:**

- Egy ló ugyanabban az időszakban nem foglalható kétszer.
- Egy oktató ugyanabban az időszakban nem foglalható kétszer.
- Egy ló legfeljebb 4 órányi foglalást kaphat naponta (a limit konfigurálható).
- Két foglalás között ugyanazon lónál legalább 30 perc szünet kell.
- Ütközés vagy szabálysértés esetén a rendszer elutasítja a kérést érthető hibaüzenettel.

### 3.2 API-végpontok (minimum)

| Metódus és útvonal | Leírás | Sikeres / hibás válasz |
| --- | --- | --- |
| `GET /horses` | Lovak listája | 200 |
| `GET /horses/available?start=&end=` | Az adott időszakban szabad lovak | 200 |
| `GET /instructors` | Oktatók listája | 200 |
| `POST /bookings` | Új foglalás (ló, oktató, kezdés, vég, lovas neve) | 201 / 409 ütközésnél / 422 érvénytelen adatnál |
| `GET /bookings` | Foglalások listája | 200 |
| `DELETE /bookings/{id}` | Foglalás törlése | 204 / 404 |
| `GET /health` | Életjel (adatbázis-ellenőrzéssel) | 200 / 503 |
| `GET /metrics` | Prometheus-metrikák | 200 |

Az OpenAPI/Swagger dokumentáció automatikusan elérhető (`/docs`).

### 3.3 Technológiai javaslat

Python 3.12 és FastAPI, SQLAlchemy és Alembic, PostgreSQL, pytest és httpx, ruff, `prometheus-fastapi-instrumentator`, Docker és docker compose. Más stack is választható, ha a követelmények teljesülnek.

### 3.4 Szándékosan kívül hagyott részek

Fizetés, e-mail-küldés és valódi bejelentkezés **nem része** a rendszernek. Ezeket kihagyod vagy mockolod, és a `docs/` mappában indokolod.

## 4. Kötelező automatikus felhasználói út

> Egy lovas lekérdezi a szabad lovakat → foglal egy időpontot → a foglalás megjelenik a foglalások listájában → ugyanarra az időpontra a második foglalás **409** hibával elutasításra kerül.

Ez E2E tesztként fut a CI-ban egy valódi (nem mockolt) adatbázissal. Ezen felül a napi terhelési limit és a szünet szabálya legalább unit- vagy integrációs teszttel lefedett.

## 5. Értékelési szempontok és elvárt bizonyítékok

### 5.1 Alap (10 pont)

**Rendszerhatár (5p)**

- C4 context ábra (és opcionálisan container szint) a `docs/` mappában.
- Rövid szöveg: mi van bent, mi van kint, milyen külső függőségek vannak, és mi lett mockolva, miért.

**Setup és repo (5p)**

- README tiszta gépes indítással: `git clone`, majd `docker compose up`, majd egy ellenőrző parancs (pl. `curl localhost:8000/health`).
- `.env.example` kamu értékekkel.
- Egyértelmű struktúra: `app/`, `infra/`, `deploy/`, `docs/`, `.github/workflows/`.
- Bizonyíték: a README lépéseit egy tiszta környezetben (pl. új konténer, új VM vagy CI) végigfuttattad, a kimenet dokumentált.

### 5.2 Szállítás (25 pont)

**CI (9p)**

- Workflow lépései: lint, unit teszt, integrációs teszt, E2E teszt (a 4. pont szerinti úttal), konténerkép-build.
- Pull requesten kötelező zöld állapot (branch protection beállítás, screenshot vagy exportált konfiguráció).
- Bizonyíték: egy zöld és egy szándékosan piros futás linkje.

**Artifact és security (7p)**

- Verziózott konténerkép registryben (pl. GHCR), címke és digest alapján azonosítható; `latest` nem használható deployhoz.
- SBOM generálás (pl. Syft).
- Függőség- és image-scan (pl. Trivy), secret scan (pl. gitleaks).
- A kritikus (CRITICAL) sebezhetőség vagy a talált secret **megbuktatja a buildet**. Bizonyíték: egy szándékosan bukó futás.

**Deployment és rollback (9p)**

- Automatikus deploy legalább két környezetbe (staging és prod; lehet két namespace vagy két compose-projekt).
- Health check a deploy után.
- Szándékosan elrontott release (pl. nem induló vagy hibás `/health`), amit a rendszer észlel, és **visszagörget** az előző jó verzióra.
- Bizonyíték: a hibás release és a rollback naplója vagy workflow-futása, valamint a rollback parancsa vagy mechanizmusa leírva.

### 5.3 Üzemeltetés (21 pont)

**GitOps (5p)**

- A kívánt állapot Gitben van, külön `deploy/` mappában (manifestek vagy Helm/Kustomize).
- Egy GitOps-vezérlő (pl. Argo CD vagy Flux) szinkronizálja a klaszterrel; a deploy egy commit vagy PR, nem kézi parancs.
- Bizonyíték: egy commit, ami változást indít, és a vezérlő szinkronizációs kimenete.

**IaC (5p)**

- A környezet kódból épül (Terraform/OpenTofu vagy Ansible). Lehet lokális: Docker provider, kind vagy k3s, felhő nem kötelező.
- Bizonyíték: `plan` és `apply` kimenet, a környezet újraépíthető egy paranccsal.

**Observability és SLO (7p)**

- `/metrics` Prometheus-formátumban, strukturált (JSON) logok.
- Grafana dashboard (exportált JSON a repóban): kérésszám, hibaarány, késleltetés (p50/p95/p99).
- Legalább egy konkrét SLO, például: *a `POST /bookings` kéréseinek 99%-a 500 ms alatt válaszol, és 99,5%-a sikeres (nem 5xx) 30 napos ablakban.*
- Riasztási szabály (pl. burn rate alapú) és hibakeret (error budget) számítás dokumentálva.
- Bizonyíték: dashboard screenshot terhelés közben, riasztás kiváltása szándékos hibával.

**Recovery (4p)**

- Adatbázis-mentés (automatizált script vagy job).
- **Kipróbált visszaállítás** üres adatbázisba, az adatok ellenőrzésével.
- Dokumentált RPO és RTO célok, runbook a `docs/` mappában, és a tényleges futás naplója.

### 5.4 AI-audit (4 pont)

Napló arról, hogy az AI-asszisztens mit javasolt, és te mit fogadtál el vagy utasítottál el, **bizonyítékkal**.

- Legalább 5 bejegyzés, ebből legalább 2 elutasított javaslat.
- Bejegyzésenként: a javaslat, a döntés (elfogadva, módosítva vagy elutasítva), az indoklás, és a bizonyíték (commit, teszt, scan kimenet).
- Példa: *az AI `latest` taget javasolt → elutasítva, mert nem reprodukálható → verziócímke és digest, lásd commit `abc123`.*

## 6. Beadandó anyagok

1. A repository linkje (publikus, vagy a tanár hozzáférést kap).
2. `README.md`: indítás tiszta gépen.
3. `docs/EVIDENCE.md`: pontozási szempontonként egy tábla, amely a bizonyítékra linkel (CI-futás, commit, log, screenshot).
4. `docs/ARCHITECTURE.md`: rendszerhatár, ábrák, döntések.
5. `docs/RUNBOOK.md`: deploy, rollback, backup és restore lépései.
6. `docs/AI_AUDIT.md`: az AI-napló.

## 7. Pontozási összesítő

| Terület | Szempont | Pont |
| --- | --- | --- |
| Alap | Rendszerhatár | 5 |
| Alap | Setup és repo | 5 |
| Szállítás | CI | 9 |
| Szállítás | Artifact és security | 7 |
| Szállítás | Deployment és rollback | 9 |
| Üzemeltetés | GitOps | 5 |
| Üzemeltetés | IaC | 5 |
| Üzemeltetés | Observability és SLO | 7 |
| Üzemeltetés | Recovery | 4 |
| AI-audit | Elfogadott és elutasított javaslatok | 4 |
|  | **Összesen** | **60** |

## 8. Javasolt ütemezés

1. **1. hét:** alkalmazás, adatbázis, tesztek, docker compose, README.
2. **2. hét:** CI, konténerkép, security scanek, registry.
3. **3. hét:** deploy, rollback, GitOps, IaC.
4. **4. hét:** metrikák, dashboard, SLO, backup és restore, dokumentáció, AI-napló, végső tiszta gépes próba.

## 9. Ellenőrzőlista beadás előtt

- [ ] Tiszta gépen végigfuttattam a README lépéseit.
- [ ] A secret scan zöld, és a Git-történetben sincs valódi secret.
- [ ] Az E2E felhasználói út a CI-ban fut és bukik, ha elromlik.
- [ ] Van példa bukó buildre (sebezhetőség vagy secret) és sikeres rollbackre.
- [ ] Az `EVIDENCE.md` minden pontozási szempontnál működő linkre mutat.
- [ ] Az AI-napló legalább 5 bejegyzést tartalmaz, köztük elutasítottakat is.
