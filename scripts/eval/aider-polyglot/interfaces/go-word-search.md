# Interface that the tests use

- The key of the map is the word. The value is `{{column, row}, {column, row}}`: first the position of the first letter, then the position of the last letter.
- The columns and the rows start at 0, in the top left corner of the puzzle.
- If the puzzle does not have one of the words, `Solve` returns an error that is not `nil`.
