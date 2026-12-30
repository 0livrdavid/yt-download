import io
import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

import yt_dlp
from rich.console import Console

from yt_download import moises
from yt_download.cli import CLI
from yt_download.config import Config
from yt_download.config_manager import ConfigManager
from yt_download.downloader import YTDownloader, _AudioOutput


class MoisesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = io.StringIO()
        self.start_patch("yt_download.moises.console", new=Console(file=self.output, width=150))
        self.start_patch("yt_download.config.get_storage_path", side_effect=lambda f: self.root / f)
        self.start_patch("yt_download.moises.get_config_dir", return_value=self.root)
        self.tty = self.start_patch("yt_download.moises.sys.stdin.isatty", return_value=True)
        self.config = Config()
        self.cli = Mock()
        self.path = self.root / "Teste [áudio].wav"
        with wave.open(str(self.path), "wb") as audio:
            audio.setparams((1, 2, 44100, 0, "NONE", ""))
            audio.writeframes(b"\x01\x00\x00\x00" * 22050)
        self.single = dict(type="video", status="success", file_path=self.path)
        self.playlist = dict(type="playlist", results=[self.single, self.single,
                            dict(status="failed", file_path=self.path),
                            dict(status="success", file_path=None)])

    def start_patch(self, target, **kwargs):
        p = patch(target, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    @patch("yt_download.cli.rprint")
    @patch("yt_download.cli.Prompt.ask")
    def test_four_choices_skip_by_default(self, ask, _):
        cli = CLI()
        for number, expected in enumerate(["once", "always", "skip", "off"], 1):
            ask.return_value = str(number)
            self.assertEqual(cli.get_moises_choice(2), expected)
            self.assertEqual(ask.call_args.kwargs["default"], "3")

    @patch("yt_download.moises._import_files", return_value=True)
    def test_once_does_not_persist_or_repeat_paths(self, send):
        self.cli.get_moises_choice.return_value = "once"
        moises.offer_import(self.cli, self.config, self.playlist)
        self.cli.get_moises_choice.assert_called_once_with(1)
        send.assert_called_once_with([self.path])
        self.assertEqual(Config().get("moises_play"), "ask")

    @patch("yt_download.moises._import_files", side_effect=[False, True, True])
    def test_always_applies_to_both_after_confirmation(self, send):
        self.cli.get_moises_choice.return_value = "always"
        moises.offer_import(self.cli, self.config, self.single)
        self.assertEqual(Config().get("moises_play"), "ask")
        moises.offer_import(self.cli, self.config, self.single)
        self.assertEqual(Config().get("moises_play"), "always")
        moises.offer_import(self.cli, Config(), self.playlist)
        self.assertEqual(self.cli.get_moises_choice.call_count, 2)
        self.assertEqual(send.call_count, 3)

    @patch("yt_download.moises._ensure_playwright")
    def test_skip_disable_and_reactivate(self, ensure):
        self.cli.get_moises_choice.side_effect = ["skip", "off"]
        moises.offer_import(self.cli, self.config, self.single)
        self.assertEqual(Config().get("moises_play"), "ask")
        moises.offer_import(self.cli, self.config, self.playlist)
        self.assertIn("/config → Moises Play → Perguntar", self.output.getvalue())
        self.assertEqual(Config().get("moises_play"), "off")
        moises.offer_import(self.cli, Config(), self.single)
        menu = ConfigManager()
        menu._next_value("moises_play", 1)
        self.assertEqual(menu._field_value("moises_play"), "Perguntar")
        self.assertEqual(Config().get("moises_play"), "ask")
        ensure.assert_not_called()

    @patch("yt_download.moises.subprocess.run")
    def test_no_prompt_for_no_files_or_no_terminal(self, run):
        moises.offer_import(self.cli, self.config, dict(type="playlist", results=[]))
        self.tty.return_value = False
        moises.offer_import(self.cli, self.config, self.single)
        self.cli.get_moises_choice.assert_not_called()
        self.assertFalse(moises._ensure_playwright(self.root))
        run.assert_not_called()

    @patch("yt_download.moises._import_files", return_value=True)
    def test_partial_playlist_asks_once_only_for_successful_files(self, send):
        second = self.root / "Outra.wav"
        shutil.copyfile(self.path, second)
        self.playlist["results"].extend([
            dict(status="success", file_path=second),
            dict(status="failed", file_path=self.root / "falha.wav"),
            dict(status="success", file_path=self.root / "ausente.wav"),
        ])
        self.cli.get_moises_choice.return_value = "once"
        moises.offer_import(self.cli, self.config, self.playlist)
        self.cli.get_moises_choice.assert_called_once_with(2)
        send.assert_called_once_with([self.path, second])

    @patch("yt_download.moises._import_files", side_effect=OSError("offline"))
    def test_failure_preserves_download_and_preference(self, send):
        self.cli.get_moises_choice.return_value = "always"
        moises.offer_import(self.cli, self.config, self.single)
        self.assertEqual(Config().get("moises_play"), "ask")
        self.assertTrue(self.path.is_file())
        self.assertIn("Downloads preservados", self.output.getvalue())

    @patch("yt_download.moises.subprocess.run")
    @patch("yt_download.moises._confirm", return_value=False)
    def test_declined_install_keeps_download(self, confirm, run):
        self.cli.get_moises_choice.return_value = "always"
        moises.offer_import(self.cli, self.config, self.single)
        self.assertTrue(self.path.is_file())
        self.assertEqual(Config().get("moises_play"), "ask")
        confirm.assert_called_once()
        run.assert_not_called()

    @patch("yt_download.moises.subprocess.run")
    @patch("yt_download.moises._confirm", return_value=True)
    def test_installer_targets_only_private_venv(self, confirm, run):
        python = moises._ensure_playwright(self.root)
        self.assertEqual(python.parent.parent, self.root / "venv")
        setup, install, check = [call.args[0] for call in run.call_args_list]
        self.assertIn("venv", setup)
        self.assertEqual(install[0], str(python))
        self.assertEqual(check[0], str(python))
        self.assertIn("--require-virtualenv", install)
        self.assertNotIn("--user", install)

    @patch("yt_download.moises._confirm", return_value=True)
    @patch("yt_download.moises._ensure_playwright", return_value="python")
    def test_retry_only_failed_files(self, ensure, confirm):
        second = self.root / "B.wav"
        pending = []

        def attempt(python, files, env, confirmed):
            pending.append(files)
            confirmed[files[0]] = moises.PLAY

        with patch("yt_download.moises._attempt", side_effect=attempt):
            self.assertTrue(moises._import_files([self.path, second]))
        self.assertEqual(pending, [[self.path, second], [second]])

    def test_skip_cached_file_and_stale_path(self):
        output = _AudioOutput(Mock())
        output.progress({"downloaded_bytes": 123})
        output.finished(self.path)
        self.assertEqual(output.path, self.path)
        output.reset()
        output.progress({"status": "finished", "total_bytes": 123})
        output.finished(self.path)
        self.assertIsNone(output.path)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requer FFmpeg")
    def test_local_synthetic_single_and_playlists(self):
        second = self.root / "Outra.wav"
        shutil.copyfile(self.path, second)
        inputs = [self.path, second]
        tracks = [dict(title=p.stem, webpage_url=p.as_uri(), duration=1) for p in inputs]

        class LocalDL(yt_dlp.YoutubeDL):
            def __init__(self, opts):
                super().__init__(dict(opts, enable_file_urls=True))

            def urlopen(self, request):
                response = super().urlopen(request)
                self.add_close_hook(response.close)
                return response

            def extract_info(self, url, *args, **kwargs):
                if url == "synthetic:playlist":
                    return dict(title="Minha lista", entries=tracks)
                return super().extract_info(url, *args, **kwargs)

        with patch("yt_download.downloader.yt_dlp.YoutubeDL", LocalDL), \
             patch("yt_download.downloader.get_logger", return_value=Mock()), \
             patch("yt_download.downloader.DownloadHistory"), \
             patch.object(YTDownloader, "_get_youtube_extractor_opts", return_value={}):
            for case in ("single", "sequential", "parallel"):
                with self.subTest(case=case):
                    folder = self.root / case
                    dl = YTDownloader(config=dict(download_location_mode="custom_path",
                                                 custom_download_path=str(folder),
                                                 parallel_downloads=case == "parallel", max_retries=0))
                    playlist = case != "single"
                    url = "synthetic:playlist" if playlist else self.path.as_uri()
                    result = dl.download(url, is_playlist=playlist)
                    files = moises._audio_files(result)
                    self.assertEqual(len(files), 2 if playlist else 1)
                    self.assertEqual(set(files), set(folder.rglob("*.mp3")))
                    self.assertTrue(all(path.stat().st_size > 1000 for path in files))


if __name__ == "__main__":
    unittest.main()
