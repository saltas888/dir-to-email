"""Configuration management - load/save settings to config.json."""

import json
import os

DEFAULT_CONFIG = {
    "root_directory": "",
    "smtp_host": "",
    "smtp_port": 587,
    "smtp_username": "",
    "smtp_password": "",
    "sender_email": "",
    "use_tls": True,
    "send_day": 1,
    "email_subject": "Monthly documents - {client_name}",
    "email_body": "Hello,\n\nPlease find attached the documents for this month.\n\nBest regards",
}


def get_config_path(root_directory=None):
    """Config is stored next to the executable or in the root directory."""
    if root_directory and os.path.isdir(root_directory):
        return os.path.join(root_directory, "config.json")
    # Fallback: next to the script/exe
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def load_config():
    """Load config, trying multiple locations."""
    # First try the fallback location (next to exe)
    fallback_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config.json"
    )
    config = DEFAULT_CONFIG.copy()

    for path in [fallback_path]:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                config.update(saved)
                break
            except (json.JSONDecodeError, IOError):
                pass

    # Also try loading from root_directory if set
    if config["root_directory"]:
        root_path = get_config_path(config["root_directory"])
        if os.path.exists(root_path) and root_path != fallback_path:
            try:
                with open(root_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                config.update(saved)
            except (json.JSONDecodeError, IOError):
                pass

    return config


def save_config(config):
    """Save config to the root directory and fallback location."""
    # Always save next to exe
    fallback_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config.json"
    )
    _write_config(fallback_path, config)

    # Also save in root directory if set
    if config.get("root_directory") and os.path.isdir(config["root_directory"]):
        root_path = get_config_path(config["root_directory"])
        if root_path != fallback_path:
            _write_config(root_path, config)


def _write_config(path, config):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except IOError as e:
        raise IOError(f"Could not save config to {path}: {e}")
