# Interface that the tests use

- `add(name, grade)` adds a student. When the student is already in the school, the student moves to the new grade.
- `roster()` returns an object. Each key is a grade that has students, and each value is a sorted list of names, for example `{ 8: ['Nora', 'Tom'] }`.
- `grade(number)` returns the sorted list of the names in that grade. The list is empty when the grade has no students.
- The results of `roster()` and `grade()` are copies. A change of a result does not change the school.
