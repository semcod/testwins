---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "report-sdk",
  "kind": "information",
  "version": 1,
  "title": "Publiczny typowany SDK raportów Testwins",
  "status": "proposed",
  "owner": "semcod/testwins",
  "created": "2026-12-09",
  "updated": "2026-12-09",
  "review_after": "2027-01-09",
  "source_revision": "d362dafcfc159a8d66a488fdf3af1497dd089eb9",
  "affected_repositories": [
    "semcod/testwins"
  ],
  "evidence": [
    "repo://semcod/testwins/testwins/reports.py",
    "repo://semcod/testwins/testwins/schemas/report.v1.schema.json",
    "repo://semcod/testwins/tests/test_reports.py",
    "repo://semcod/testwins/project/ticket-024/README.md"
  ]
}
---

# Publiczny typowany SDK raportów Testwins

<!-- docs:section purpose -->
## Cel

Jeden typowany punkt wejścia do raportów Testwins, żeby konsument nie czytał
słowników i nie importował modułów wewnętrznych (`testwins.config`,
`testwins.runner`, `testwins.verification`). Zmiana jest addytywna: żaden
producent raportu nie musiał się zmienić.

<!-- docs:section scope -->
## Zakres

Obejmuje cztery dialekty raportu już zapisywane przez Testwins oraz dwa
kontrakty, które im towarzyszą: bramkę i manifest dowodów.

| Dialekt | Model | Schemat |
|---|---|---|
| `testwins.report/v1` | `ReportV1` | `schemas/report.v1.schema.json` |
| `testwins.api-report/v1` | `ApiReportV1` | `schemas/api-report.v1.schema.json` |
| `testwins.tui-report/v1` | `TuiReportV1` | `schemas/tui-report.v1.schema.json` |
| `testwins.task-result/v1` | `TaskResultV1` | `schemas/task-result.v1.schema.json` |
| `testwins.gate/v1` | `GateV1` | `schemas/gate.v1.schema.json` |
| `testwins.report-manifest/v1` | `ReportManifestV1` | `schemas/report-manifest.v1.schema.json` |
| `testwins.evidence/v1` | `EvidenceV1` | `schemas/evidence.v1.schema.json` |

Eksport rezultatu biznesowego jest już częścią kontraktu: `business_result`
(`BusinessResultV1`) niesie zaobserwowane wartości, ich `sha256` i `digest`
całego zbioru, a `missing`/`conflict`/`mismatch` są stanami jawnymi — patrz
[konfiguracja](../CONFIGURATION.md#rezultat-biznesowy).

Rewizja badanej aplikacji jest już częścią kontraktu: `app_revision`
(`AppRevisionV1`) niesie `revision`, `kind` i `required` w raporcie i
manifeście. To deklaracja operatora — patrz
[konfiguracja](../CONFIGURATION.md#rewizja-badanej-aplikacji) — nie dowód
wdrożenia.

<!-- docs:section evidence -->
## Dowody

- `testwins/reports.py` — modele, `parse`, generator schematów.
- `testwins/schemas/*.schema.json` — dokumenty generowane z modeli i wersjonowane.
- `tests/test_reports.py` — 33 testy: round-trip, odrzucenie obcego dialektu,
  brak cichej konwerscji typów, zgodność schematów z modelami, równoważność
  werdyktu `gate.evaluate` dla modelu i słownika.
- `project/ticket-024/` — zakres i kryteria akceptacji ticketu.
- Wynik `python3 -m pytest -q -m 'not browser'`: 387 passed, 117 deselected.

<!-- docs:section content -->
## Użycie i zasady

```python
from testwins import reports

model = reports.parse(reports.REPORT, payload)   # ReportV1
model.gate.exit_code                             # 0, 1 lub 2
model.coverage.incomplete_cells                  # typowane, nie dict
payload == model.to_dict()                       # True
```

1. **Model nie weryfikuje.** Hash, manifest i łańcuch zdarzeń sprawdza
   `testwins verify`, akceptację `testwins gate`. Obcy dialekt przekazany do
   `gate.evaluate` nadal kończy się `unsupported_report_schema`.
2. **Model nie gubi danych.** Klucze, których model nie nazywa, trafiają do
   `unknown` i wracają w `to_dict()`, więc nowe pole producenta nie wymaga
   natychmiastowej zmiany modelu.
3. **Schemat jest generowany z modelu.** `python tools/report_schemas.py`
   przepisuje `testwins/schemas/*.json`, a test zgodności wykrywa rozjazd.
4. **Identyfikator wykonania i koperta dowodu.** Raport, manifest i
   `evidence.json` niosą ten sam `execution_id` (identyfikator przebiegu), a
   `verify_run` sprawdza jego zgodność oraz digest raportu w kopercie, gdy
   manifest ją inwentaryzuje. `evidence.json` jest wejściem dla konsumenta
   (np. UrtLog) i nie wymaga importu Testwins.
5. **Modele zagnieżdżone** (`CellV1`, `CheckV1`, `FindingV1`, `CoverageV1`,
   `SummaryV1`, `GateV1`, `ApiCheckV1`, `TuiFindingV1`, `ManifestEvidenceV1`)
   nie mają własnego klucza `schema`, bo są fragmentami raportu nadrzędnego.

Schematy trafiają do koła jako `testwins/schemas/*.json`, mają
`additionalProperties: true` i stałą `schema`, więc walidacja w innym języku
nie wymaga Pythona.

<!-- docs:section limitations -->
## Ograniczenia

`snapshots`, `overlay_observations` i `sticky_observations` są przekazywane bez
zmian, dopóki nie powstaną ich własne kontrakty. `evidence.json` jest deklaracją
z przeliczalnymi digestami: nie jest podpisem, a osoba mogąca przepisać cały
run i łańcuch zdarzeń może obliczyć nowe hashe. Zapis do UrtLog i powiązanie z
UriBus są zablokowane po stronie `uritime/urtlog` (aktywny `ticket-128`
rezerwuje `src/urtlog/cli.py`) i `uritime/uribus` (SDK tylko na
`ticket/001-uri-bus-sdk`), więc ta warstwa pozostaje po stronie producenta. Model nie jest podpisem,
nie potwierdza autorstwa i nie zastępuje weryfikacji integralności. Zgodność
schematu nie dowodzi poprawności aplikacji.

<!-- docs:section next_actions -->
## Następne kroki

Dodać wspólny scenariusz WEB/CLI/API (TW-082-04), który pozwoli konsumentowi
zestawić raporty różnych interfejsów dla jednej zadeklarowanej rewizji.
Rewizja pozostaje deklaracją; dowód, że cel serwuje właśnie tę wersję, wymaga
osobnego kontraktu digestów serwowanych zasobów i nie jest tu twierdzony.
Ekstrakcja rezultatu z kontraktów API (JSON pointer) jest osobnym rozszerzeniem.
