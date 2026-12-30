# Interface that the tests use

- A coordinate is `[x, y]`: first the column, then the row. Both start at 0, in the top left corner.
- In each list of coordinates, the coordinates are in ascending order of `x`, and then of `y`.
- For a coordinate with a stone, `getTerritory` returns the owner `'NONE'` and an empty list.
- For a coordinate outside the board, `getTerritory` returns this object and throws no error: `{ error: 'Invalid coordinate' }`
