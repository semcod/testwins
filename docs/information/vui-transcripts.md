---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "vui-transcripts",
  "kind": "information",
  "version": 1,
  "title": "Referencyjne transkrypcje VUI i ich porównanie",
  "status": "proposed",
  "owner": "semcod/testwins",
  "created": "2026-12-10",
  "updated": "2026-12-10",
  "review_after": "2027-01-10",
  "source_revision": "d4ce58d4fc20e936ce9cbf98544e3961db6c8a38",
  "affected_repositories": [
    "semcod/testwins"
  ],
  "evidence": [
    "repo://semcod/testwins/testwins/vui.py",
    "repo://semcod/testwins/tests/test_vui.py",
    "repo://semcod/testwins/testwins/schemas/vui-transcript.v1.schema.json",
    "repo://semcod/testwins/project/ticket-029/README.md"
  ]
}
---

# Referencyjne transkrypcje VUI

<!-- docs:section purpose -->
## Cel

Interfejs głosowy ocenia się transkrypcją tur, nie zrzutem ekranu. Testwins
przyjmuje **zadeklarowaną** transkrypcję referencyjną i zaobserwowaną, porównuje
je i wskazuje dokładną turę oraz pole, które się różni.

<!-- docs:section scope -->
## Zakres

```yaml
schema: testwins.vui-transcript/v1
id: checkout-flow
turns:
  - role: user
    text: Chcę zapłacić
  - role: system
    text: Potwierdź kwotę 10 złotych
```

- `role`: `user` albo `system`; `text`: niepusty, do 4000 znaków; 1..500 tur.
- Porównanie: `compare(reference, observed, roles, ordered)` zwraca
  `testwins.vui-report/v1` ze `status` (`match`, `mismatch`, `incomplete`),
  listą `differences` i digestami obu transkrypcji.
- Normalizacja obejmuje wyłącznie białe znaki i wielkość liter; treść nie jest
  przepisywana ani tłumaczona.
- `roles` zawęża porównanie do wybranego mówcy, `ordered: false` porównuje zbiory
  tur bez kolejności.

Poza zakresem: rozpoznawanie mowy, synteza, ocena jakości audio, pomiar latencji
głosu i tłumaczenie treści.

<!-- docs:section evidence -->
## Dowody

- `testwins/vui.py` — walidacja, `normalize`, `digest_turns`, `compare`,
  `exit_code`, `summarize`, `write_report`, `dispatch`.
- `testwins/schemas/vui-transcript.v1.schema.json` oraz
  `testwins/schemas/vui-report.v1.schema.json` — generowane z modeli
  `VuiTranscriptV1` i `VuiReportV1`.
- `tests/test_vui.py` — 31 testów: walidacja zamkniętego dokumentu, różnica
  tekstu i roli wskazana numerem tury, brakująca i nadmiarowa tura, filtr ról,
  porównanie bez kolejności, `incomplete` przy pustej transkrypcji, kody wyjścia
  0/1/2 i zapis raportu bez modyfikacji wejść.
- Wynik `python3 -m pytest -q -m 'not browser'`: 528 passed.

<!-- docs:section content -->
## Użycie

```bash
python -m testwins vui --reference reference.json --observed observed.json
python -m testwins vui --reference reference.json --observed observed.json \
  --roles user --unordered --json --out artifacts/vui
```

Kody wyjścia: `0` dopasowanie, `1` niezgodność, `2` niepełne dane. Raport trafia
do `out/report.json`, a pliki wejściowe pozostają nietknięte.

Zasady, które trzeba znać:

1. **Brak porównywalnych tur to `incomplete`, nie `match`.** Pusta transkrypcja
   po filtrze ról nie może udawać zaliczenia.
2. **Nadmiarowa tura też jest niezgodnością.** Dodatkowa odpowiedź systemu jest
   zmianą zachowania, nie kosmetyką.
3. **Digest obejmuje role i znormalizowany tekst**, więc dwa przebiegi tej samej
   rozmowy mają ten sam digest niezależnie od wielkości liter i spacji.
4. **Rola jest częścią kontraktu.** Zamiana mówcy jest raportowana jako różnica
   pola `role`, a nie jako różnica tekstu.

<!-- docs:section limitations -->
## Ograniczenia

Transkrypcja jest deklaracją: Testwins nie wie, czy urządzenie faktycznie
usłyszało wypowiedź, ani jak brzmiał głos. Zgodność tekstu nie dowodzi jakości
rozpoznawania mowy, głośności, latencji ani poprawności biznesowej. Model nie
jest podpisem; integralność plików wymaga osobnej kontroli hashy.

<!-- docs:section next_actions -->
## Następne kroki

Podłączyć transkrypcje do wspólnego scenariusza (TW-082-04) jako czwarty
interfejs oraz do rezultatu biznesowego (TW-082-03), gdy wartość z rozmowy ma
trafić do raportu. Pomiar jakości ASR i audio pozostaje osobnym kontraktem i nie
jest tu twierdzony.
