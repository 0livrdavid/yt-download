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


def _ensure_playwright(root):
    venv = root / "venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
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


def _attempt(python, files, env, confirmed):
    """Uma sessão por lote. Preserve as confirmações mesmo se o navegador fechar."""
    command = [str(python), "-I", str(WORKER)]
    request = {"paths": list(map(str, files)), "interactive": sys.stdin.isatty()}
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          encoding="utf-8", env=env) as process:
        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.close()
        for line in process.stdout:
            event = json.loads(line)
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
        if process.wait():
            console.print("[yellow]O navegador interrompeu a importação.[/yellow]")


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
            if installed or not _confirm("Chrome indisponível. Instalar o Chromium exclusivo do yt-download?"):
                break
            subprocess.run([str(python), "-I", "-m", "playwright", "install", "chromium"],
                           env=env, check=True)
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
