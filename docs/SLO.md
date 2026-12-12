# SLO, error budget és riasztás

## 1. SLI-k

| SLI | Definíció | Forrás |
| --- | --- | --- |
| Foglalási sikerarány | `POST /bookings` nem 5xx válaszainak aránya | `http_requests_total{handler="/bookings"}` |
| Foglalási latencia | `POST /bookings` válaszidő p99 értéke | `http_request_duration_seconds_bucket{handler="/bookings"}` |
| Elérhetőség | a Prometheus sikeresen scrape-eli-e az API-t | `up{job="lovaspont-api"}` |
| Üzleti kimenet | létrehozott és elutasított foglalások | `lovaspont_bookings_created_total`, `lovaspont_bookings_rejected_total{reason}` |

A `409 Conflict` **nem** 5xx, ezért az SLO szempontjából sikeres válasznak
számít: a szabályos üzleti elutasítás nem hiba, hanem elvárt viselkedés.

## 2. SLO-k (30 napos ablak)

| SLO | Cél | Hibakeret |
| --- | --- | --- |
| Foglalási sikerarány | ≥ 99,5% nem 5xx | 0,5% |
| Foglalási latencia | p99 < 500 ms | a kérések ≤ 1%-a lehet lassabb |
| Elérhetőség | ≥ 99,9% scrape siker | 0,1% |

### Error budget számítás

30 nap = 43 200 perc. 99,5% sikerarány mellett a hibakeret:

```text
0,005 × 43 200 perc = 216 perc = 3 óra 36 perc
```

Ha egy hónapban 100 000 foglalási kérés van, a megengedett 5xx válaszok
száma legfeljebb 500. A 99,9%-os elérhetőségi cél hibakerete 43,2 perc/hó.

A latencia SLO-hoz tartozó 1%-os keret azt jelenti, hogy 100 000 kérésből
legfeljebb 1000 lehet 500 ms felett.

## 3. Burn rate riasztás

A burn rate azt mutatja, hányszor gyorsabban fogy a hibakeret a normálnál.
1x burn rate = a keret pontosan 30 nap alatt fogyna el.

```text
burn_rate = (5xx arány az ablakban) / (1 - SLO cél)
          = (5xx arány) / 0,005
```

| Burn rate | Keret elfogy | Értelmezés |
| --- | --- | --- |
| 1x | 30 nap | normál |
| 6x | 5 nap | figyelmeztetés |
| 14,4x | ~50 óra | kritikus, azonnali beavatkozás |

A repóban a kritikus, 5 perces ablakú szabály:

```promql
(
  sum(rate(http_requests_total{handler="/bookings",status=~"5.."}[5m]))
  /
  clamp_min(sum(rate(http_requests_total{handler="/bookings"}[5m])), 0.001)
)
> (14.4 * 0.005)
```

A gyakorlati riasztás emellett megköveteli, hogy legalább 3 hiba történjen
5 perc alatt, hogy egyetlen, alacsony forgalmú hibából ne legyen azonnal
kritikus riasztás. A Prometheus-szabály
[`observability/prometheus/alerts.yml`](../observability/prometheus/alerts.yml)
rekord-szabályokkal számolja a burn rate-et, és `for: 1m` után riaszt.

A latencia riasztás:

```promql
histogram_quantile(
  0.99,
  sum(rate(http_request_duration_seconds_bucket{handler="/bookings"}[5m])) by (le)
) > 0.5
```

## 4. Error budget policy

- Ha a burn rate 1 órán át > 6x: a csapat megvizsgálja a dashboardot, és
  leállítja a nem kritikus release-eket.
- Ha > 14,4x: azonnali intézkedés; ha a hiba az új release-hez köthető,
  rollback a [`docs/RUNBOOK.md`](RUNBOOK.md) szerint.
- Ha a havi keret > 50%-a elfogyott: csak megbízhatósági javítás mehet ki.
- Ha a keret elfogyott: release freeze, root cause analysis, SLO felülvizsgálat.

## 5. Bizonyíték

A terheléses teszthez a `scripts/load.sh` szándékosan 5xx válaszokat is
generál a `POST /bookings` végponton (csak `ENABLE_FAULT_INJECTION=true`
esetén). A futó riasztás és a dashboard:

- [`evidence/17-load-test.log`](../evidence/17-load-test.log)
- [`evidence/18-prometheus-slo.txt`](../evidence/18-prometheus-slo.txt)
- [`evidence/19-prometheus-alerts.json`](../evidence/19-prometheus-alerts.json)
- [`evidence/19-alertmanager-alerts.json`](../evidence/19-alertmanager-alerts.json)
- [`evidence/20-grafana-dashboard.png`](../evidence/20-grafana-dashboard.png)

A dashboard panelljei: kérésszám végpontonként, 5xx arány, p50/p95/p99,
foglalási kimenetek, burn rate és API up. A provisioning a
[`observability/grafana/dashboards/lovaspont.json`](../observability/grafana/dashboards/lovaspont.json)
fájlból történik, így a dashboard verziózott és új környezetben is automatikusan
megjelenik.
