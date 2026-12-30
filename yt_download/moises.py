"""Opções do terminal e ambiente opcional para o Moises Play."""

import json
import os
import subprocess
import sys
from pathlib import Path

from rich.console import Console
from rich.prompt import Confirm

from .config import get_config_dir

console = Console()
PLAY = "https://studio.moises.ai/play"
WORKER = Path(__file__).with_name("moises_browser.py")


def _confirm(question):
    return sys.stdin.isatty() and Confirm.ask(question, default=False)


def _python(root):
    return root / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _ensure_playwright(root):
    venv = root / "venv"
    python = _python(root)
    check = [str(python), "-I", "-c", "from playwright.sync_api import sync_playwright"]
    if python.is_file() and (venv / "pyvenv.cfg").is_file():
        if subprocess.run(check, stderr=subprocess.DEVNULL).returncode == 0:
            return python

    console.print(f"O Moises Play precisa do Playwright em um ambiente exclusivo em {venv}.", markup=False)
    if not _confirm("Instalar o Playwright agora?"):
        return None

    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    console.print("Preparando o ambiente do Moises Play…")
    subprocess.run([sys.executable, "-I", "-m", "venv", str(venv)], check=True)
    subprocess.run([str(python), "-I", "-m", "pip", "--isolated", "--require-virtualenv", "install",
                    "--disable-pip-version-check", "playwright>=1.55,<2"], check=True)
    subprocess.run(check, check=True)
    return python


def _audio_files(result):
    entries = result["results"] if result["type"] == "playlist" else [result]
    files = []
    for entry in entries:
        if entry.get("status") != "success" or not entry.get("file_path"):
            continue
        path = Path(entry["file_path"])
        if (path.suffix.lower() in {".mp3", ".wav", ".m4a", ".ogg"}
                and not path.is_symlink() and path.is_file() and path.stat().st_size):
            files.append(path)
    return list(dict.fromkeys(files))


def _events(python, env, request):
    command = [str(python), "-I", str(WORKER)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          encoding="utf-8", env=env) as process:
        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.close()
        for line in process.stdout:
            yield json.loads(line)
        if process.wait():
            raise OSError("O navegador interrompeu a operação.")


def _install_chromium(python, env):
    if not _confirm("Chrome indisponível. Instalar o Chromium exclusivo do yt-download?"):
        return False
    subprocess.run([str(python), "-I", "-m", "playwright", "install", "chromium"],
                   env=env, check=True)
    return True


def account_info(action="status"):
    """Consultar a conexão nunca instala o Playwright nem abre a janela de login."""
    root = get_config_dir() / "moises"
    info = {"version": None, "connected": None, "name": "", "detail": ""}
    try:
        python = _ensure_playwright(root) if action == "connect" else _python(root)
        if not python or not python.is_file() or not (root / "venv/pyvenv.cfg").is_file():
            return info
        version = subprocess.run([str(python), "-I", "-c",
                                  "from importlib.metadata import version; print(version('playwright'))"],
                                 capture_output=True, text=True, timeout=5)
        if version.returncode:
            info["detail"] = "Playwright indisponível. Escolha Conectar para preparar o ambiente."
            return info
        info["version"] = version.stdout.strip()
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(root / "browsers"))
        for attempt in range(2):
            missing = False
            for event in _events(python, env, {"action": action}):
                if event["type"] == "message":
                    info["detail"] = event["text"]
                    if action != "status":
                        console.print(event["text"], markup=False)
                elif event["type"] == "account":
                    info.update(connected=event["connected"], name=event.get("name", ""), detail="")
                elif event["type"] == "browser_missing":
                    missing = True
                    info["detail"] = "Navegador indisponível."
            if not missing or attempt or action != "connect" or not _install_chromium(python, env):
                break
    except (OSError, subprocess.SubprocessError, ValueError):
        info["detail"] = "Não foi possível acessar o ambiente do Moises Play."
    return info


def _attempt(python, files, env, confirmed):
    """Uma sessão por lote. Preserve as confirmações mesmo se o navegador fechar."""
    request = {"paths": list(map(str, files)), "interactive": sys.stdin.isatty()}
    for event in _events(python, env, request):
        if event["type"] == "browser_missing":
            return "browser_missing"
        if event["type"] == "message":
            console.print(event["text"], markup=False)
            continue
        i = event["index"]
        path = files[i]
        if event["type"] == "done":
            confirmed[path] = event["url"]
            console.print(f"✓ {path.name}", style="green", markup=False)
        elif event["type"] == "start":
            console.print(f"  {i + 1}/{len(files)} · {path.name}", markup=False)
        else:
            console.print(f"⚠ {path.name} — {event['text']}", style="yellow", markup=False)


def _import_files(files):
    root = get_config_dir() / "moises"
    python = _ensure_playwright(root)
    if not python:
        return False
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(root / "browsers"))
    confirmed = {}
    pending = files
    installed = False
    while pending:
        console.print("\n[cyan]🎧 Conectando ao Moises Play…[/cyan]")
        status = _attempt(python, pending, env, confirmed)
        if status == "browser_missing":
            if installed or not _install_chromium(python, env):
                break
            installed = True
            continue
        pending = [path for path in files if path not in confirmed]
        if pending:
            console.print(f"[yellow]{len(pending)} de {len(files)} sem confirmação. "
                          "Confira a biblioteca antes de repetir para evitar duplicatas.[/yellow]")
            if not _confirm("Tentar novamente apenas as pendentes?"):
                break

    console.print(f"Moises Play · Importações confirmadas: {len(confirmed)}/{len(files)}")
    target = confirmed.get(files[0], PLAY) if len(files) == 1 else PLAY
    console.print(f"[link={target}]{target}[/link]")
    return len(confirmed) == len(files)


def offer_import(cli, config, result):
    """Falhas do Moises nunca invalidam o download já concluído."""
    mode = config.get("moises_play", "ask")
    if mode == "off" or (mode != "always" and not sys.stdin.isatty()):
        return
    try:
        files = _audio_files(result)
        if not files:
            return
        choice = "always" if mode == "always" else cli.get_moises_choice(len(files))
        if choice == "off":
            config.set("moises_play", "off")
            console.print("Importação desativada. Para reativar, acesse /config → Moises Play → Perguntar.")
            return
        if choice not in ("once", "always"):
            return
        if _import_files(files) and choice == "always" and mode != "always":
            config.set("moises_play", "always")
            console.print("Importação automática ativada para músicas e playlists. Altere em /config.")
    except (KeyboardInterrupt, EOFError):
        console.print("[yellow]Importação cancelada. Downloads preservados.[/yellow]")
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        console.print(f"Moises Play indisponível. Downloads preservados. {error}", style="yellow", markup=False)
