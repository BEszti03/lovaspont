# Felhasználói folyamatok

A feladat legalább három dokumentált folyamatot kér, köztük egy hiba- vagy
helyreállítási útvonalat. Az alábbi négy folyamat közül három automatikus
teszttel is bizonyított, a negyedik pedig kipróbált rollback/restore
bizonyítékkal rendelkezik.

## 1. Szabad lovak keresése → foglalás → listázás (happy path)

**Szereplő:** lovas. **Automatizált teszt:** `tests/e2e/test_user_journey.py`
(CI-ban a valódi compose stack ellen fut).

1. `GET /health` → 200, az adatbázis elérhető.
2. `GET /horses` és `GET /instructors` → a törzsadatok listája.
3. `GET /horses/available?start=...&end=...` → a szabad lovak listája.
4. `POST /bookings` a kiválasztott lóra és oktatóra → **201**, a válaszban
   a foglalás azonosítója.
5. `GET /bookings` → az új foglalás megjelenik a listában.
6. A teszt a végén `DELETE /bookings/{id}` → **204**, így nem hagy maga után
   adatot.

Bizonyíték: [`../evidence/05-e2e-test.log`](../evidence/05-e2e-test.log),
[`../evidence/17-load-test.log`](../evidence/17-load-test.log).

## 2. Ütközés és üzleti szabálysértés kezelése

**Szereplő:** lovas, aki ugyanarra az időpontra próbál foglalni.

1. Az első `POST /bookings` → **201**.
2. Ugyanarra a lóra és időpontra a második `POST /bookings` → **409**,
   `detail.code = horse_overlap`.
3. Ugyanarra az oktatóra, másik lóra → **409**, `instructor_overlap`.
4. Két foglalás között 29 perc szünet → **409**, `horse_gap`; pontosan
   30 perc → **201**.
5. A napi 4 óra túllépése → **409**, `daily_limit`.
6. Érvénytelen időpont, ismeretlen ló vagy 4 óránál hosszabb foglalás →
   **422**, `invalid_booking`.

Bizonyíték: `tests/integration/test_bookings_api.py`
(`test_booking_is_created_listed_and_duplicate_is_rejected`,
`test_instructor_cannot_be_double_booked`, `test_minimum_gap_rule`,
`test_daily_hour_limit_is_configurable_and_enforced`,
`test_invalid_requests_return_422`), valamint
[`../evidence/04-integration-tests.log`](../evidence/04-integration-tests.log).

## 3. Foglalás törlése / lemondás

**Szereplő:** lovas vagy adminisztrátor.

1. `DELETE /bookings/{id}` egy létező foglalásra → **204**.
2. Ugyanaz a `DELETE` újra → **404**, `not_found`.
3. A törölt foglalás eltűnik a `GET /bookings` listából.
4. A felszabadult időpont újra foglalható (a ló és az oktató ismét
   elérhető a `GET /horses/available` válaszban).

Bizonyíték: `tests/integration/test_bookings_api.py`
(`test_booking_is_created_listed_and_duplicate_is_rejected`),
[`../evidence/04-integration-tests.log`](../evidence/04-integration-tests.log).

## 4. Hiba / helyreállítás: hibás release és adatbázis-restore

**Szereplő:** üzemeltető. **Automatizált/bizonyított:** deploy script,
rollback script, backup/restore script.

### 4a. Hibás release észlelése és rollback

1. A `scripts/deploy.sh` egy nem létező image taget commitol és pushol
   (szándékosan hibás release).
2. Az Argo CD szinkronizál, de a Deployment nem lesz egészséges
   (`ImagePullBackOff` / `Progressing`).
3. A health gate észleli: a commit revision vagy a futó image nem a kért,
   illetve a rollout nem fejeződik be.
4. A `scripts/rollback.sh` `git revert`-tel visszaállítja az előző jó
   kívánt állapotot, pusholja, megvárja az Argo syncet, majd a régi verzió
   `/health` és smoke ellenőrzése sikeres.
5. A rendszer ismét `Synced/Healthy`.

Bizonyíték:
[`../evidence/14-failed-release-and-rollback.log`](../evidence/14-failed-release-and-rollback.log),
[`RUNBOOK.md`](RUNBOOK.md) 4. szakasz.

### 4b. Adatbázis mentés és visszaállítás

1. `scripts/backup.sh` logikai dumpot készít, és rögzíti a darabszámokat,
   a méretet és a sha256-ot.
2. `scripts/restore.sh <dump>` egy **üres** `lovaspont_restore` adatbázisba
   tölt.
3. A script összeveti a lovak/oktatók/foglalások darabszámát és a foglalások
   md5 checksumját a forrással; eltérés esetén nem nulla exit kóddal leáll.
4. Sikeres esetben az API az új adatbázissal indítható, a smoke teszt és a
   dashboard ellenőrzése következik.

Bizonyíték: [`../evidence/21-backup.log`](../evidence/21-backup.log),
[`../evidence/22-restore.log`](../evidence/22-restore.log),
[`RUNBOOK.md`](RUNBOOK.md) 6. szakasz.

## Kapcsolódó üzemeltetési folyamat: riasztás

A `scripts/load.sh` szándékos 5xx válaszokat generál a `POST /bookings`
végponton; a Prometheus `LovasPontHighErrorBudgetBurn` riasztása aktív lesz,
majd a dashboardon és az Alertmanager API-ban ellenőrizhető. Ez nem
felhasználói út, hanem az üzemeltetési visszacsatolás bizonyítéka:
[`../evidence/19-prometheus-alerts.json`](../evidence/19-prometheus-alerts.json).
