# Lyrics-In-Terminal
[![GitHub release](https://img.shields.io/github/release/Jugran/lyrics-in-terminal/all.svg)](https://github.com/Jugran/lyrics-in-terminal/releases)
[![GitHub license](https://img.shields.io/github/license/Jugran/lyrics-in-terminal.svg)](https://github.com/Jugran/lyrics-in-terminal/blob/master/LICENSE)
[![PyPI version shields.io](https://img.shields.io/pypi/v/lyrics-in-terminal.svg)](https://pypi.python.org/pypi/lyrics-in-terminal/)
[![Downloads](https://pepy.tech/badge/lyrics-in-terminal)](https://pepy.tech/project/lyrics-in-terminal)
[![Downloads](https://pepy.tech/badge/lyrics-in-terminal/month)](https://pepy.tech/project/lyrics-in-terminal)

Shows lyrics of songs from your favourite music player in terminal.

## Lyrics sources

The default source is [LRCLIB](https://lrclib.net), using its public API without
an API key or Google search. Set `source=lrclib` in
`~/.config/lyrics-in-terminal/lyrics.cfg`. Existing `source=google` settings
are treated as `lrclib` because the old Google lyrics source is no longer usable.

`source=any` tries LRCLIB first, then the legacy AZLyrics and Genius scrapers.
Those legacy sources still depend on Google search and may be unavailable.
Press `c` to cycle through LRCLIB, AZLyrics and Genius. Explicit source settings
are now respected. Existing cached lyrics are used first; empty cache files are
ignored. Requests have a ten-second timeout, and failures are not cached.

The `-t` option also uses LRCLIB first:

```sh
python -m lyrics.lyrics_in_terminal -t "The Beatles" "Hey Jude"
```

LRCLIB coverage depends on the song and the artist/title metadata. Instrumental
records are displayed as such. LRC-only records are displayed without timestamps;
this does not add synchronized scrolling.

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
