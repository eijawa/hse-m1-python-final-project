import os
from pathlib import Path

from dynaconf import Dynaconf, Validator

_ENVVAR_PREFIX = "SERVER"

# Путь к корню проекта
SRC = Path(__file__).parent.parent


def _get_settings_files() -> list[str]:
    environment = os.getenv(f"{_ENVVAR_PREFIX}_RUNARGS__ENVIRONMENT", "development")

    settings_dirpath = SRC.parent / "deployment"
    filepaths = [settings_dirpath / "common.yaml"]

    overrides_filepath = settings_dirpath / environment / "overrides.yaml"
    if overrides_filepath.exists():
        filepaths.append(overrides_filepath)

    return list(map(str, filepaths))


settings = Dynaconf(
    settings_files=_get_settings_files(),
    envvar_prefix="SERVER",
    load_dotenv=True,
    merge_enabled=True,
    lowercase_read=True,
    validators=[
        Validator(
            "app.auth.jwt.secret_key", must_exist=True, is_type_of=str, len_min=32
        ),
    ],
)
