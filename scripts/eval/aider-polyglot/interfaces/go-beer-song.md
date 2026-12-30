# Interface that the tests use

- `Verse` returns the two lines of one verse. Each line ends with a line end (`\n`).
- `Verses` starts with the verse `start`, counts down and includes the verse `stop`. One empty line follows each verse, also the last verse.
- `Song` returns the same string as `Verses` for the complete song.
- `Verse` returns an error that is not `nil` for a number outside 0 to 99. `Verses` does the same for `start` and `stop`, and also when `start` is less than `stop`.
