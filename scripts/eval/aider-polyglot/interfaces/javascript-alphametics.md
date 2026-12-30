# Interface that the tests use

- `solve` takes the puzzle as one string. The string has `==` between the two sides, for example `'TWO + TWO == FOUR'`.
- It returns an object. Each key is a letter, and each value is the digit as a number, for example `{ T: 7, W: 3 }`.
- If there is no solution, it returns `null`.
