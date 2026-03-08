"""Shared Bedrock runtime client.

All AI modules should import from here instead of creating their own
boto3 clients.  This avoids duplicate TCP connection pools and reduces
cold-start latency.
"""

import boto3

from backend.config import config

_client = None


def get_bedrock_client():
    """Return the singleton bedrock-runtime client."""
    global _client
    if _client is None:
        _client = boto3.client(
            "bedrock-runtime",
            region_name=config.aws.region,
        )
    return _client
