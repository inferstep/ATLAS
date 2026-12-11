// Package profiles contains recorded client prompts for the endpoint.
package profiles

import _ "embed"

// TitlePrompt is the complete system message from the version 2.2.7 client profile.
//
//go:embed title-2.2.7.txt
var TitlePrompt string
