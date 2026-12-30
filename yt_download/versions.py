"""Consulta de versões compartilhada pelo diagnóstico e pela tela inicial."""
import json
import re
import time
from threading import Lock

from .config import get_config_dir

_version = re.compile(r"[0-9]{1,8}\.[0-9]{1,8}\.[0-9]{1,8}")
_locks = {"app": Lock(), "engine": Lock()}


def cached_version(component, fetch, *, force=False, path=None):
    """Cache de 24 horas por componente. Repete consultas sem resposta após uma hora."""
    path = path or get_config_dir() / f"{component}_update.json"
    with _locks[component]:
        now = time.time()
        if not force:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                latest = data["latest"]
                if (latest is None or _version.fullmatch(latest)) and (
                    0 <= now - data["checked_at"] < (86400 if latest else 3600)
                ):
                    return latest
            except (OSError, ValueError, KeyError, TypeError):
                pass
        latest = fetch()
        if not isinstance(latest, str) or not _version.fullmatch(latest):
            latest = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"checked_at": now, "latest": latest}), encoding="utf-8")
        except OSError:
            pass
        return latest
