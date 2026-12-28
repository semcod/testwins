---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r629-testwins-readback",
  "kind": "analysis",
  "version": 1,
  "title": "Testwins: odczyt kontrolny Atlas r6.29 (TW-R01–TW-R07)",
  "status": "accepted",
  "owner": "semcod/testwins",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-01-28",
  "source_revision": "c1efd2b5be5f5239ba77b7b99e1bb0131416bbf0",
  "affected_repositories": [
    "semcod/testwins"
  ],
  "evidence": [
    "repo://semcod/testwins/pyproject.toml",
    "repo://semcod/testwins/docs/analysis/c2004-displaynet-tests.md",
    "repo://semcod/testwins/configs/c2004/ux.yaml",
    "repo://semcod/testwins/configs/c2004/keyboard.yaml",
    "repo://semcod/testwins/configs/c2004/audit.yaml",
    "repo://semcod/testwins/configs/c2004/frames.yaml",
    "repo://semcod/testwins/configs/c2004/confignet.yaml",
    "repo://semcod/testwins/testwins/resources/axe.min.js",
    "artifact://atlas-r6.29/planfile-review-index-r629.json#sha256=2a5b971465bc03baa97778a5f4b91766061302e87049edf7ac5cffacd340c958",
    "artifact://atlas-r6.29/walidacja/r629/planfile-candidates/semcod/testwins/proposals.json#sha256=5295f6b0adb82dcee22ed03e723f908b099ef5223c9f24667c4f5bbf4fac3630",
    "artifact://atlas-r6.29/walidacja/r629/planfile-candidates/uritime/urireflect/proposals.json#sha256=0b3ecb1b005ac1be9c0f3313bd4f1cb93c6a725c20c922120280c34f93f9574b",
    "artifact://atlas-r6.29/walidacja/r629/planfile-candidates/maskservice/c2004/proposals.json#sha256=40f06f64d6ab9e21d5304836a3a93649009482aa64caf76e5e5b84ee759bfbcc",
    "artifact://atlas-r6.29/walidacja/r629/TESTWINS-TODO.md#sha256=c9a88ec38a61ca706909f51c621f2dfcd9b572680cb3db5701da752f9b345c78"
  ]
}
---

# Testwins: odczyt kontrolny Atlas r6.29 (TW-R01–TW-R07)

<!-- docs:section question -->
## Pytanie i wynik

Jak pozycje badawcze `TW-R01`–`TW-R07` oraz powiązane odniesienia `URIReflect`
i `MaskService` z paczki `Atlas r6.29` odpowiadają faktycznemu stanowi repozytorium
`semcod/testwins` (`0.4.2`, `main` na `c1efd2b5`)? Odczyt read-only oraz
syntetyczne testy jednostkowe bez przeglądarki (`205 passed in 2.28s`)
potwierdzają, że większość funkcji `TW-R02`–`TW-R06` ma już pokrycie w
istniejących ticketach `DONE` lub zasobach repozytorium. Nie zaimportowano
żadnego z **14** kandydatów `planfile-candidates` (`auto_import: false`,
`execution_authority: false`) i nie utworzono duplikatów zadań.

<!-- docs:section scope -->
## Zakres

Dokument ma zakres jednego repozytorium (`semcod/testwins`, workstream
`integration`, ticket `ticket-033`) i utrwala wynik odczytu kontrolnego
wykonanego 28 grudnia 2026 r. Nie modyfikowano kodu aplikacji, nie uruchamiano
przeglądarki, nie testowano urządzeń RPi/DisplayNet, Tauri ani obrazów
Debian/arm64, nie ingerowano w obce/aktywne worktrees
(`fix-scrollable-ownclip-overlap`, `ticket-030`, `ticket-032`) ani w
brudny checkout `maskservice/c2004`.

<!-- docs:section method -->
## Metoda

1. Odczytano lokalny stan `semcod/testwins` (`git rev-parse`, `project/ticket-*`,
   `.subactor/leases/*.json`, `pyproject.toml`, `configs/c2004/*.yaml`,
   `docs/README.md`, `docs/analysis/c2004-displaynet-tests.md`, otwarte issue
   i PR-y w GitHub).
2. Zweryfikowano wersje SDK w środowisku lokalnym (`testwins/.venv` oraz
   `pyenv`/CLI `planfile`, `taskinity`, `wellman`).
3. Wykonano syntetyczny pakiet testów jednostkowych bez przeglądarki w
   `semcod/testwins/.venv`:
   `pytest -p no:cacheprovider -q tests/test_fail_closed.py tests/test_integrity.py tests/test_evidence.py tests/test_proposals.py tests/test_reporting.py tests/test_reports.py tests/test_app_revision.py tests/test_business_result.py tests/test_ux.py tests/test_scenario.py`.
4. Obliczono sumy SHA-256 i sprawdzono unikalność `dedupe_key` w plikach
   `planfile-review-index-r629.json` oraz trzech `proposals.json` (bez importu
   i bez uruchamiania `planfile` write path).
5. Sprawdzono obecność lokalną 11 repozytoriów reuse `URIReflect`, lokalne
   odpowiedniki nazw GitHub 404 oraz liczbę repozytoriów Git w `maskservice/*`.
6. Uruchomiono przypięty checker `wellmanifest/docs` dla rewizji
   `fdb0fcaa7c606dc2503cabb71eff64d5f86ee659` (`policy_sha256`:
   `affe2ca5700b8225829d110ef704c793e280efae2349751ab7e3f3ef3303126e`).

<!-- docs:section evidence -->
## Dowody

| Źródło r6.29 | SHA-256 |
|---|---|
| `PLAN.md` | `f251f3eb19532703de33f8e8b69f4995886d43c747c9c5a2369b92dd7f53fd7a` |
| `planfile-review-index-r629.json` | `2a5b971465bc03baa97778a5f4b91766061302e87049edf7ac5cffacd340c958` |
| `walidacja/r629/TESTWINS-TODO.md` | `c9a88ec38a61ca706909f51c621f2dfcd9b572680cb3db5701da752f9b345c78` |
| `walidacja/r629/STRATEGY.md` | `3b228d311c3dd60ab80decfdacbe45749c0ab61e41824f82a70e025034f787a7` |
| `walidacja/r629/MASKSERVICE.md` | `9d08c7ff95226af655658e87d847b23c23173a6d983e66f873557375d8c427d3` |
| `walidacja/r629/PLANFILE-IMPORT.md` | `281c3ecd2bfac840f532a5643236a7a6a3b4c57d02b6d887cb71cd5110792fc0` |
| `walidacja/r629/status.md` | `ee60b59e1064c7194f78d3e83c7276e0e4daebf3d2111684b936c74d067d8c90` |
| `planfile-candidates/semcod/testwins/proposals.json` | `5295f6b0adb82dcee22ed03e723f908b099ef5223c9f24667c4f5bbf4fac3630` |
| `planfile-candidates/uritime/urireflect/proposals.json` | `0b3ecb1b005ac1be9c0f3313bd4f1cb93c6a725c20c922120280c34f93f9574b` |
| `planfile-candidates/maskservice/c2004/proposals.json` | `40f06f64d6ab9e21d5304836a3a93649009482aa64caf76e5e5b84ee759bfbcc` |

Wyniki narzędzi lokalnych:
- Syntetyczny `pytest`: `GOV-PASS: passed (0 errors, 0 warnings)`,
  `205 passed in 2.28s`.
- Baseline `wellman check` (`wellman 0.29.1`, `66` standardów, `7` profili):
  `11 error(s), 12 warning(s)` (zastane błędy: stare schematy lease
  `ticket-001`–`012` oraz brak `.governance/poa.json`; `Application tests were not run.`).
- Baseline `wellmanifest/docs@fdb0fcaa` `check.py`: ostrzeżenia
  `DOCS_REVIEW_DUE` dla `docs/analysis/c2004-displaynet-tests.md`
  (`review_after: 2026-10-24`) i `docs/information/ux-strategies.md`
  (`review_after: 2026-12-23`) oraz 2 zastane błędy `DOCS_METADATA` w plikach
  referencyjnych `.governance/docs/`.

<!-- docs:section facts -->
## Wyniki

### Stan bazowy `semcod/testwins` i SDK

- `HEAD` = `origin/main` = `c1efd2b5be5f5239ba77b7b99e1bb0131416bbf0`,
  `VERSION` = `0.4.2`, `new-project` = `0.20.183`, otwarte PR-y: `0`.
- Otwarte issue GitHub: `#25`, `#32`, `#33`, `#34`. Równoległy aktywny lease
  `ticket-032--github-34-single-repeat-gate` (`workstream: application`)
  dotyczy `#34` i pozostaje rozłączny od `ticket-033` (`integration`).
- `pyproject.toml`: `requires-python >=3.11,<3.14`; zależności rdzeniowe:
  `playwright>=1.57,<2`, `PyYAML>=6.0.3,<7`, `Pillow>=11.3,<13`,
  `jsonschema>=4.23,<5`; opcjonalne: `testql>=1.2.66,<2`,
  `opencv-python-headless>=4.10,<5`, `numpy>=1.26,<3`, `pexpect`,
  `pyte>=0.8.2,<1`, `goal>=2.1.0`, `costs>=0.1.53`. Dołączony zasób:
  `testwins/resources/axe.min.js` (`553446` bajtów).
- W `testwins/.venv`: `playwright 1.61.0`, `PyYAML 6.0.3`, `Pillow 12.3.0`,
  `jsonschema 4.26.0`, `pytest 9.2.0`; `testql`, `opencv-python-headless`,
  `numpy` i dystrybucja `testwins` mają status `NOT_INSTALLED` (testy
  uruchomiono ze źródeł).
- W środowisku `pyenv`/CLI: `planfile 0.1.132`, `taskinity 0.4.5`,
  `wellman 0.29.1`; `uribus` ma status `NOT_INSTALLED`.
- Lokalne tickety przed `ticket-033`: 22 katalogi (`ticket-001`, `004`, `005`,
  `007`, `008`, `009`, `010`, `012`, `016`–`022`, `024`–`029` ze statusem
  `DONE` oraz `ticket-031` z `README` wskazującym `IN_PROGRESS`, mimo że
  `.subactor/leases/ticket-031--adopt-new-project.json` ma `"phase": "released"`).
- Profile `configs/c2004/` (`5` plików: `audit.yaml`, `confignet.yaml`,
  `frames.yaml`, `keyboard.yaml`, `ux.yaml`): wszystkie mają
  `schema: testwins.config/v1`, `axe.enabled: false`, `matrix: chromium`,
  `headless: true`, `color_scheme: dark`.

### Rekoncyliacja `TW-R01`–`TW-R07`

| ID r6.29 | Stan lokalny | Mapowanie na istniejące prace | Status |
|---|---|---|---|
| `TW-R01` (P0) | Zweryfikowano wersję, `pyproject.toml`, `.venv`, 22 tickety i 4 otwarte issue. | Niniejszy dokument (`ticket-033`) + rozbieżność statusu `ticket-031`. | `reconcile` |
| `TW-R02` (P0) | Syntetyczne testy `fail_closed`, `integrity`, `reporting`, `reports` przeszły (`205 passed`). | Uwaga na otwarte issue `#34` (`capture.repeats: 1`, równoległy `ticket-032`). | `existing` (część `#34` w toku) |
| `TW-R03` (P1) | Istnieje 5 profili `configs/c2004/` i raport `docs/analysis/c2004-displaynet-tests.md`. | `ticket-008` / `PLF-008` (`DONE`, `review_after: 2026-10-24`). Brak testu syntetycznego GUI oraz Tauri/arm64. | `existing` (Tauri/arm64 `UNKNOWN`) |
| `TW-R04` (P1) | Dołączone `resources/axe.min.js`, `configs/c2004/keyboard.yaml`, `ticket-004`/`010`/`012` (`DONE`). | W `configs/c2004/*.yaml` `axe.enabled: false`; audyt WCAG nie był uruchamiany. | `existing` (uruchomienie `NOT_RUN`) |
| `TW-R05` (P1) | Istnieje `test_ux.py`, `docs/information/ux-strategies.md` (`review_after: 2026-12-23`), `ticket-001` (`DONE`). | Porównanie przed/po na żywym lub fikcyjnym GUI wymaga osobnego przebiegu. | `existing` |
| `TW-R06` (P1) | Istnieją `ticket-024`–`028` (`DONE`: typed report SDK, app revision, business result, shared scenario, execution evidence). | Zgodność odczytu z `uritime/uribus` (`NOT_INSTALLED` w pyenv) i `APIFit` pozostaje do weryfikacji. | `reconcile` |
| `TW-R07` (P1) | `planfile-review-index-r629.json`: `104` projekty, `256` kanonicznych propozycji, `auto_import: false`, `execution_authority: false`, `import_performed: false`, `native_validation: NOT_RUN`. | `14` nieprzyjętych kandydatów (`testwins`: 7, `urireflect`: 4, `c2004`: 3), `14/14` unikalnych `dedupe_key`. Zero zaimportowanych. | `absent` (import wstrzymany) |

### Odniesienia `URIReflect` i `MaskService`

- `uritime/urireflect`: `MISSING_LOCAL`. Wszystkie **11** repozytoriów reuse
  jest obecnych lokalnie: `uritime/uribus` (`441a93d`, `0.3.0`, gov `0.20.187`),
  `uritime/urtlog` (`fb61bf8`, `0.4.3`, gov `0.20.166`), `semcod/gitev`
  (`88d12df`, `0.7.16.dev0`, gov `0.20.181`), `semcod/grapholog` (`61a8d0c`,
  `0.5.1`, gov `0.20.187`), `semcod/regix` (`e298f2b`, `0.1.34`, gov `0.24.0`),
  `semcod/redup` (`d171cb8`, `0.4.49`, gov `0.20.54`), `semcod/pyqual`
  (`9afa675`, `0.2.0`, gov `0.20.46`), `semcod/archpat` (`fd343f8`, `0.1.0`,
  gov `0.20.187`), `wellmanifest/priority` (`8c57cde`, `0.1.0-dev`, gov `0.24.0`),
  `wellmanifest/urg` (`a8c7257`, `0.1.0-dev`, gov `0.20.184`),
  `wellmanifest/sorust` (`db043ea`, `0.1.0`, gov `0.20.162`).
- Rozwiązanie nazw zgłoszonych w `STRATEGY.md` jako GH 404:
  `subactor/priority` → `wellmanifest/priority` (`8c57cde`),
  `subactor/autonomy` → `wellmanifest/autonomy` (`fec3927`, `0.8.1`, `wt=2`, `dirty`),
  `subactor/validator` → `subactor/validator-agent` (`5d46085`, `0.9.97`, `wt=14`),
  `subactor/willman` → `paxlet-com/willman` (`615707a`, `0.3.8`, `wt=6`),
  `subactor/taskinity` → `semcod/taskinity` (`8d73f22`, gov `0.24.0`),
  `subactor/platform` (`131c09e`, `2.2.1`, `wt=4`, `dirty`),
  `subactor/registry` (`f655ca2`, `0.1.0`, gov `0.20.165`).
- `maskservice/*`: na dysku znajduje się **74** nieukrytych repozytoriów Git
  (**75** łącznie z `.github`, zgodne z uwagą `73/74` w profilu organizacji).
  Brakuje lokalnie `recovery-images` i `i2c-pwm-mosfet-driver`.
  `maskservice/c2004` (`f2f26ace4`, `1.1.112`) jest brudny (`M app.doql.less`,
  `?? deps.json`) i nie był dotykany.

<!-- docs:section hypotheses -->
## Interpretacja

Duża część proponowanych badań `TW-R03`–`TW-R05` pokrywa się z zamkniętymi
ticketami (`ticket-001`, `004`, `007`, `008`, `010`, `012`) oraz pakietem SDK
raportów (`ticket-024`–`029`). Największe rzeczywiste luki dotyczą:
1. weryfikacji bramki dla `capture.repeats: 1` (issue `#34`, obsługiwane osobno w `ticket-032`),
2. uruchomienia `axe` (wyłączonego w zastanych profilach `configs/c2004/*.yaml`)
   oraz syntetycznego przebiegu przeglądarkowego bez sprzętu,
3. przestarzałych dat przeglądu (`DOCS_REVIEW_DUE`) i rozjazdu statusu `ticket-031`.

<!-- docs:section limitations -->
## Ograniczenia

- Nie uruchomiono testów przeglądarkowych Playwright (`-m browser`), Tauri,
  Linux `arm64`, obrazów Debiana ani fizycznego RPi/DisplayNet (`NOT_RUN` / `UNKNOWN`).
- Nie wywołano natywnego walidatora importu Planfile na aktywnym store —
  sprawdzono wyłącznie strukturę i unikalność `dedupe_key` w plikach `r6.29`.
- `wellmanifest/docs` `check.py` w wersji przypiętej `fdb0fcaa` nie obsługuje
  flagi `--prepare`; użyto trybu `--root` + `--standard-revision`.
- Nie usuwano zastanych ostrzeżeń `DOCS_REVIEW_DUE`, błędów `DOCS_METADATA`
  w `.governance/docs/` ani błędów `wellman check` dla historycznych lease'ów
  `ticket-001`–`012` i brakującego `.governance/poa.json`.

<!-- docs:section recommendations -->
## Rekomendacje

1. Nie importować automatycznie 14 kandydatów `r6.29` i nie tworzyć duplikatów
   ticketów dla `TW-R03`–`TW-R05`.
2. Jako następny krok techniczny (`TW-R03`/`TW-R04`) uruchomić Testwins z
   włączonym `axe` na fikcyjnej statycznej aplikacji GUI, bez dotykania
   `maskservice/c2004` i sprzętu.
3. W osobnym tickecie `governance` uzgodnić status `project/ticket-031/README.md`
   z fazą `released` jego lease'a oraz odświeżyć daty `review_after` w
   `docs/analysis/c2004-displaynet-tests.md` i `docs/information/ux-strategies.md`.
4. Śledzić zakończenie równoległego `ticket-032` (issue `#34`) i pozostałych
   otwartych issue (`#25`, `#32`, `#33`) w ich własnych ticketach.
