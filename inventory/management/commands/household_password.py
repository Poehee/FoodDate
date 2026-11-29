"""Set the shared household password, creating the household login if needed.

docker compose exec web python manage.py household_password
"""

from getpass import getpass

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Set the password everyone in the household signs in with."

    def handle(self, *args, **options):
        password = getpass("New household password: ")
        if password != getpass("Same password again: "):
            raise CommandError("The passwords don't match. Nothing was changed.")
        User = get_user_model()
        user = User.objects.filter(username=settings.HOUSEHOLD_USERNAME).first()
        candidate = user or User(username=settings.HOUSEHOLD_USERNAME)
        try:
            password_validation.validate_password(password, candidate)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        candidate.set_password(password)
        candidate.save()
        # Changing the password signs out every phone that was signed in
        self.stdout.write(
            self.style.SUCCESS("Household password set. Sign in again on each phone.")
        )
