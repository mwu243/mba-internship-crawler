import os
import re
import yaml


_ENV_PATTERN = re.compile(r"\$\{(\w+)\}")


def _resolve_env_vars(obj):
    if isinstance(obj, str):
        def replacer(match):
            return os.environ.get(match.group(1), match.group(0))
        return _ENV_PATTERN.sub(replacer, obj)
    if isinstance(obj, dict):
        return {k: _resolve_env_vars(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_resolve_env_vars(v) for v in obj]
    return obj


def load_config(path: str = "config.yaml") -> dict:
    with open(path) as f:
        raw = yaml.safe_load(f)
    return _resolve_env_vars(raw)
