"""Painéis de manutenção e integração do modo interativo."""
import sys
import time
from concurrent.futures import Future, wait
from threading import Thread

from rich.panel import Panel
from rich.text import Text
from yt_dlp.version import __version__ as engine_version

from . import __version__
from .config_manager import ConfigManager
from .engine import EngineManager, version_tuple
from .keyboard import KeyReader
from .moises import account_info
from .updater import GitHubUpdater
from .utils import NetworkUtils, SystemValidator


def _background(function, **kwargs):
    """Uma consulta pendente não deve segurar a saída do terminal."""
    future = Future()

    def run():
        try:
            future.set_result(function(**kwargs))
        except Exception as error:
            future.set_exception(error)

    Thread(target=run, daemon=True).start()
    return future


COMPONENTS = {"app": ("yt-download", __version__), "engine": ("yt-dlp", engine_version)}


class UpdateMonitor:
    def __init__(self):
        self.checks = {}
        self.installed = set()
        self.next_check = 0

    def start(self, force=False):
        if not force and time.monotonic() < self.next_check:
            return
        # Os próprios verificadores controlam a validade do cache em disco.
        self.next_check = time.monotonic() + 3600
        for key, manager in (("app", GitHubUpdater()), ("engine", EngineManager())):
            if key not in self.checks or self.checks[key].done():
                self.checks[key] = _background(manager.check_latest, force=force)

    def latest(self, key):
        check = self.checks.get(key)
        if check and check.done() and not check.exception():
            return check.result()

    def available(self, key):
        latest = self.latest(key)
        return (key not in self.installed and latest is not None and
                version_tuple(latest) > version_tuple(COMPONENTS[key][1]))

    @property
    def notice(self):
        messages = []
        if self.installed:
            messages.append("Reabra o yt-download para aplicar as atualizações.")
        pending = [f"{name} {self.latest(key)}" for key, (name, _) in COMPONENTS.items()
                   if self.available(key)]
        if pending:
            messages.append("Atualização disponível · " + " · ".join(pending) + " · /system")
        return " ".join(messages)


def _account_check(cli):
    # Esc pode devolver o controle enquanto o Chrome ainda está consultando o perfil.
    if cli.account_check is None or cli.account_check.done():
        cli.account_check = _background(account_info)
    return cli.account_check


def _ready(console, title, checks):
    if not sys.stdin.isatty():
        wait(checks)
        return True
    console.clear()
    console.print(Panel("Verificando…  [dim]Esc volta[/dim]", title=title, border_style="cyan"))
    with KeyReader() as reader:
        while not all(check.done() for check in checks):
            if reader.read_key(0.1) == "esc":
                return False
    return True


def _menu(console, title, rows, actions, selected=0):
    def draw():
        text = Text()
        for label, value in rows:
            text.append(f"{label:<16}", style="bold")
            text.append(str(value) + "\n")
        if sys.stdin.isatty():
            text.append("\n")
            for index, (_, label) in enumerate(actions):
                active = index == selected
                text.append(("❯ " if active else "  ") + label + "\n",
                            style="bold cyan" if active else "white")
            text.append("\n↑/↓ navega • Enter seleciona • Esc volta", style="dim")
            console.clear()
        console.print(Panel(text, title=title, border_style="cyan"))

    if not sys.stdin.isatty():
        draw()
        return None
    with KeyReader() as reader:
        while True:
            draw()
            key = reader.read_key()
            if key == "esc":
                return None
            if key == "enter":
                return actions[selected][0]
            if key in ("up", "down"):
                selected = (selected + (1 if key == "down" else -1)) % len(actions)


def _confirm(console, title, rows):
    return _menu(console, title, rows, [(False, "Cancelar"), (True, "Confirmar")])


def _account_rows(info):
    if info["connected"]:
        status = "Conectado" + (f" · {info['name']}" if info["name"] else "")
    elif info["connected"] is False:
        status = "Desconectado"
    elif not info["version"] and not info["detail"]:
        status = "Não configurado"
    else:
        status = "Não verificado"
    rows = [("Moises Play", status), ("Playwright", info["version"] or "Não instalado")]
    if info["detail"]:
        rows.append(("Aviso", info["detail"]))
    return rows


def _system_options(updates, diagnostics):
    rows, actions = [], []
    for key, (name, current) in COMPONENTS.items():
        latest = updates.latest(key)
        if key in updates.installed:
            status = "Reinicie o aplicativo"
        elif updates.available(key):
            status = f"→ {latest} disponível"
            actions.append((key, "Atualizar " + ("yt-download" if key == "app" else "motor (yt-dlp e EJS)")))
        elif not latest:
            status = "Consulta indisponível"
        elif version_tuple(current) > version_tuple(latest):
            status = "Versão local mais recente"
        else:
            status = "Atualizado"
        rows.append((name, f"{current}  ·  {status}"))
    if not diagnostics["ejs_version"] and not updates.available("engine") and "engine" not in updates.installed:
        actions.append(("engine", "Reparar motor (yt-dlp e EJS)"))
    if len(actions) == 2:
        actions.insert(0, ("all", "Atualizar tudo"))
    runtime = {"node": "Node.js", "deno": "Deno"}.get(diagnostics["runtime"])
    rows.append(("EJS", diagnostics["ejs_version"] or "Ausente ou incompatível"))
    rows.append(("JavaScript", f"{runtime} {diagnostics['runtime_version']}" if runtime
                 else "Instale Node.js 22+ ou Deno 2.3+"))
    actions.extend([("refresh", "Verificar novamente"), (None, "Voltar")])
    return rows, actions


def _install(cli, updates, choice):
    targets = list(COMPONENTS) if choice == "all" else [choice]
    names = {"app": "yt-download (GitHub)", "engine": "yt-dlp e EJS (PyPI)"}
    if not _confirm(cli.console, "Confirmar instalação", [
            ("Pacotes", ", ".join(names[key] for key in targets)), ("Python", sys.executable)]):
        return
    installers = {"app": GitHubUpdater().install_latest_from_git, "engine": EngineManager().install}
    for key in targets:
        if installers[key]():
            updates.installed.add(key)
    cli.wait_for_return()


def show_system(cli):
    title = "Sistema e atualizações"
    if cli.updates is None:
        cli.updates = UpdateMonitor()
    updates = cli.updates
    force = False
    while True:
        updates.start(force=force)
        account = _account_check(cli)
        engine = _background(EngineManager().diagnostics, check_updates=False)
        ffmpeg = _background(SystemValidator.check_ffmpeg)
        youtube = _background(NetworkUtils.test_connection)
        if not _ready(cli.console, title, [account, engine, ffmpeg, youtube, *updates.checks.values()]):
            return
        while True:
            rows, actions = _system_options(updates, engine.result())
            rows.append(("FFmpeg", ffmpeg.result().get("version") or "Indisponível"))
            rows.append(("YouTube", "Online" if youtube.result() else "Indisponível"))
            rows.extend(_account_rows(account.result()))
            choice = _menu(cli.console, title, rows, actions)
            if not choice:
                return
            if choice == "refresh":
                force = True
                break
            _install(cli, updates, choice)


def show_moises(cli, config):
    title = "Moises Play"
    modes = ConfigManager.MOISES_MODES
    while True:
        check = _account_check(cli)
        if not _ready(cli.console, title, [check]):
            return
        info = check.result()
        while True:
            mode = config.get("moises_play", "ask")
            rows = _account_rows(info) + [("Importação", modes.get(mode, modes["ask"]))]
            actions = [("mode", "Alterar preferência de importação")]
            if info["connected"]:
                actions.extend([("switch", "Trocar de conta"), ("disconnect", "Desconectar")])
            else:
                actions.append(("connect", "Conectar ao Moises Play"))
            actions.extend([("refresh", "Verificar conexão"), (None, "Voltar")])
            choice = _menu(cli.console, title, rows, actions)
            if not choice:
                return
            if choice == "refresh":
                break
            if choice == "mode":
                new_mode = _menu(cli.console, "Importar músicas e playlists", rows,
                                 list(modes.items()), list(modes).index(mode) if mode in modes else 0)
                if new_mode:
                    config.set("moises_play", new_mode)
                continue
            if choice in ("switch", "disconnect"):
                prompt = "Sair e entrar com outra conta?" if choice == "switch" else "Sair do Moises Play?"
                if not _confirm(cli.console, prompt, rows + [("Sessão", "Apenas no perfil do yt-download")]):
                    continue
            info = account_info(choice)
