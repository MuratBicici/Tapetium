# Tapetium

A full-screen wallpaper gallery for Windows. Part of the ium family.

- The selected picture fills the screen, so you see it as it will look on your desktop
- Subfolders become tabs, favourites get their own tab
- With several screens: one picture for all of them, or one for each
- A wallpaper for the morning, the day, the evening and the night
- A readable colour palette from every picture, as CSS, SCSS, JSON, Windows Terminal or GIMP palette
- A palette file that follows the wallpaper, for status bars and other themes
- English and Turkish
- Inside Corium it runs on Corium's engine; it has no piece on the bar, its shortcut (Ctrl+Alt+W) opens the gallery

## Keys

| Key | |
|---|---|
| Ctrl + Alt + W | Open or close the gallery (can be changed) |
| ← → Page Up Page Down Home End | Browse |
| Enter | Set as wallpaper |
| F | Favourite |
| 1 2 3 4 | Morning, day, evening, night |
| M | With several screens: which one gets the picture |
| C | Colours |
| S | Settings |
| Tab | Next folder |
| Esc | Close |

## Command line

`tapetium --show`, `--settings`, `--next`, `--random`, `--wait` (start in the background), `--quit`

## Installing it

Windows 10 (1809) or later, 64-bit. With [Corium](https://github.com/MuratBicici/Corium), add Tapetium from Corium's list; that is the smallest download.
On its own: download `Tapetium-<version>-setup.exe` from the latest release and open it; no administrator rights are needed.
The files are not signed, so Windows may say that it does not know the publisher. The portable zip runs from any folder and keeps its data there.

## Settings and updates

Alone, the settings also hold the shortcut, the language, the look of the ium family (dark or light, the wallpaper's colours or your
own) and the updates; inside Corium those last two are in Corium's settings.

An installed Tapetium looks once a day on GitHub for a new version and changes over while its window is closed. The settings can turn that into a question, or off.
It is a plain download: nothing about you or your computer is sent. Run from source, it looks for nothing.

## Privacy

Besides looking for updates, Tapetium does not use the internet. Settings, favourites and small copies of your pictures stay in `%LOCALAPPDATA%\ium`.
Your own pictures are never changed.

## Known limits

- The parts of the day change every screen at once
- The installer is not signed, so Windows may show a warning

## Development

    pip install -e ../iumkit -e .[dev]
    python -m tapetium
    pytest
    pyinstaller packaging/tapetium.spec

MIT licence, see [LICENSE](LICENSE). Qt is used under the LGPLv3, see [THIRD_PARTY.md](THIRD_PARTY.md).
