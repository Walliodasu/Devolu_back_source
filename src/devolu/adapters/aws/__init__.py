"""Adaptateurs AWS : état de conversation (DynamoDB) et secrets (Secrets Manager) — ADR-016.

Aucune clé AWS n'est lue ni stockée ici : boto3 prend celles du rôle IAM attaché à la fonction
Lambda, renouvelées par AWS. En local, il prend celles de `aws login`.
"""
