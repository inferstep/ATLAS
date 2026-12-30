# Interface that the tests use

The tests include `complex_numbers.h` and use this class in the namespace `complex_numbers`:

```cpp
class Complex {
   public:
    Complex(double real, double imaginary);

    double real() const;
    double imag() const;
    double abs() const;
    Complex conj() const;
    Complex exp() const;
};
```

The tests use the operators `+`, `-`, `*` and `/` with these operands. Each operator returns a `Complex`:

```cpp
Complex operator+(const Complex& left, const Complex& right);
Complex operator+(const Complex& left, double right);
Complex operator+(double left, const Complex& right);

Complex operator-(const Complex& left, const Complex& right);
Complex operator-(const Complex& left, double right);
Complex operator-(double left, const Complex& right);

Complex operator*(const Complex& left, const Complex& right);
Complex operator*(const Complex& left, double right);
Complex operator*(double left, const Complex& right);

Complex operator/(const Complex& left, const Complex& right);
Complex operator/(const Complex& left, double right);
Complex operator/(double left, const Complex& right);
```
