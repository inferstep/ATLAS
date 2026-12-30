# Interface that the tests use

For an invalid number, the constructor throws an `IllegalArgumentException` with one of these exact messages:

- Fewer than 10 digits: `must not be fewer than 10 digits`
- More than 11 digits: `must not be greater than 11 digits`
- 11 digits, and the first digit is not 1: `11 digits must start with 1`
- A letter in the input: `letters not permitted`
- Punctuation that a phone number does not use: `punctuations not permitted`
- The area code starts with 0: `area code cannot start with zero`
- The area code starts with 1: `area code cannot start with one`
- The exchange code starts with 0: `exchange code cannot start with zero`
- The exchange code starts with 1: `exchange code cannot start with one`

The messages about letters and punctuation come before the messages about the number of digits.
