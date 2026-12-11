package profiles

import _ "embed"

// SessionHeader names the header that the version 2.2.7 client sends with one value for each session.
// The value stays the same after the client compacts the session (docs/reports/4.0/client-compaction.md).
//
//go:embed session-header-2.2.7.txt
var SessionHeader string
