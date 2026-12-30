# Interface that the tests use

The tests include `perfect_numbers.h` and use these names in the namespace `perfect_numbers`:

```cpp
enum class classification { perfect, abundant, deficient };

classification classify(int number);
```

For a number that is not a natural number, `classify` throws `std::domain_error`.
