import pytest
from django.conf import settings
from django.test import Client


@pytest.fixture
def client(django_user_model):
    """A browser signed in with the household login, as nearly every page requires."""
    user = django_user_model.objects.create_user(
        settings.HOUSEHOLD_USERNAME, password="test-only-password-1234"
    )
    signed_in = Client()
    signed_in.force_login(user)
    return signed_in


@pytest.fixture
def anonymous_client():
    return Client()
