import importlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from lyrics import util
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

    def test_any_uses_lrclib_without_google(self):
        lines, source = util.get_lyrics(self.track)
        self.assertEqual(source, 'lrclib')
        self.assertEqual(lines, ['Example first line', '', 'Example second line'])
        self.get.assert_called_once()
        self.assertEqual(self.get.call_args.args[0], util.LRCLIB_URL)
        self.assertEqual(self.get.call_args.kwargs['params'], {
            'artist_name': 'Example Artist', 'track_name': 'Example Song'})
        self.assertEqual(self.get.call_args.kwargs['timeout'], 10)

    def test_legacy_google_setting_uses_lrclib(self):
        self.assertEqual(util.get_lyrics(self.track, 'google')[1], 'lrclib')
        self.get.assert_called_once()
        self.assertEqual(self.get.call_args.args[0], util.LRCLIB_URL)

    def test_404_is_a_miss_and_is_not_cached(self):
        self.response.status_code = 404
        lines, source = util.get_lyrics(self.track, 'lrclib')
        self.assertIn('lyrics not found', lines[0])
        self.assertEqual(source, 'lrclib')
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_timeout_is_reported_and_is_not_cached(self):
        self.get.side_effect = requests.Timeout('test timeout')
        lines, _ = util.get_lyrics(self.track, 'lrclib')
        self.assertIn('LRCLIB request failed:', lines[0])
        self.assertIn('test timeout', lines[0])
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_invalid_json_is_reported(self):
        self.response.json.side_effect = ValueError('invalid JSON')
        self.assertIn('invalid JSON', util.get_lyrics(self.track, 'lrclib')[0][0])
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_invalid_response_shape_is_reported(self):
        self.response.json.return_value = []
        self.assertIn('Unexpected API response',
                      util.get_lyrics(self.track, 'lrclib')[0][0])

    def test_plain_text_without_lyrics_is_not_cached(self):
        self.response.json.return_value = {'plainLyrics': '  ', 'syncedLyrics': None}
        self.assertIn('lyrics not found', util.get_lyrics(self.track, 'lrclib')[0][0])
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_instrumental_is_not_a_missing_song(self):
        self.response.json.return_value = {'instrumental': True, 'plainLyrics': None}
        self.assertEqual(util.get_lyrics(self.track, 'lrclib')[0],
                         ['Instrumental track (no lyrics).'])

    def test_synced_only_record_strips_timestamps_and_metadata(self):
        self.response.json.return_value = {
            'plainLyrics': None,
            'syncedLyrics': '[ar:Example Artist]\n[00:01.23]First\n\n'
                            '[00:02.00][00:03.00]Second\n[00:04.00]',
        }
        self.assertEqual(util.get_lyrics(self.track, 'lrclib')[0],
                         ['First', '', 'Second'])

    def test_cached_lyrics_need_no_network(self):
        Path(util.get_filename(self.track)).write_text('Cached text\n', encoding='utf-8')
        self.assertEqual(util.get_lyrics(self.track), (['Cached text'], 'cache'))
        self.get.assert_not_called()

    def test_empty_cache_is_refetched(self):
        Path(util.get_filename(self.track)).write_text('\n  \n', encoding='utf-8')
        self.assertEqual(util.get_lyrics(self.track)[1], 'lrclib')
        self.get.assert_called_once()
        self.assertIn('Example first line',
                      Path(util.get_filename(self.track)).read_text(encoding='utf-8'))

    def test_explicit_legacy_source_does_not_call_lrclib(self):
        with patch.object(util, 'get_html', return_value='no links') as html:
            util.get_lyrics(self.track, 'azlyrics')
        self.get.assert_not_called()
        html.assert_called_once()

    def test_any_can_fall_back_to_legacy_sources(self):
        self.response.status_code = 404
        with patch.object(util, 'get_html', return_value='search results'), \
                patch.object(util, 'get_az_html', return_value='page'), \
                patch.object(util, 'parse_azlyrics', return_value=['Legacy text']):
            self.assertEqual(util.get_lyrics(self.track), (['Legacy text'], 'azlyrics'))

    def test_google_unsupported_page_is_reported(self):
        with patch.object(util, 'get_html', return_value="Your browser isn't supported anymore"):
            lines, _ = util.get_lyrics(self.track, 'genius')
        self.assertIn('Google search unavailable', lines[0])
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    def test_genius_missing_container_is_not_success(self):
        self.assertIsNone(util.parse_genius('<html>Not a lyrics page</html>'))

    def test_unknown_source_is_reported_without_network(self):
        self.assertIn('Unknown lyrics source', util.get_lyrics(self.track, 'typo')[0][0])
        self.get.assert_not_called()

    def test_retry_after_blocks_subsequent_requests(self):
        self.response.status_code = 429
        self.response.headers = {'Retry-After': '30'}
        self.response.raise_for_status.side_effect = requests.HTTPError('429 Too Many Requests')
        with patch.object(util.time, 'monotonic', return_value=100), \
                patch.object(util.random, 'uniform', return_value=0):
            util.get_lyrics(self.track, 'lrclib')
            self.assertEqual(util._lrclib_retry_at, 130)
            lines, _ = util.get_lyrics(self.track, 'lrclib')
            self.assertIn('Please retry in', lines[0])
        self.get.assert_called_once()

    def test_track_preserves_artist_and_title_with_hyphens(self):
        track = Track(artist='Example - Artist', title='A - B (Live)')
        track.get_lyrics('lrclib', cache=False)
        self.assertEqual(self.get.call_args.kwargs['params'], {
            'artist_name': 'Example - Artist', 'track_name': 'A - B (Live)'})

    def test_track_respects_explicit_source(self):
        with patch.object(util, 'get_lyrics', return_value=(['Text'], 'genius')) as fetch:
            Track().get_lyrics('genius', cache=False)
        self.assertEqual(fetch.call_args.args[1], 'genius')

    def test_cycle_from_any_starts_at_lrclib(self):
        with patch.object(util, 'get_lyrics', return_value=(['Text'], 'lrclib')) as fetch:
            Track().get_lyrics('any', cycle_source=True)
        self.assertEqual(fetch.call_args.args[1], 'lrclib')
        self.assertFalse(fetch.call_args.kwargs['cache'])

    def test_cycle_from_cached_default_moves_to_next_source(self):
        track = Track()
        track.source = 'cache'
        with patch.object(util, 'get_lyrics', return_value=(['Text'], 'azlyrics')) as fetch:
            track.get_lyrics('lrclib', cycle_source=True)
        self.assertEqual(fetch.call_args.args[1], 'azlyrics')

    def test_player_refresh_uses_configured_source(self):
        # No session bus is needed to test forwarding of the configuration.
        with patch.dict(sys.modules, {'dbus': types.ModuleType('dbus')}):
            Player = importlib.import_module('lyrics.player').Player
        player = Player.__new__(Player)
        player.default_source = 'lrclib'
        player.track = Mock()
        player.refresh(cache=False)
        player.track.get_lyrics.assert_called_once_with('lrclib', False, False)
        player.track.reset_mock()
        player.refresh(source='genius')
        player.track.get_lyrics.assert_called_once_with('genius', False, True)


if __name__ == '__main__':
    unittest.main()
