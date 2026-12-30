# Interface that the tests use

The tests include `gigasecond.h` and use this function in the namespace `gigasecond`:

```cpp
boost::posix_time::ptime advance(const boost::posix_time::ptime& start);
```

The type comes from the header `boost/date_time/posix_time/posix_time.hpp` of the Boost library.
Boost date_time is installed, and `CMakeLists.txt` links it. This exercise permits Boost date_time in addition to the standard library.
