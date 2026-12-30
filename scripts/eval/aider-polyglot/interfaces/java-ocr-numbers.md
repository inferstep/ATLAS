# Interface that the tests use

Each string in the list `input` is one row of the grid. The strings have no line end.

An input of an incorrect size causes an `IllegalArgumentException` with one of these exact messages:

- The number of rows is incorrect: `Number of input rows must be a positive multiple of 4`
- The number of columns is incorrect: `Number of input columns must be a positive multiple of 3`
