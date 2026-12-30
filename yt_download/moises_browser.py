"""Executado pelo Python isolado do Moises. Uma sessão do Play por lote."""

import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error, TimeoutError, expect, sync_playwright

PLAY = "https://studio.moises.ai/play"
ADD = re.compile(r"^(?:Plus )?(?:Adicionar|Add|Novo|New)$", re.I)
LOGIN = re.compile(r"entrar com|fazer login|log in|sign in|continue with|continuar com", re.I)
TRACK = re.compile(re.escape(PLAY) + r"/[a-f0-9-]{36}/?(?:[?#].*)?$")


def emit(kind, **data):
    print(json.dumps({"type": kind, **data}), flush=True)


def message(text):
    emit("message", text=text)


def profile_dir(create=True):
    profile = Path.home() / ".yt-download/moises/Chrome"
    if sys.platform == "darwin":
        legacy = Path.home() / "Library/Application Support/Moises Play POC/Chrome"
        if not profile.exists() and legacy.is_dir():
            profile = legacy
    if not create and not profile.exists():
        return None
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    if profile.is_symlink() or (os.name != "nt" and profile.stat().st_mode & 0o077):
        raise PermissionError("Perfil sem isolamento")
    return profile


def launch(browser, profile, headless=True):
    options = dict(headless=headless, accept_downloads=False, chromium_sandbox=True,
                   ignore_default_args=["--use-mock-keychain", "--password-store=basic"])
    try:
        return browser.launch_persistent_context(profile, channel="chrome", **options)
    except Error as error:
        if "distribution 'chrome' is not found" not in str(error):
            raise
    if not Path(browser.executable_path).is_file():
        emit("browser_missing")
        return None
    return browser.launch_persistent_context(profile, channel="chromium", **options)


def on_library(page):
    url = urlsplit(page.url)
    return url.scheme == "https" and url.netloc == "studio.moises.ai" and url.path.rstrip("/") == "/play"


def library(page, timeout=45000):
    page.goto(PLAY, wait_until="domcontentloaded", timeout=timeout)
    add = page.get_by_role("button", name=ADD).first
    login = page.get_by_text(LOGIN).first
    add.or_(login).first.wait_for(timeout=min(timeout, 30000))
    if not add.is_visible() and login.is_visible():
        return False
    if not on_library(page):
        raise Error("Biblioteca não localizada")
    return True


def login(browser, profile):
    message("Entre no Moises na janela do navegador. Para cancelar, feche a janela.")
    context = launch(browser, profile, headless=False)
    try:
        page = context.pages[0]
        page.goto(PLAY, wait_until="domcontentloaded", timeout=45000)
        # O login também pode redirecionar para a página inicial.
        page.get_by_role("button", name=ADD).or_(
            page.get_by_role("button", name=re.compile(r"^(Moises Play Icon )?Play$"))
        ).first.wait_for(timeout=300000)
    finally:
        context.close()


def account_button(page):
    return page.get_by_role("button", name=re.compile(r"(More options|Mais opções)$", re.I)).and_(
        page.locator('[aria-haspopup="menu"]')
    )


def sign_out(page):
    """Usa a ação do próprio Play somente depois da confirmação no terminal."""
    account_button(page).click()
    label = re.compile(r"^(Sair|Log out|Sign out|Logout)$", re.I)
    page.get_by_role("menuitem", name=label).click()
    confirm = page.get_by_role("dialog").get_by_role("button", name=label)
    prompt = page.get_by_text(LOGIN).first
    confirm.or_(prompt).first.wait_for()
    if confirm.is_visible():
        confirm.click()
    prompt.wait_for()


def account(browser, action):
    profile = profile_dir(create=action == "connect")
    if not profile:
        emit("account", connected=False)
        return
    context = launch(browser, profile)
    if not context:
        return
    try:
        page = context.pages[0]
        page.set_default_timeout(15000)
        connected = library(page, timeout=8000 if action == "status" else 45000)
        if connected and action in ("switch", "disconnect"):
            sign_out(page)
            connected = library(page)
            if connected:
                message("O Play ainda está conectado. Verifique a conta.")
        if not connected and action in ("connect", "switch"):
            context.close()
            login(browser, profile)
            context = launch(browser, profile)
            page = context.pages[0]
            connected = library(page)
        name = ""
        if connected:
            button = account_button(page)
            if button.count() == 1:
                name = next(iter(button.inner_text().splitlines()), "").strip()
        emit("account", connected=connected, name=name)
    finally:
        context.close()


def matching_rows(page, stem):
    names = {unicodedata.normalize(form, stem) for form in ("NFC", "NFD")}
    name = re.compile(r"^(?:Select |Selecionar )?(?:" + "|".join(map(re.escape, names)) + ")$", re.I)
    return page.get_by_role("row").filter(has=page.get_by_role("checkbox", name=name))


def upload(page, path):
    if not on_library(page) or path.is_symlink() or not path.is_file():
        raise Error("Destino ou arquivo indisponível")
    rows = matching_rows(page, path.stem)
    previous = rows.count()
    page.get_by_role("button", name=ADD).first.click()
    modal = page.get_by_role("dialog", name=re.compile(r"Adicionar músicas?|Add songs?|Add music", re.I))
    browse = modal.get_by_role("button", name=re.compile(
        r"Buscar nos meus arquivos|Selecione arquivos de áudio|Browse|Select audio files|Choose files", re.I))
    with page.expect_file_chooser() as chooser:
        browse.click()
    if not on_library(page):
        raise Error("Destino inesperado")
    chooser.value.set_files(path)
    # O segundo botão do diálogo também inicia a pré-seleção de instrumentos.
    next_button = modal.get_by_role("button", name=re.compile(r"^(Continuar|Continue)$", re.I))
    expect(next_button).to_be_enabled(timeout=180000)
    next_button.click()
    try:
        page.wait_for_url(TRACK, wait_until="domcontentloaded", timeout=15000)
        link = page.url.split("?")[0].split("#")[0]
    except TimeoutError:
        link = PLAY
        modal.wait_for(state="hidden", timeout=15000)

    # Nova leitura da biblioteca, sem confiar apenas no término do upload.
    if not library(page):
        raise Error("Sessão expirada")
    rows.nth(previous).wait_for(state="attached", timeout=30000)
    return link


def run(browser, paths, interactive):
    profile = profile_dir()
    context = launch(browser, profile)
    if not context:
        return
    try:
        page = context.pages[0]
        if not library(page):
            if not interactive:
                message("Sessão expirada. Execute uma importação em um terminal interativo.")
                return
            context.close()
            login(browser, profile)
            context = launch(browser, profile)
            page = context.pages[0]
            if not library(page):
                message("O login no Moises não foi concluído.")
                return
        message("✓ Conta conectada")
        page.set_default_timeout(15000)
        for index, filename in enumerate(paths):
            emit("start", index=index)
            try:
                link = upload(page, Path(filename))
                emit("done", index=index, url=link)
            except (Error, AssertionError, OSError):
                emit("failed", index=index, text="Envio ou confirmação na biblioteca falhou.")
                if index + 1 < len(paths) and not library(page):
                    message("Sessão expirada. Entre novamente para continuar.")
                    break
    finally:
        context.close()


if __name__ == "__main__":
    request = json.loads(sys.stdin.readline())
    try:
        with sync_playwright() as playwright:
            if "action" in request:
                account(playwright.chromium, request["action"])
            else:
                run(playwright.chromium, request["paths"], request["interactive"])
    except PermissionError:
        message("Verifique as permissões do perfil exclusivo do Moises.")
    except TimeoutError:
        message("O Moises demorou a responder. Verifique a conexão e o login.")
    except Error as error:
        if "SingletonLock" in str(error) or "ProcessSingleton" in str(error):
            message("O perfil do Moises já está em uso. Aguarde a outra importação.")
        else:
            message("Não foi possível acessar o Moises Play ou a janela foi fechada.")
