# Lyrics-In-Terminal
[![GitHub release](https://img.shields.io/github/release/Jugran/lyrics-in-terminal/all.svg)](https://github.com/Jugran/lyrics-in-terminal/releases)
[![GitHub license](https://img.shields.io/github/license/Jugran/lyrics-in-terminal.svg)](https://github.com/Jugran/lyrics-in-terminal/blob/master/LICENSE)
[![PyPI version shields.io](https://img.shields.io/pypi/v/lyrics-in-terminal.svg)](https://pypi.python.org/pypi/lyrics-in-terminal/)
[![Downloads](https://pepy.tech/badge/lyrics-in-terminal)](https://pepy.tech/project/lyrics-in-terminal)
[![Downloads](https://pepy.tech/badge/lyrics-in-terminal/month)](https://pepy.tech/project/lyrics-in-terminal)

Shows lyrics of songs from your favourite music player in terminal.

## Lyrics

Lyrics are fetched directly from [LRCLIB](https://lrclib.net), using its public
API without an API key. LRCLIB is the only online provider; source selection and
source cycling have been removed. Existing `source` options and `cycle-source`
bindings in personal configuration files are ignored and may be deleted.

Cached lyrics and manual editing are still supported. Empty cache files are
ignored, requests have a ten-second timeout, and failures are not cached.

Fetch lyrics for a specific track with:

```sh
python -m lyrics.lyrics_in_terminal -t "The Beatles" "Hey Jude"
```

Coverage depends on the song and the artist/title metadata. Instrumental records
are displayed as such. LRC-only records are displayed without timestamps; this
does not add synchronized scrolling.

![lyrics](https://raw.githubusercontent.com/Jugran/lyrics-in-terminal/master/images/001.png)
![lyrics](https://raw.githubusercontent.com/Jugran/lyrics-in-terminal/master/images/003.png)

## Supported Players
Almost all of the mpris specification compliant media players are supported, including -
* Spotify
* VLC Media player
* Rhythmbox
* Audacious
* Music Player Daemon (MPD)

> With version 1.4.1 and above, browser media detection is also possible.

> For MPD player support install `python-mpd2` package as well.

## Wiki

#### [Installation](https://github.com/Jugran/lyrics-in-terminal/wiki/Installation)
#### [Usage](https://github.com/Jugran/lyrics-in-terminal/wiki/Usage)
#### [Keybindings](https://github.com/Jugran/lyrics-in-terminal/wiki/Keybindings)
#### [Configuration File](https://github.com/Jugran/lyrics-in-terminal/wiki/Configuration-File)

License
----
MIT
- - - -
