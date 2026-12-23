"""Stan zleceń w DynamoDB."""

import os
from functools import lru_cache

import boto3
from botocore.exceptions import ClientError


@lru_cache(maxsize=1)
def _tabela():
    return boto3.resource("dynamodb").Table(os.environ["TABELA"])


def utworz(zlecenie, status):
    """Zapisuje zlecenie tylko pod wolnym ID. Zwraca False, gdy ID już istnieje."""
    try:
        _tabela().put_item(
            Item={**zlecenie, "status": status},
            ConditionExpression="attribute_not_exists(requestId)",
        )
        return True
    except ClientError as blad:
        if blad.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def odczytaj(request_id):
    """Odczyt spójny, żeby GET zaraz po POST widział zapisany stan."""
    return _tabela().get_item(Key={"requestId": request_id}, ConsistentRead=True).get("Item")
