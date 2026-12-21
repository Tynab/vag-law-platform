"""Errors raised by the external services the platform depends on."""

from botocore.exceptions import BotoCoreError, ClientError
from openai import OpenAIError
from pinecone.exceptions import PineconeException


class ProviderNotConfiguredError(RuntimeError):
    """A required provider credential (OpenAI, Pinecone, ...) is missing."""


UPSTREAM_ERRORS: tuple[type[Exception], ...] = (
    BotoCoreError,
    ClientError,
    OpenAIError,
    PineconeException,
    ProviderNotConfiguredError,
)
