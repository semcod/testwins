---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r630-p07-repeat-gate-and-axe",
  "kind": "analysis",
  "version": 1,
  "title": "Testwins: kwalifikacja P07 Atlas r6.30 (repeats 1 vs 2 i axe)",
  "status": "accepted",
  "owner": "semcod/testwins",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-01-28",
  "source_revision": "d8ac8102cba5935cce0b9c1b9f235124b4c89ae5",
  "affected_repositories": [
    "semcod/testwins"
  ],
  "evidence": [
    "repo://semcod/testwins/testwins/gate.py",
    "repo://semcod/testwins/testwins/resources/axe.min.js",
    "artifact://atlas-r6.30/walidacja/r630/LATEST-READBACK.md#sha256=bc8ca4e3ff367c8b0e6c4b79ccadec41ce4a6210d446ed5f71ff31c3d2d85b97",
    "artifact://atlas-r6.30/walidacja/r630/portfolio-index.json#sha256=288ca36b1cd2e5fb3d34195b851c99c66153dae120734e3ef3948385d38fe400",
    "artifact://semcod/testwins/r630-p07-qualification/results.json#sha256=fa9c4d0cc800201585d47eb47f06ef0a423b2906471739c0855fe4302c0b20d4",
    "artifact://semcod/testwins/r630-p07-qualification/clean-r1/manifest.json#sha256=b1832338142d018ac2e11cf201dd56dc06cc918c96cc746f72cd314532d11097",
    "artifact://semcod/testwins/r630-p07-qualification/visual-r1/manifest.json#sha256=e8150f08e7a4814a9a075696a959c1d84a661803cb878441413e2f09b08e7f6f",
    "artifact://semcod/testwins/r630-p07-qualification/visual-r2/manifest.json#sha256=e890b5ea97de3dd4b669ac49b74119facf60451d844aa03ef25975400102670a",
    "artifact://semcod/testwins/r630-p07-qualification/assert-fail-r1/manifest.json#sha256=aa5f836062a83ffd31e06a09db24de608a26c5d9e9faddb6b3b2a080b000d6eb"
  ]
}
---

# Testwins: kwalifikacja P07 Atlas r6.30 (repeats 1 vs 2 i axe)

<!-- docs:section question -->
## Pytanie i wynik

Czy po scaleniu PR `#39` (`92d192f`) rzeczywisty przebieg przeglądarkowy
`Testwins` (`main` na `d8ac8102`) z włączonym `axe` poprawnie rozróżnia na
fikcyjnym statycznym GUI cztery sytuacje: czystą próbę `repeats: 1`,
kandydatów wizualnych przy `repeats: 1`, powtórzone naruszenia przy
`repeats: 2` oraz zwykłą nieudaną asercję przy `repeats: 1`? **Tak** dla
pojedynczej komórki `desktop` w Google Chrome `157.0.8103.78`:
`clean-r1` → `passed/0`, `visual-r1` → `incomplete/2`
(`visual_confirmation_impossible`), `visual-r2` → `failed/1` (`3`
potwierdzone naruszenia `axe` i nakładania tekstu), `assert-fail-r1` →
`failed/1` (`required_assertion_failed`). Wszystkie cztery manifesty
przeszły `testwins verify` (`valid: true`).

<!-- docs:section scope -->
## Zakres

Kwalifikacja dotyczy wyłącznie `semcod/testwins` (`ticket-035`, workstream
`integration`, rozłączny od otwartego `PR #41` / `ticket-034` na
`application`). Użyto trzech fikcyjnych stron HTML serwowanych wyłącznie na
`127.0.0.1` (port efemeryczny, serwer zamknięty po przebiegu). Nie
modyfikowano kodu aplikacji, nie dotykano `maskservice/c2004`, sprzętu
RPi/DisplayNet, Tauri ani obrazów Debian/arm64, i nie zaimportowano żadnego
z kandydatów `Atlas r6.30` (`auto_import: false`, `authority: false`).

<!-- docs:section method -->
## Metoda

1. Przygotowano trzy statyczne strony HTML (dane fikcyjne, offline) i cztery
   konfiguracje `testwins.config/v1` (`matrix: chromium`, `headless: true`,
   `color_scheme: dark`, `devices.desktop: 1440x900`, `app_revision.revision: r630-p07-synthetic-v1`,
   `axe: {enabled: true, required: true, path: testwins/resources/axe.min.js}`).
2. Wywołano `testwins validate`, `testwins run --chromium-executable /usr/bin/google-chrome`
   oraz `testwins verify` dla każdego przypadku przez lokalny runner
   `cotutorial --twinerd` (`r630-p07-testwins-repeat-gate-and-axe`).
3. Porównano kody wyjścia (`0`/`1`/`2`), `gate.status`,
   `gate.confirmation_possible`, `gate.reasons`, `summary.candidate`,
   `summary.confirmed`, statusy `axe` oraz spójność manifestów.

<!-- docs:section evidence -->
## Dowody

Surowe artefakty, fixture HTML i konfiguracje pozostają lokalnie w
ignorowanym katalogu operacyjnym repozytorium
(`.subactor/recovery/r630-p07-qualification/`).

| Przypadek | Run ID | Pliki | SHA-256 `manifest.json` | `verify` |
|---|---|---:|---|---|
| `clean-r1` | `2026-12-28T130251-737Z-46760957` | 37 | `b1832338142d018ac2e11cf201dd56dc06cc918c96cc746f72cd314532d11097` | `valid: true` (`6` zdarzeń) |
| `visual-r1` | `2026-12-28T130259-510Z-4ff56618` | 16 | `e8150f08e7a4814a9a075696a959c1d84a661803cb878441413e2f09b08e7f6f` | `valid: true` (`3` zdarzenia) |
| `visual-r2` | `2026-12-28T130303-075Z-ea2e9890` | 23 | `e890b5ea97de3dd4b669ac49b74119facf60451d844aa03ef25975400102670a` | `valid: true` (`4` zdarzenia) |
| `assert-fail-r1` | `2026-12-28T130307-351Z-d2b02e48` | 30 | `aa5f836062a83ffd31e06a09db24de608a26c5d9e9faddb6b3b2a080b000d6eb` | `valid: true` (`5` zdarzeń) |

Zbiorcze zestawienie `results.json`:
`sha256: fa9c4d0cc800201585d47eb47f06ef0a423b2906471739c0855fe4302c0b20d4`.
Środowisko przeglądarki: `/usr/bin/google-chrome` (`Google Chrome 157.0.8103.78`);
weryfikat `testwins verify` sprawdza wyłącznie integralność hashy (nie podpis).

<!-- docs:section facts -->
## Wyniki

| Przypadek | `repeats` | `axe` | Gate | Kod wyjścia | `confirmation_possible` | Kandydaci / Potwierdzone | `gate.reasons` |
|---|---:|---|---|---:|---|---:|---|
| `clean-r1` | 1 | `completed` ×4 | `passed` | 0 | `false` | 0 / 0 | `[]` |
| `visual-r1` | 1 | `completed` ×1 | `incomplete` | 2 | `false` | 3 / 0 | `["visual_confirmation_impossible"]` |
| `visual-r2` | 2 | `completed` ×2 | `failed` | 1 | `true` | 0 / 3 | `["confirmed_visual_violation"]` |
| `assert-fail-r1` | 1 | `completed` ×3 | `failed` | 1 | `false` | 1 / 0 | `["required_assertion_failed", "visual_confirmation_impossible"]` |

Wszystkie cztery przypadki osiągnęły `validate_rc: 0`, `verify_rc: 0` oraz
`coverage.state: "complete"` (`0/1` niepełnych komórek).

Wykryte naruszenia w `visual-r1` (`candidate`) i potwierdzone w `visual-r2`
(`confirmed`):
1. `TW-AXE-BUTTON-NAME` (`high`) — przycisk bez dostępnej nazwy.
2. `TW-AXE-COLOR-CONTRAST` (`high`) — `Kontrast 1.18:1 (wymagane 4.5:1) · fg=#2b3547 bg=#1e293b`.
3. `TW-TEXT-OVERLAP` (`high`) — nakładające się zakresy tekstowe przycisków.

W `assert-fail-r1` wykryto `TW-FUNCTION-ASSERTION` (`high`, `candidate`),
co utrzymało status `failed` (`exit_code: 1`) mimo `repeats: 1`.

<!-- docs:section hypotheses -->
## Interpretacja

1. Zachowanie `#39` odpowiada dokładnie deklaracji w `Atlas r6.30`: pojedyncza
   próba z kandydatem wizualnym zwraca `incomplete/2` zamiast cichego `passed/0`,
   podczas gdy dwie porównywalne próby promują te same trzy naruszenia
   (`axe` i nakładanie tekstu) do `confirmed` i `failed/1`.
2. Czysta pojedyncza próba (`clean-r1`) zwraca `passed/0` mimo
   `confirmation_possible: false` — brak kandydatów pozwala zaliczyć
   obowiązkowe asercje, ale nie stanowi potwierdzenia wizualnego.
3. W `assert-fail-r1` nieudana asercja funkcjonalna zapisuje się w
   `summary.candidate: 1`, przez co `reasons` zawiera także
   `visual_confirmation_impossible`; bramka poprawnie utrzymuje jednak
   wyższy priorytet `failed/1` (`required_assertion_failed`).

<!-- docs:section limitations -->
## Ograniczenia

- Przebieg obejmuje wyłącznie jedną komórkę (`desktop` 1440×900, Chromium)
  na `main` (`d8ac8102`); asymetria `repeats` między wieloma komórkami
  (adresowana przez otwarte `PR #41` / `ticket-034`) nie była tutaj testowana.
- Nie testowano rzeczywistych aplikacji (`maskservice/c2004`, DisplayNet,
  `FakturApp`), Firefox/WebKit, Tauri, Linux `arm64`, obrazów Debiana ani
  dotyku/kiosku RPi (`NOT_RUN` / `UNKNOWN`).
- Do uruchomienia użyto systemowego `/usr/bin/google-chrome` (`157.0.8103.78`);
  zarządzany binarny `chrome-headless-shell-1228` Playwrighta nie jest
  zainstalowany w `~/.cache/ms-playwright/`.
- W repozytorium pozostają zastane ostrzeżenia `DOCS_REVIEW_DUE`, 2 błędy
  `DOCS_METADATA` w `.governance/docs/` oraz 11 błędów `wellman check`
  (historyczne lease'y `ticket-001`–`012` i brak `.governance/poa.json`).

<!-- docs:section recommendations -->
## Rekomendacje

1. Po scaleniu `PR #41` (`ticket-034`) rozszerzyć syntetyczną matrycę o dwie
   komórki z asymetrycznym `repeats` (`1` vs `2`), aby zweryfikować ocenę
   `confirmation_possible` na poziomie każdej komórki.
2. W profilach `configs/c2004/*.yaml` rozważyć osobny ticket włączający
   `axe` (`testwins/resources/axe.min.js`) dla syntetycznych lub
   autoryzowanych przebiegów, bez zmiany bramek sprzętowych.
3. Rozważyć doprecyzowanie w osobnym tickecie `application`, czy
   `TW-FUNCTION-ASSERTION` powinno wyzwalać `visual_confirmation_impossible`
   w `gate.reasons` przy `repeats: 1` (obecnie kod wyjścia pozostaje `1`).
4. Nie importować automatycznie kandydatów `Atlas r6.29` / `r6.30`
   (`45` unikalnych propozycji badawczych).
