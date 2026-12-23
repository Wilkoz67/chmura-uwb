"""Pakuje kod funkcji Lambda (katalog zlecenia/) do build/zlecenia.zip."""

import pathlib
import zipfile

pathlib.Path("build").mkdir(exist_ok=True)
with zipfile.ZipFile("build/zlecenia.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for plik in sorted(pathlib.Path("zlecenia").glob("*.py")):
        z.write(plik, plik.as_posix())
