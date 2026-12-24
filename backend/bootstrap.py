"""Creates the first admin account when the database has none."""
from . import config, security, services


def ensure_admin(db) -> None:
    if db.users.find_one({"role": "admin"}):
        return
    services.create_user(db, security.hash_password, config.ADMIN_NAME, config.ADMIN_EMAIL,
                         config.ADMIN_PASSWORD, "admin")
    print("Created admin account: %s / %s" % (config.ADMIN_EMAIL, config.ADMIN_PASSWORD))