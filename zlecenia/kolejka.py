"""Wysyłka zleceń do SQS. Komunikat zawiera tylko requestId, reszta danych jest w DynamoDB."""

import json
import os
from functools import lru_cache

import boto3
from botocore.config import Config


@lru_cache(maxsize=1)
def _sqs():
    # Krótkie limity, żeby API zdążyło odpowiedzieć 503 przed końcem czasu Lambdy
    return boto3.client(
        "sqs", config=Config(connect_timeout=1, read_timeout=2, retries={"total_max_attempts": 2})
    )


def wyslij(request_id):
    _sqs().send_message(
        QueueUrl=os.environ["KOLEJKA"], MessageBody=json.dumps({"requestId": request_id})
    )
