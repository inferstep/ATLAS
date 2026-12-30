# Interface that the tests use

The errors are `BufferIOException` with these exact messages:

- `read` on an empty buffer: `Tried to read from empty buffer`
- `write` on a full buffer: `Tried to write to full buffer`
