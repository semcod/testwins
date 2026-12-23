---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "shared-scenario",
  "kind": "information",
  "version": 1,
  "title": "Wspólny scenariusz WEB/CLI/API i jego kompilacja do kontraktów natywnych",
  "status": "proposed",
  "owner": "semcod/testwins",
  "created": "2026-12-09",
  "updated": "2026-12-09",
  "review_after": "2027-01-09",
  "source_revision": "716d07c58e002e55e8a44375d26a5ae714efb5ff",
  "affected_repositories": [
    "semcod/testwins"
  ],
  "evidence": [
    "repo://semcod/testwins/testwins/shared_scenario.py",
    "repo://semcod/testwins/tests/test_scenario.py",
    "repo://semcod/testwins/scenarios/shared.example.yaml",
    "repo://semcod/testwins/project/ticket-027/README.md"
  ]
}
---

# Wspólny scenariusz WEB/CLI/API

<!-- docs:section purpose -->
## Cel

Jedna deklaracja scenariusza, ten sam identyfikator scenariusza i trzy
interfejsy: przeglądarka, terminal i API. Dzięki temu odbiorca dowodu może
zestawić raporty różnych interfejsów dla jednej zadeklarowanej rewizji.

<!-- docs:section scope -->
## Zakres

`testwins.shared-scenario` **kompiluje** scenariusz do dokumentów, które już
istnieją i są walidowane przez natywne parsery. Nie powstaje czwarty executor:

| Interfejs | Dokument wynikowy | Walidator |
|---|---|---|
| WEB | konfiguracja `testwins.config/v1` z jednym `journey` | `config.validate` |
| CLI | jeden `testwins.task/v1` (`backend: terminal`) na krok | `tasks.validate_task` |
| API | jeden `testwins.api/v1` z requestami = krokami | `api_contracts.load` |

Poza zakresem: wykonywanie scenariusza (robią to istniejące runnery), mapowanie
wyników na receipts (TW-082-11) i powiązanie z execution ID (TW-082-07).

<!-- docs:section evidence -->
## Dowody

- `testwins/shared_scenario.py` — `validate`, `load`, `compile_web`,
  `compile_cli`, `compile_api`, `plan`, `dispatch`.
- `tests/test_scenario.py` — 37 testów: zamknięta walidacja, kompilacja
  akceptowana przez natywne walidatory, odrzucenie kroku web bez oczekiwania,
  odrzucenie żądania API poza originem i mutacji bez `allow_mutation`,
  deterministyczny plan, zapis artefaktów.
- `scenarios/shared.example.yaml` — przykładowy scenariusz, który waliduje się
  w testach.
- `python -m testwins shared-scenario validate --scenario scenarios/shared.example.yaml`.

<!-- docs:section content -->
## Użycie

```bash
python -m testwins shared-scenario validate --scenario scenarios/shared.example.yaml
python -m testwins shared-scenario compile --scenario scenarios/shared.example.yaml \
  --base-url http://127.0.0.1:8080 --output artifacts/shared-scenario
```

```yaml
schema: testwins.scenario/v1
id: cart-total
steps:
  - id: open-cart
    web:
      path: /cart
      action: assert
      selector: '#total'
      expect: {kind: visible, selector: '#total'}
    cli:
      command: ['python', '-m', 'demo', 'cart']
      steps:
        - action: expect
          value: 'Total:'
        - action: eof
    api:
      path: /v1/cart
      method: GET
      expect:
        status: 200
```

Zasady:

1. Krok deklaruje co najmniej jeden interfejs; `web`, `cli`, `api` są zamknięte.
2. `web.path` wybiera wejście journey i nie jest polem kroku; każdy krok web
   wymaga `expect`, bo tego wymaga natywny walidator konfiguracji.
3. Identyfikator zadania CLI to `<scenario>-<step>` (limit 64 znaków), a
   identyfikator żądania API to identyfikator kroku — te same nazwy co w planie.
4. `plan.json` (`testwins.scenario-plan/v1`) jest deterministyczny: lista
   interfejsów, kroków i artefaktów, bez czasu i bez ścieżek bezwzględnych.
5. `compile` najpierw waliduje scenariusz i dopiero wtedy tworzy katalog —
   nieudana walidacja nie zostawia artefaktów.

<!-- docs:section limitations -->
## Ograniczenia

Scenariusz nie jest dowodem wykonania: plan wymienia jednostki, a nie wyniki.
Kroki web nadal wymagają przeglądarki, a kroki CLI/API wymagają jawnego
uruchomienia odpowiedniego runnera. Mapowanie artefaktów na receipts i
`execution_id` pozostaje osobnymi ticketami.

<!-- docs:section next_actions -->
## Następne kroki

Podłączyć `plan.json` do receipts UriPot (TW-082-11) i do `execution_id`
(TW-082-07), a wynik biznesowy per interfejs oprzeć na już istniejącym
`business_result` (TW-082-03).
