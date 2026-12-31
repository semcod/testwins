# Katalog błędów TestWins

Kody opisują nieudaną lub niepełną operację TestWins i są zgodne z `wellmanifest/logs`.
Reguły znajdowane w badanej aplikacji (np. `TW-TEXT-OVERLAP`) to wyniki audytu, a nie
awarie programu; opisuje je [`docs/RULES.md`](../docs/RULES.md).

| Kod | Znaczenie | Gdzie powstaje |
| --- | --- | --- |
| [`TW-BROWSER-UNAVAILABLE`](TW-BROWSER-UNAVAILABLE.md) | Przeglądarka niedostępna | `testwins/runner.py` |
| [`TW-CAPTURE-FAILED`](TW-CAPTURE-FAILED.md) | Nie udało się zebrać obserwacji UI | `testwins/runner.py` |
| [`TW-CELL-FAILED`](TW-CELL-FAILED.md) | Niekompletna komórka macierzy | `testwins/runner.py` |
| [`TW-EVIDENCE-INTEGRITY`](TW-EVIDENCE-INTEGRITY.md) | Naruszona integralność dowodów | opis przygotowany; kod nie jest jeszcze emitowany |
| [`TW-PROPOSAL-REJECTED`](TW-PROPOSAL-REJECTED.md) | Odrzucona propozycja ticketu | opis przygotowany; kod nie jest jeszcze emitowany |
