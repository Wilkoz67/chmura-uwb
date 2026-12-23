# Lab 6 – analiza próbki

| Grupa | Zakończone | Odrzucone biznesowo | Odsetek |
| --- | ---: | ---: | ---: |
| `standard` | 4 | 1 | 25% |
| `limit` | 4 | 3 | 75% |
| `retry` | 4 | 0 | 0% |

**Wniosek.** Odstaje grupa `limit` (75% odrzuceń). O wyniku decydują `sku` i `quantity`: dwa wiersze przekraczają dostępność
(O06: 6 szt. SKU-A, O07: 4 szt. SKU-B), a O08 ma nieznany produkt SKU-X. W grupie `standard` odrzucony jest tylko O04
(3 szt. SKU-B). Grupa `retry` ma 0%, bo awaria przejściowa to błąd techniczny, a nie decyzja: po ponowieniu zlecenia
przechodzą zwykłe reguły. Próbka ma tylko 4 zlecenia na grupę, więc odsetki opisują te dane, a nie ogólną tendencję.

**Sprawdzenie ręczne (O06).** SKU-A ma dostępność 5, zamówiono 6. 6 > 5, więc `REJECTED` / `OUT_OF_STOCK`, tak jak zwróciło API.

Dane: [`06-wyniki.csv`](06-wyniki.csv), przypadki kontrolne i logi `transient_once`: [`06-przypadki.txt`](06-przypadki.txt).
