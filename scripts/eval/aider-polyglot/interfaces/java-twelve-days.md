# Interface that the tests use

- `verse` returns one line of the song. The string ends with one line end (`\n`).
- `verses` and `sing` return their verses with one empty line between two verses. The string ends with the line end of the last verse, and no empty line follows it.
- `verses` includes `startVerse` and `endVerse`. The first verse has the number 1.
