import json
import os
import uuid
from dataclasses import dataclass, field, asdict

import keyring
from keyring.errors import KeyringError

KEYRING_SERVICE = "sdbm"


@dataclass
class ConnectionProfile:
    name: str
    host: str
    user: str
    database: str
    port: int = 3306
    save_password: bool = True
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def describe(self):
        return f"{self.user}@{self.host}:{self.port}/{self.database}"


class ConnectionStore:
    """Saved connection profiles, kept in a JSON file.

    Passwords are never written to the file; they live in the OS keyring
    under the profile's id.
    """

    def __init__(self, path):
        self.path = path
        self.profiles = []

    def load(self):
        """Read the profiles. A corrupt file is moved aside and ValueError is raised."""
        self.profiles = []
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.profiles = [ConnectionProfile(**profile) for profile in data["connections"]]
        except (ValueError, TypeError, KeyError) as err:
            backup = self.path + ".bak"
            os.replace(self.path, backup)
            raise ValueError(f"Could not read saved connections ({err}). The file was moved to {backup}.") from err

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        data = {"connections": [asdict(profile) for profile in self.profiles]}
        # Write to a temporary file first so a crash can't leave a half-written file
        temp_path = self.path + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(temp_path, self.path)

    def get(self, profile_id):
        return next((profile for profile in self.profiles if profile.id == profile_id), None)

    def add(self, profile):
        self.profiles.append(profile)
        self.save()

    def update(self):
        """Persist changes made to profiles in place."""
        self.save()

    def remove(self, profile):
        self.forget_password(profile)
        self.profiles.remove(profile)
        self.save()

    def get_password(self, profile):
        """The saved password, or None if none is saved or the keyring is unavailable."""
        if not profile.save_password:
            return None
        try:
            return keyring.get_password(KEYRING_SERVICE, profile.id)
        except KeyringError:
            return None

    def set_password(self, profile, password):
        """Save the password in the keyring. Raises KeyringError if the keyring is unavailable."""
        keyring.set_password(KEYRING_SERVICE, profile.id, password)

    def forget_password(self, profile):
        try:
            keyring.delete_password(KEYRING_SERVICE, profile.id)
        except KeyringError:
            pass  # Nothing saved, or no keyring to remove it from
