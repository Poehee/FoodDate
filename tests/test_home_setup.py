"""Signing in, production settings and the files that run FoodDate at home."""

import json
import os
import secrets
import struct
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.urls import reverse
from pytest_django.asserts import assertContains, assertRedirects

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "inventory" / "static" / "inventory"
PASSWORD = "correct horse battery staple"

pytestmark = pytest.mark.django_db


@pytest.fixture
def household(django_user_model):
    return django_user_model.objects.create_user(settings.HOUSEHOLD_USERNAME, password=PASSWORD)


class TestLoginRequired:
    @pytest.mark.parametrize(
        "url",
        [
            "/",
            "/freezers/",
            "/freezers/new/",
            "/freezers/1/",
            "/freezers/1/edit/",
            "/food/new/",
            "/food/1/",
            "/settings/",
        ],
    )
    def test_every_page_asks_to_sign_in(self, anonymous_client, url):
        assertRedirects(
            anonymous_client.get(url),
            f"{reverse('inventory:login')}?next={url}",
            fetch_redirect_response=False,
        )

    def test_changes_are_refused_without_signing_in(self, anonymous_client):
        response = anonymous_client.post("/food/1/take/", {"portions": 1})
        assert response.status_code == 302
        assert response.url.startswith(reverse("inventory:login"))

    def test_health_check_works_without_signing_in(self, anonymous_client):
        assert anonymous_client.get(reverse("inventory:health")).json() == {"status": "ok"}


class TestSignIn:
    url = reverse("inventory:login")

    def test_right_password_signs_in_and_returns_to_the_page(self, anonymous_client, household):
        response = anonymous_client.post(self.url, {"password": PASSWORD, "next": "/settings/"})
        assertRedirects(response, "/settings/", fetch_redirect_response=False)
        assert anonymous_client.get("/settings/").status_code == 200

    def test_wrong_password_is_refused(self, anonymous_client, household):
        response = anonymous_client.post(self.url, {"password": "guess"})
        assertContains(response, "not the household password.")
        assert anonymous_client.get("/").status_code == 302

    def test_next_cannot_send_you_to_another_site(self, anonymous_client, household):
        response = anonymous_client.post(
            self.url, {"password": PASSWORD, "next": "https://example.com/"}
        )
        assert "example.com" not in response.url

    def test_signed_in_for_a_year(self, anonymous_client, household):
        anonymous_client.post(self.url, {"password": PASSWORD})
        assert anonymous_client.session.get_expiry_age() == 365 * 24 * 60 * 60

    def test_sign_out_needs_a_form_post(self, client):
        assert client.get(reverse("inventory:logout")).status_code == 405
        client.post(reverse("inventory:logout"))
        assert client.get("/").status_code == 302

    def test_login_page_hides_the_menu(self, anonymous_client):
        page = anonymous_client.get(self.url).content.decode()
        assert 'aria-label="Main"' not in page
        assert 'type="password"' in page


class TestHouseholdPasswordCommand:
    def run(self, monkeypatch, first, second=None):
        answers = iter([first, second if second is not None else first])
        monkeypatch.setattr(
            "inventory.management.commands.household_password.getpass", lambda _: next(answers)
        )
        call_command("household_password")

    def test_creates_and_then_changes_the_login(self, monkeypatch):
        self.run(monkeypatch, PASSWORD)
        user = get_user_model().objects.get(username=settings.HOUSEHOLD_USERNAME)
        assert user.check_password(PASSWORD)
        self.run(monkeypatch, "a different long passphrase")
        user.refresh_from_db()
        assert user.check_password("a different long passphrase")

    def test_mismatch_changes_nothing(self, monkeypatch):
        with pytest.raises(CommandError, match="don't match"):
            self.run(monkeypatch, PASSWORD, "something else")
        assert not get_user_model().objects.exists()

    def test_weak_password_is_refused(self, monkeypatch):
        with pytest.raises(CommandError):
            self.run(monkeypatch, "password")


class TestProductionSettings:
    def test_deploy_check_passes(self):
        env = {
            **os.environ,
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
            "DJANGO_PRODUCTION": "true",
            "DJANGO_DEBUG": "false",
            "DJANGO_ALLOWED_HOSTS": "fooddate.example.ts.net",
            "POSTGRES_PASSWORD": os.environ.get("POSTGRES_PASSWORD", "unused"),
        }
        result = subprocess.run(
            [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


class TestHomeScreen:
    def test_manifest_and_icons(self):
        manifest = json.loads((STATIC / "manifest.webmanifest").read_text())
        assert manifest["display"] == "standalone"
        for icon in manifest["icons"]:
            path = STATIC / icon["src"]
            assert path.exists(), icon["src"]
            if icon["type"] == "image/png":
                width, height = png_size(path)
                assert f"{width}x{height}" == icon["sizes"]
        assert any(icon["purpose"] == "maskable" for icon in manifest["icons"])
        assert png_size(STATIC / "apple-touch-icon.png") == (180, 180)

    def test_pages_link_the_manifest(self, client):
        assertContains(client.get("/"), "manifest.webmanifest")


class TestTailscaleServe:
    def test_proxies_to_the_app_on_localhost_and_never_to_the_internet(self):
        config = json.loads((ROOT / "deploy" / "tailscale" / "serve.json").read_text())
        site = "${TS_CERT_DOMAIN}:443"
        assert config["TCP"] == {"443": {"HTTPS": True}}
        assert config["Web"][site]["Handlers"]["/"]["Proxy"] == "http://127.0.0.1:8000"
        assert config["AllowFunnel"] == {site: False}  # Funnel would make it public
