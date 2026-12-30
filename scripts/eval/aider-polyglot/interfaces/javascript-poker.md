# Interface that the tests use

- `hands` is a list of strings. Each string is one hand: five cards with one space between them, for example `'9C 10C QH KD AH'`.
- A card is its rank and then its suit. The ranks are `2` to `10`, `J`, `Q`, `K` and `A`. The suits are `S`, `H`, `D` and `C`.
- `bestHands` returns a list with the strings of the winning hands, without a change. A tie gives more than one hand, in the order of the input.
