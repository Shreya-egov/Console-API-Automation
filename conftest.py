"""Shared pytest fixtures.

The auth token is fetched once per test session instead of once per test
method, cutting ~one login round-trip per test down to a single call.
"""
import pytest

from utils.api_client import APIClient
from utils.auth import get_auth_token


@pytest.fixture(scope="session")
def auth_token():
    """A single OAuth token reused across the whole test session."""
    return get_auth_token()


@pytest.fixture
def api_client(auth_token):
    """An APIClient bound to the session token."""
    return APIClient(token=auth_token)
