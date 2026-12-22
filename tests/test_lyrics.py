import importlib
import io
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from lyrics import util
from lyrics.config import Config
from lyrics.track import Track


class LyricsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache = patch.object(util, 'CACHE_PATH', Path(self.directory.name))
        self.cache.start()
        self.addCleanup(self.cache.stop)
        self.cooldown = patch.object(util, '_lrclib_retry_at', 0)
        self.cooldown.start()
        self.addCleanup(self.cooldown.stop)
        self.network = patch.object(util.requests, 'get')
        self.get = self.network.start()
        self.addCleanup(self.network.stop)
        self.response = Mock(status_code=200, headers={})
        self.response.json.return_value = {
            'plainLyrics': 'Example first line\n\nExample second line',
            'instrumental': False,
        }
        self.get.return_value = self.response
        self.track = 'Example Artist - Example Song'

    def test_lookup_uses_only_lrclib(self):
        self.assertEqual(util.get_lyrics(self.track),
                         ['Example first line', '', 'Example second line'])
        self.get.assert_called_once()
        self.assertEqual(self.get.call_args.args[0], util.LRCLIB_URL)
        self.assertEqual(self.get.call_args.kwargs['params'], {
            'artist_name': 'Example Artist', 'track_name': 'Example Song'})
        self.assertEqual(self.get.call_args.kwargs['timeout'], 10)

    def test_404_is_a_miss_and_is_not_cached(self):
        self.response.status_code = 404
        lines = util.get_lyrics(self.track)
        self.assertIn('lyrics not found', lines[0])
        self.assertEqual(lines[1], self.track)
        self.get.assert_called_once()
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_timeout_is_reported_and_is_not_cached(self):
        self.get.side_effect = requests.Timeout('test timeout')
        lines = util.get_lyrics(self.track)
        self.assertIn('LRCLIB request failed:', lines[0])
        self.assertIn('test timeout', lines[0])
        self.get.assert_called_once()
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_invalid_json_is_reported(self):
        self.response.json.side_effect = ValueError('invalid JSON')
        self.assertIn('invalid JSON', util.get_lyrics(self.track)[0])
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_invalid_response_shape_is_reported(self):
        self.response.json.return_value = []
        self.assertIn('Unexpected API response', util.get_lyrics(self.track)[0])

    def test_blank_lyrics_are_not_cached(self):
        self.response.json.return_value = {'plainLyrics': '  ', 'syncedLyrics': None}
        self.assertIn('lyrics not found', util.get_lyrics(self.track)[0])
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_instrumental_is_not_a_missing_song(self):
        self.response.json.return_value = {'instrumental': True, 'plainLyrics': None}
        self.assertEqual(util.get_lyrics(self.track),
                         ['Instrumental track (no lyrics).'])

    def test_synced_only_record_strips_timestamps_and_metadata(self):
        self.response.json.return_value = {
            'plainLyrics': None,
            'syncedLyrics': '[ar:Example Artist]\n[00:01.23]First\n\n'
                            '[00:02.00][00:03.00]Second\n[00:04.00]',
        }
        self.assertEqual(util.get_lyrics(self.track), ['First', '', 'Second'])

    def test_cached_lyrics_need_no_network(self):
        Path(util.get_filename(self.track)).write_text('Cached text\n', encoding='utf-8')
        self.assertEqual(util.get_lyrics(self.track), ['Cached text'])
        self.get.assert_not_called()

    def test_empty_cache_is_refetched(self):
        Path(util.get_filename(self.track)).write_text('\n  \n', encoding='utf-8')
        self.assertEqual(util.get_lyrics(self.track)[0], 'Example first line')
        self.get.assert_called_once()
        self.assertIn('Example first line',
                      Path(util.get_filename(self.track)).read_text(encoding='utf-8'))

    def test_bypassing_cache_fetches_and_saves_new_text(self):
        Path(util.get_filename(self.track)).write_text('Old text\n', encoding='utf-8')
        self.assertEqual(util.get_lyrics(self.track, cache=False)[0], 'Example first line')
        self.get.assert_called_once()
        self.assertNotIn('Old text',
                         Path(util.get_filename(self.track)).read_text(encoding='utf-8'))

    def test_api_text_and_cache_round_trip_are_identical(self):
        self.response.json.return_value = {'plainLyrics': 'Example &amp; text\n\nCafé'}
        lines = util.get_lyrics(self.track)
        self.assertEqual(lines, ['Example &amp; text', '', 'Café'])
        self.assertEqual(util.get_lyrics(self.track), lines)
        self.get.assert_called_once()

    def test_retry_after_blocks_subsequent_requests(self):
        self.response.status_code = 429
        self.response.headers = {'Retry-After': '30'}
        self.response.raise_for_status.side_effect = requests.HTTPError('429 Too Many Requests')
        with patch.object(util.time, 'monotonic', return_value=100), \
                patch.object(util.random, 'uniform', return_value=0):
            util.get_lyrics(self.track)
            self.assertEqual(util._lrclib_retry_at, 130)
            self.assertIn('Please retry in', util.get_lyrics(self.track)[0])
        self.get.assert_called_once()

    def test_track_preserves_artist_and_title_with_hyphens(self):
        track = Track(artist='Example - Artist', title='A - B (Live)')
        track.get_lyrics(cache=False)
        self.assertEqual(self.get.call_args.kwargs['params'], {
            'artist_name': 'Example - Artist', 'track_name': 'A - B (Live)'})
        self.assertEqual(track.length, 3)
        self.assertEqual(track.width, len('Example second line'))

    def test_missing_artist_does_not_request_unrelated_lyrics(self):
        lines = util.get_lyrics('Song without an artist', artist='', title='Song')
        self.assertIn('lyrics not found', lines[0])
        self.get.assert_not_called()

    def test_player_refresh_preserves_cache_control(self):
        # No session bus is needed to exercise the refresh path.
        with patch.dict(sys.modules, {'dbus': types.ModuleType('dbus')}):
            Player = importlib.import_module('lyrics.player').Player
        player = Player.__new__(Player)
        player.track = Mock()
        player.refresh(cache=False)
        player.track.get_lyrics.assert_called_once_with(cache=False)

    def test_cli_track_lookup_uses_lrclib(self):
        with patch.dict(sys.modules, {'dbus': types.ModuleType('dbus')}):
            cli = importlib.import_module('lyrics.lyrics_in_terminal')
        output = io.StringIO()
        with patch.object(sys, 'argv', ['lyrics', '-t', 'Example Artist', 'Example Song']), \
                redirect_stdout(output), self.assertRaises(SystemExit) as exited:
            cli.main()
        self.assertEqual(exited.exception.code, 0)
        self.assertIn('Example first line', output.getvalue())
        self.get.assert_called_once()
        self.assertEqual(self.get.call_args.args[0], util.LRCLIB_URL)


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'lyrics.cfg'
        self.defaults = (Path(__file__).resolve().parents[1] /
                         'lyrics/lyrics.cfg').read_text()
        self.path.write_text(self.defaults)

    def test_new_config_needs_no_provider_options(self):
        self.assertNotIn('source', Config('OPTIONS', self.path))
        self.assertNotIn('cycle-source', Config('BINDINGS', self.path))

    def test_old_provider_options_are_ignored_without_rewriting_config(self):
        old_config = self.defaults.replace('[OPTIONS]', '[OPTIONS]\nsource=google')
        old_config = old_config.replace('[BINDINGS]', '[BINDINGS]\ncycle-source=c')
        self.path.write_text(old_config)
        self.assertNotIn('source', Config('OPTIONS', self.path))
        self.assertNotIn('cycle-source', Config('BINDINGS', self.path))
        self.assertEqual(self.path.read_text(), old_config)

    def test_old_cycle_key_has_no_effect(self):
        old_config = self.defaults.replace('[BINDINGS]', '[BINDINGS]\ncycle-source=c')
        self.path.write_text(old_config)
        with patch.dict(sys.modules, {'dbus': types.ModuleType('dbus')}):
            Key = importlib.import_module('lyrics.window').Key
        keys = Key.__new__(Key)
        keys.binds = Config('BINDINGS', self.path)
        window = Mock()
        keys.input(window, ord('c'))
        window.player.refresh.assert_not_called()
        window.update_track.assert_not_called()

    def test_other_bindings_work_without_cycle_option(self):
        with patch.dict(sys.modules, {'dbus': types.ModuleType('dbus')}):
            Key = importlib.import_module('lyrics.window').Key
        keys = Key.__new__(Key)
        keys.binds = Config('BINDINGS', self.path)
        window = Mock()
        keys.input(window, ord('j'))
        self.assertEqual(window.player.track.alignment, 1)
        window.player.track.reset_width.assert_called_once()
        window.update_track.assert_called_once_with()

    def test_pager_starts_without_source_option(self):
        with patch.dict(sys.modules, {'dbus': types.ModuleType('dbus')}):
            cli = importlib.import_module('lyrics.lyrics_in_terminal')
        with patch.object(cli, 'Config', side_effect=lambda section: Config(section, self.path)), \
                patch.object(cli, 'Player') as player, \
                patch.object(cli, 'Window') as window, \
                patch.object(cli.curses, 'wrapper', side_effect=lambda func: func(Mock())), \
                patch.object(sys, 'argv', ['lyrics']):
            cli.init_pager()
        player.assert_called_once_with('spotify', True, ['127.0.0.1', 6600, ''], align=1)
        window.return_value.main.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
