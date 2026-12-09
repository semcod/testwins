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

<!-- docs:section question -->
## Po co osobny kontrakt raportu

Konsument raportów Testwins musiał dotąd czytać słowniki i importować moduły
wewnętrzne (`testwins.config`, `testwins.runner`, `testwins.verification`).
`testwins.reports` daje jeden typowany punkt wejścia dla czterech dialektów,
które Testwins już zapisuje, i nie zmienia żadnego producenta.

<!-- docs:section facts -->
## Powierzchnia publiczna

```python
from testwins import reports

model = reports.parse(reports.REPORT, payload)   # ReportV1
model.gate.exit_code                             # 0, 1 lub 2
model.coverage.incomplete_cells                  # typowane, nie dict
payload == model.to_dict()                       # True
```

| Dialekt | Model | Schemat |
|---|---|---|
| `testwins.report/v1` | `ReportV1` | `schemas/report.v1.schema.json` |
| `testwins.api-report/v1` | `ApiReportV1` | `schemas/api-report.v1.schema.json` |
| `testwins.tui-report/v1` | `TuiReportV1` | `schemas/tui-report.v1.schema.json` |
| `testwins.task-result/v1` | `TaskResultV1` | `schemas/task-result.v1.schema.json` |
| `testwins.gate/v1` | `GateV1` | `schemas/gate.v1.schema.json` |
| `testwins.report-manifest/v1` | `ReportManifestV1` | `schemas/report-manifest.v1.schema.json` |

Trzy zasady, które trzeba znać przed użyciem:

1. **Model nie weryfikuje.** Hash, manifest i łańcuch zdarzeń sprawdza
   `testwins verify`, akceptację `testwins gate`. Model tylko ustala kształt.
   Obcy dialekt przekazany do `gate.evaluate` nadal kończy się
   `unsupported_report_schema`, a nie przejściem.
2. **Model nie gubi danych.** Klucze, których model nie nazywa, trafiają do
   `unknown` i wracają w `to_dict()`. Dlatego `from_dict(p).to_dict() == p`,
   a nowe pole producenta nie wymaga natychmiastowej zmiany modelu.
3. **Schemat jest generowany z modelu.** `python -m testwins.reports` przepisuje
   `testwins/schemas/*.json`; test `test_committed_schemas_match_the_models`
   wykrywa rozjazd, więc plik i model nie mogą opisywać różnych kontraktów.

Schematy są w dystrybucji (`schemas/*.json` w wheelu), mają
`additionalProperties: true` i stałą `schema`, więc walidacja w innym języku
nie wymaga Pythona. Modele zagnieżdżone (`CellV1`, `CheckV1`, `FindingV1`,
`CoverageV1`, `SummaryV1`, `GateV1`, `ApiCheckV1`, `TuiFindingV1`,
`ManifestEvidenceV1`) nie mają własnego klucza `schema`, bo są fragmentami
raportu nadrzędnego.

<!-- docs:section limitations -->
## Ograniczenia i następne kroki

Raport nadal nie wiąże dowodu z rewizją badanej aplikacji (TW-082-02) i nie
eksportuje rezultatu biznesowego (TW-082-03); oba pola są osobnymi ticketami i
nie mogą być udawane w modelu. `snapshots`, `overlay_observations` i
`sticky_observations` pozostają przekazywane bez zmian, dopóki nie powstaną ich
własne kontrakty. Model nie jest podpisem ani gwarancją autorstwa.
