
import json
import os
import threading

DATA_DIR = "data"
lock = threading.RLock()

DEFAULT_DATA = {
    "prisoners.json": {},
    "punishments.json": {},
    "settings.json": {
        "guild_id": None,
        "prison_role_id": None,
        "warden_role_id": None,
        "prison_channel_id": None,
        "labor_channel_id": None,
        "appeal_channel_id": None
    }
}


def initialize_database():
    os.makedirs(DATA_DIR, exist_ok=True)

    for filename, default in DEFAULT_DATA.items():
        path = os.path.join(DATA_DIR, filename)

        if not os.path.exists(path):
            save_data(filename, default)


def load_data(filename):
    path = os.path.join(DATA_DIR, filename)

    with lock:
        if not os.path.exists(path):
            return DEFAULT_DATA[filename].copy()

        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)


def save_data(filename, data):
    path = os.path.join(DATA_DIR, filename)
    temp_path = path + ".tmp"

    with lock:
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4
            )

        os.replace(temp_path, path)
