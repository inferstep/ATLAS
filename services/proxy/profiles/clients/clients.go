// Package clients embeds the client profiles. Only the data files name a client.
package clients

import "embed"

// Files holds each profile as one JSON file. The text files are long prompts that a profile names.
//
//go:embed *.json *.txt
var Files embed.FS
