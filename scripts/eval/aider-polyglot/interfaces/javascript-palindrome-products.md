# Interface that the tests use

- `Palindromes.generate` takes one object with the keys `minFactor` and `maxFactor`.
- It returns an object with the keys `smallest` and `largest`. Each of them is an object with these keys:
  - `value`: the palindrome as a number.
  - `factors`: a list of pairs. A pair is a list of two numbers, for example `[[2, 4]]`.
- If there is no palindrome in the range, `value` is `null` and `factors` is an empty list.
- If `minFactor` is larger than `maxFactor`, it throws an `Error` with this exact message: `min must be <= max`
