import json
import os
import threading

DATA_DIR = os.getenv("DATA_DIR", "data")
_lock = threading.RLock()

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
    if filename not in DEFAULT_DATA:
        raise ValueError("Unknown database file")
    path = os.path.join(DATA_DIR, filename)
    with _lock:
        if not os.path.exists(path):
            return json.loads(json.dumps(DEFAULT_DATA[filename]))
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data
        except (json.JSONDecodeError, OSError):
            # Preserve the damaged file for manual recovery; do not silently overwrite it.
            raise RuntimeError(f"KhÃ´ng Äá»c ÄÆ°á»£c {filename}. HÃ£y kiá»m tra file JSON trÃªn GitHub.")

def save_data(filename, data):
    if filename not in DEFAULT_DATA:
        raise ValueError("Unknown database file")
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, filename)
    temp_path = path + ".tmp"
    with _lock:
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        os.replace(temp_path, path)
