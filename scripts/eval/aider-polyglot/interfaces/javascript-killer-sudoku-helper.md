# Interface that the tests use

The argument `cage` is an object with these keys:

- `sum`: the sum of the cage, a number.
- `size`: the number of digits in the cage.
- `exclude`: a list of the digits that must not be in a combination. It can be empty.

`combinations` returns a list of combinations. Each combination is a list of numbers in ascending order, for example `[5, 9]` and not `59`.
The combinations are also in ascending order.
