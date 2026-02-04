import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "smartwasteproject.settings")

try:
    import django
    django.setup()
except Exception as exc:
    print(f"ERROR: Django setup failed: {exc}")
    sys.exit(1)

from django.contrib.auth import get_user_model  # noqa: E402


def main() -> int:
    User = get_user_model()
    username = "sup_admin"
    password = "Superadmin"
    email = "admin@example.com"

    user, created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": email,
            "is_staff": True,
            "is_superuser": True,
        },
    )

    # Ensure superuser flags and password are set
    user.is_staff = True
    user.is_superuser = True
    user.set_password(password)
    user.save()

    print("SUPERUSER_CREATED" if created else "SUPERUSER_UPDATED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


