# Interface that the tests use

The result has no leading zeros. The number zero is one digit `0`. An array without digits also means the number zero.

The constructor checks its base and its digits. `convertToBase` checks the new base.
An error is an `IllegalArgumentException` with one of these exact messages:

- A base is less than 2: `Bases must be at least 2.`
- A digit is negative: `Digits may not be negative.`
- A digit is too large for its base: `All digits must be strictly less than the base.`
