# Interface that the tests use

The tests include `binary_search_tree.h` and use this class template in the namespace `binary_search_tree`:

```cpp
template <typename T>
class binary_tree {
   public:
    explicit binary_tree(const T& data);

    void insert(const T& value);

    const T& data() const;
    const std::unique_ptr<binary_tree<T>>& left() const;
    const std::unique_ptr<binary_tree<T>>& right() const;

    // A type that you write. It supports `for (const auto& value : tree)`.
    class const_iterator;
    const_iterator begin() const;
    const_iterator end() const;
};
```

- The constructor gives the value of the root.
- `left()` and `right()` give an empty pointer when there is no child.
- The iterator needs `operator*`, the prefix `operator++` and `operator!=`. `operator*` returns a `const T&`.
- The iteration gives the values in ascending order.
- The tests use `std::unique_ptr` and do not include `<memory>`, so the header must include it.
