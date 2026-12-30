# Interface that the tests use

- `flags` is one string. It is empty, or it has one or more flags with a space between them, for example `"-v -n"`.
- `files` is a list of file names.
- `grep` returns one string. Each line in it ends with a line end, also the last line. Without a match, the string is empty.
- `grep` must open each file with the built-in function `open`, because the tests replace that function. `pathlib` does not work.
