# Interface that the tests use

- Each string in `lines` is one row of the board. The strings have no spaces: the tests remove the spaces of the picture in the instructions.
- `ResultOf` returns `"X"` or `"O"` for the winner, and the empty string when nobody won. The error is then `nil`.
