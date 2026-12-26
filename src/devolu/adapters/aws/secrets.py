"""Lecture d'un secret AWS Secrets Manager (ADR-016).

Le secret est un objet JSON dont les clés sont les noms de champs de `Settings`, par exemple
`{"neo4j_password": "…"}`. Lambda ne reçoit que l'identifiant du secret, jamais sa valeur : elle
n'apparaît donc ni dans la console Lambda, ni dans le gabarit CloudFormation, ni dans la CI.
"""

from __future__ import annotations

import json


def lire_secret(identifiant: str) -> dict[str, str]:
    import boto3

    reponse = boto3.client("secretsmanager").get_secret_value(SecretId=identifiant)
    contenu = json.loads(reponse["SecretString"])
    if not isinstance(contenu, dict):
        # Jamais le contenu dans le message : il finirait dans les journaux.
        raise ValueError("le secret doit être un objet JSON {champ de Settings: valeur}")
    return contenu
