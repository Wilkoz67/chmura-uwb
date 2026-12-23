"""Wspólny format logów: jeden wpis JSON na etap."""

import json


def log(request_id, etap, wynik):
    print(json.dumps({"requestId": request_id, "etap": etap, "wynik": wynik}, ensure_ascii=False))
