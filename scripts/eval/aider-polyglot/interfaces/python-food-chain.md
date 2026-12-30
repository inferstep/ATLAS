# Interface that the tests use

`recite` returns a list of strings. Each string is one line of the song without a line end.
Between two verses, the list has one empty string. There is no empty string after the last verse.
The verses have the numbers 1 to 8. The result includes `start_verse` and `end_verse`.
