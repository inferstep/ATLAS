// Package clients embeds the client profiles. Only the data files name a client.
package clients

import "embed"

// Files holds each profile as one JSON file.
//
//go:embed *.json
var Files embed.FS
