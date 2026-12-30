import io
import os
import select
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import Future, wait
from pathlib import Path
from unittest.mock import Mock, call, patch

from rich.console import Console

from yt_download import moises, panels
from yt_download.cli import CLI, LEGACY_COMMANDS, filter_commands
from yt_download.config import Config
from yt_download.main import INTERACTIVE_COMMANDS, create_parser, handle_interactive_command
from yt_download.versions import cached_version


class Commands(unittest.TestCase):
    def test_filter_and_compatibility(self):
        def commands(query):
            return [item.split()[0] for item in filter_commands(INTERACTIVE_COMMANDS, query)]

        self.assertEqual(commands(""), ["/config", "/history", "/stats", "/moises",
                                        "/system", "/clear", "/quit"])
        self.assertEqual(commands("UP"), ["/update", "/update-engine"])
        self.assertEqual(commands("sis"), ["/system"])
        self.assertEqual(commands("zzz"), [])
        for item in INTERACTIVE_COMMANDS + LEGACY_COMMANDS:
            name = item.split()[0]
            self.assertEqual(commands(name[1:])[0], name)
        parser = create_parser()
        for flag in ("reset", "clear", "check", "history", "stats", "config", "update",
                     "update-engine", "system", "moises"):
            key = "reset" if flag == "clear" else flag.replace("-", "_")
            self.assertTrue(getattr(parser.parse_args(["--" + flag]), key))

    @patch("yt_download.main.rprint")
    @patch("yt_download.main.GitHubUpdater")
    @patch("yt_download.main.EngineManager")
    @patch("yt_download.main.YTDownloader")
    def test_old_handlers(self, download, engine, app, _):
        cli, config = Mock(), Mock()
        download.return_value.check_system_requirements.return_value = {
            "engine": {"version": "1", "ejs_version": "2", "runtime": "node"},
            "ffmpeg": {"installed": True, "version": "8"},
            "youtube": {"all_working": True, "overall_status": "online"}}
        cli.show_reset_confirmation.side_effect = [False, True]
        for name in ("/help", "/", "/history", "/stats", "/check", "/reset",
                     "/clear", "/update", "/update-engine"):
            self.assertFalse(handle_interactive_command(cli, config, name))
        self.assertEqual(cli.show_command_help.call_count, 2)
        download.return_value.get_history.assert_called_once()
        download.return_value.get_stats.assert_called_once()
        download.return_value.reset_history.assert_called_once()
        download.return_value.check_system_requirements.assert_called_once()
        app.return_value.interactive_update.assert_called_once()
        engine.return_value.interactive_update.assert_called_once()
        for name in ("/exit", "/quit"):
            self.assertTrue(handle_interactive_command(cli, config, name))


class Panels(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cli = CLI()
        self.cli.console = Console(file=io.StringIO())
        self.info = dict(version="1.66", connected=True, name="Teste", detail="")
        self.monitor = panels.UpdateMonitor()
        self.diagnostics = dict(runtime="node", runtime_version="24.0.0", ejs_version="1.0")

    def test_cache_daily_force_and_retry(self):
        fetch = Mock(side_effect=["2.0.0", "3.0.0", None, "3.1.0"])
        with patch("yt_download.versions.time.time") as clock:
            def check(t, force=False):
                clock.return_value = t
                return cached_version("app", fetch, force=force, path=self.root / "app.json")
            self.assertEqual(check(0), "2.0.0")
            self.assertEqual(check(86399), "2.0.0")
            self.assertEqual(check(86400), "3.0.0")
            self.assertIsNone(check(86401, True))
            self.assertIsNone(check(90000))
            self.assertEqual(check(90001), "3.1.0")
            self.assertEqual(fetch.call_count, 4)

    @patch.object(panels.EngineManager, "check_latest", return_value="2099.1.1")
    @patch.object(panels.GitHubUpdater, "check_latest", return_value="99.0.0")
    def test_notice_deduplicates_and_refreshes(self, app, engine):
        self.monitor.start()
        wait(self.monitor.checks.values())
        self.monitor.start()
        for check in (app, engine):
            check.assert_called_once_with(force=False)
        self.cli.updates = self.monitor
        for word in ("99.0.0", "2099.1.1", "/system"):
            self.assertIn(word, self.cli._build_welcome_text({"audio_format": "mp3"}))
        self.assertEqual(self.actions(), ["all", "app", "engine", "refresh", None])
        app.return_value = None
        engine.return_value = panels.engine_version
        self.monitor.start(force=True)
        wait(self.monitor.checks.values())
        for check in (app, engine):
            check.assert_called_with(force=True)
        self.assertEqual(self.monitor.notice, "")
        self.assertEqual(self.actions(), ["refresh", None])

    def actions(self):
        return [key for key, _ in panels._system_options(self.monitor, self.diagnostics)[1]]

    def test_repair_and_pending_queries(self):
        self.monitor.checks["app"] = Future()
        self.assertFalse(self.monitor.notice)
        self.assertEqual(self.actions(), ["refresh", None])
        self.monitor.checks["app"].set_result("99.0.0")
        self.assertEqual(self.actions(), ["app", "refresh", None])
        self.diagnostics["ejs_version"] = None
        self.assertEqual(self.actions(), ["all", "app", "engine", "refresh", None])

    @patch.object(panels.EngineManager, "install", return_value=False)
    @patch.object(panels.GitHubUpdater, "install_latest_from_git", return_value=True)
    @patch("yt_download.panels._confirm", side_effect=[False, True])
    def test_install_requires_confirmation_and_tracks_partial_failure(self, _, app, engine):
        console = Mock()
        panels._install(console, self.monitor, "all")
        app.assert_not_called()
        engine.assert_not_called()
        panels._install(console, self.monitor, "all")
        app.assert_called_once()
        engine.assert_called_once()
        self.assertEqual(self.monitor.installed, {"app"})
        self.assertIn("Reabra", self.monitor.notice)

    def test_status_does_not_install_or_open_login(self):
        with patch.object(moises, "get_config_dir", return_value=self.root), \
             patch.object(moises, "_ensure_playwright") as install, \
             patch.object(moises, "_events") as events:
            self.assertIsNone(moises.account_info()["version"])
            install.assert_not_called()
            events.assert_not_called()
            self.assertFalse((self.root / "moises").exists())

    @patch("yt_download.panels._menu", side_effect=["mode", "always", "mode", None, None])
    def test_preference_persists_and_escape_cancels(self, _):
        with patch("yt_download.config.get_storage_path", side_effect=lambda f: self.root / f), \
             patch.object(panels, "account_info", return_value=self.info) as account:
            panels.show_moises(self.cli, Config())
            self.assertEqual(Config().get("moises_play"), "always")
            account.assert_called_once_with()

    def test_account_changes_only_after_confirmation(self):
        for action in ("switch", "disconnect"):
            with patch.object(panels, "account_info", return_value=self.info) as account, \
                 patch.object(panels, "_menu", side_effect=[action, None, action, True, None]):
                panels.show_moises(self.cli, Mock())
                self.assertEqual(account.call_args_list, [call(), call(action)])

    def test_status_without_browser_never_requests_install(self):
        root = self.root / "moises"
        python = moises._python(root)
        python.parent.mkdir(parents=True)
        python.touch()
        (root / "venv/pyvenv.cfg").touch()
        with patch.object(moises, "get_config_dir", return_value=self.root), \
             patch.object(moises.subprocess, "run", return_value=Mock(returncode=0, stdout="1.66")), \
             patch.object(moises, "_events", return_value=[{"type": "browser_missing"}]), \
             patch.object(moises, "_install_chromium") as install:
            info = moises.account_info()
            self.assertIsNone(info["connected"])
            self.assertIn("Navegador", info["detail"])
            install.assert_not_called()

    def test_noninteractive_system_only_prints_diagnostics(self):
        with patch.object(sys.stdin, "isatty", return_value=False), \
             patch.object(panels, "account_info", return_value=self.info), \
             patch.object(panels.EngineManager, "check_latest", return_value=None), \
             patch.object(panels.GitHubUpdater, "check_latest", return_value="99.0.0"), \
             patch.object(panels.EngineManager, "diagnostics", return_value=self.diagnostics), \
             patch.object(panels.SystemValidator, "check_ffmpeg", return_value={}), \
             patch.object(panels.NetworkUtils, "test_connection", return_value=False), \
             patch.object(panels, "_install") as install:
            panels.show_system(self.cli)
            output = self.cli.console.file.getvalue()
            for text in ("99.0.0", "Consulta indisponível", "Indisponível", "Conectado"):
                self.assertIn(text, output)
            install.assert_not_called()

    def test_escape_while_loading(self):
        with patch.object(sys.stdin, "isatty", return_value=True), \
             patch.object(panels, "KeyReader") as reader:
            reader.return_value.__enter__.return_value.read_key.return_value = "esc"
            self.assertFalse(panels._ready(self.cli.console, "Teste", [Future()]))


@unittest.skipUnless(os.name == "posix", "Requer um pseudoterminal POSIX")
class Terminal(unittest.TestCase):
    def test_commands_and_isolated_escape(self):
        import pty
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        program = """
from unittest.mock import patch
from pathlib import Path
from yt_download.main import interactive_mode
import sys
with patch("pathlib.Path.home", return_value=Path(sys.argv[1])), \\
     patch("yt_download.panels.UpdateMonitor.start"), \\
     patch("yt_download.panels.NetworkUtils.test_connection", return_value=True):
    interactive_mode()
print("END-OF-TEST", flush=True)
"""
        with tempfile.TemporaryDirectory() as temp:
            process = subprocess.Popen([sys.executable, "-B", "-c", program, temp],
                                       stdin=slave, stdout=slave, stderr=slave,
                                       env=dict(os.environ, TERM="dumb", COLUMNS="100"))
            os.close(slave)

            def expect(message, send=b""):
                if send:
                    os.write(master, send)
                output = b""
                deadline = time.monotonic() + 5
                while message.encode() not in output and time.monotonic() < deadline:
                    if select.select([master], [], [], 0.1)[0]:
                        try:
                            chunk = os.read(master, 65536)
                        except OSError:
                            break
                        if not chunk:
                            break
                        output += chunk
                self.assertIn(message.encode(), output, output[-500:].decode(errors="replace"))

            try:
                prompt = "Cole o link do YouTube"
                expect(prompt)
                expect("Nenhum comando encontrado", b"/zzz\r")
                expect(prompt, b"\x1b")
                expect("Enter ou Esc para voltar", b"/help\r")
                expect(prompt, b"\x1b")
                expect("Esc sai", b"/config\r")
                expect(prompt, b"\x1b")
                expect("Alterar preferência", b"/mox\x7fi\r")
                expect("Importar sempre", b"\r")
                expect("Alterar preferência", b"\x1b")
                expect(prompt, b"\x1b")
                expect("Verificar novamente", b"/s\x1b[B\r")
                expect(prompt, b"\x1b")
                expect("❯ /update-engine", b"/up\x1b[B")
                expect(prompt, b"\x1b")
                expect("END-OF-TEST", b"/exit\r")
                self.assertEqual(process.wait(timeout=5), 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
