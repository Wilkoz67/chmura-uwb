# Lab 7 – testy i wdrożenie z GitHub Actions

| Przebieg | Wynik |
| --- | --- |
| [Pull request #2](https://github.com/Wilkoz67/chmura-uwb/actions/runs/51455861144) z celowo błędną granicą limitu | 3 testy nieudane, wdrożenie pominięte, PR zamknięty bez scalania |
| [Pull request #1](https://github.com/Wilkoz67/chmura-uwb/actions/runs/51455859333) | testy udane, wdrożenie pominięte (to nie `main`) |
| [`main`, commit c669516](https://github.com/Wilkoz67/chmura-uwb/actions/runs/51456027740) | testy, aktualizacja Lambdy API i publikacja obrazu udane |
| [`main`, commit ace7920](https://github.com/Wilkoz67/chmura-uwb/actions/runs/51456369203) | testy, aktualizacja Lambdy API i publikacja obrazu udane |

Obrazy w prywatnym ECR `mj-zamowienia-reguly` (tag to 12 pierwszych znaków SHA commita):

| Wersja | Tag | Digest |
| --- | --- | --- |
| 1.3.0 | `c6695165b7a7` | `sha256:560f8050acc92a823869f11ed2e7fe27976ad2ed10fd5c4ef6932bec8ec0812b` |
| 1.4.0 | `ace792001f7b` | `sha256:66763d5f2e4da464d860658293b212c211655605754761c016f7741a3f8d6c0e` |

Odczyty tego samego zlecenia przed wdrożeniem i po nim (`apiVersion` 1.2.0 → 1.3.0 → 1.4.0, wynik bez zmian):
[`07-odczyty.txt`](07-odczyty.txt).
