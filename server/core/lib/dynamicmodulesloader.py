import importlib
import os
from collections.abc import Iterable
from pathlib import Path

BLACKLIST = {"__init__.py"}


class DynamicLoader:
    """Класс для динамической загрузки всех подмодулей модуля.

    Грубый аналог: `from . import *`
    """

    @classmethod
    def load(cls, file_path: str, package: str, blacklist: Iterable[str] = BLACKLIST) -> None:
        PWD_DIRPATH = Path(file_path).parent

        for mf in os.listdir(PWD_DIRPATH):
            if mf in blacklist:
                continue

            importlib.import_module(f".{Path(mf).stem}", package)
