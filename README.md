# Tapetium

A full-screen wallpaper gallery for Windows. Part of the ium family.

- The selected picture fills the screen, so you see it as it will look on your desktop
- Subfolders become tabs, favourites get their own tab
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
| C | Colours |
| S | Settings |
| Tab | Next folder |
| Esc | Close |

## Command line

`tapetium --show`, `--settings`, `--next`, `--random`, `--wait` (start in the background), `--quit`

## Privacy

Tapetium does not use the internet. Settings, favourites and small copies of your pictures stay in `%LOCALAPPDATA%\ium`.
Your own pictures are never changed.

## Known limits

- The same wallpaper is shown on every screen
- The installer is not signed, so Windows may show a warning

## Development

    pip install -e ../iumkit -e .[dev]
    python -m tapetium
    pytest
    pyinstaller packaging/tapetium.spec

MIT licence, see [LICENSE](LICENSE). Qt is used under the LGPLv3, see [THIRD_PARTY.md](THIRD_PARTY.md).
