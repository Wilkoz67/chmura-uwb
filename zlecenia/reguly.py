"""Decyzja biznesowa dla zamówienia. Czysta funkcja: bez AWS, sieci i stanu."""

# Stała migawka dostępności: każde zlecenie jest liczone względem tych samych wartości
DOSTEPNOSC = {"SKU-A": 5, "SKU-B": 2}


def zdecyduj(payload):
    dostepne = DOSTEPNOSC.get(payload["sku"])
    if dostepne is None:
        return {"decision": "REJECTED", "reason": "UNKNOWN_SKU"}
    if payload["quantity"] >= dostepne:
        return {"decision": "REJECTED", "reason": "OUT_OF_STOCK"}
    return {"decision": "APPROVED", "reason": "IN_STOCK"}
