import json
import os


DEFAULT_CONFIG = {
    "server": {"host": "127.0.0.1", "port": 5000, "max_clients": 50},
    "database": {"path": "server/messaging.db"},
    "files": {"upload_dir": "server/uploads", "max_file_size_mb": 10},
    "logging": {"level": "INFO", "file": "server/server.log"},
}


class ConfigError(Exception):
    pass


def load_config(path: str = "config.json") -> dict:
    if not os.path.exists(path):
        raise ConfigError(f"Config file not found: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            user_config = json.load(f)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in {path}: {exc}") from exc

    return _merge(DEFAULT_CONFIG, user_config)


def _merge(defaults: dict, overrides: dict) -> dict:
    result = {}
    for key, default_value in defaults.items():
        if key in overrides:
            if isinstance(default_value, dict) and isinstance(overrides[key], dict):
                result[key] = _merge(default_value, overrides[key])
            else:
                result[key] = overrides[key]
        else:
            result[key] = default_value
    return result


def get(config: dict, section: str, key: str):
    try:
        return config[section][key]
    except KeyError as exc:
        raise ConfigError(f"Missing config key: {section}.{key}") from exc


 
# What ?
# I created this file in order to load settings from
# config.json and merge it over built in  defaults . All other modules 
# use this file for its settings instead of hard-coding values.

# Why ?
# I stored my settings externally in order to be able to change
# host, port, database file path and file size limit without modifying
# any python script. I defined default settings in case config.json 
# will be absent or incomplete.

# Methods ?
# load_config - loads config.json and merges with DEFAULTS
# get         - gets  one value by section and key