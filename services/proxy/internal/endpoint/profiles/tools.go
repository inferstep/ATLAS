package profiles

import (
	"fmt"

	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/profiles/clients"
)

// Tools holds the tools of the one client profile that has tools.
var Tools = shippedTools()

// shippedTools reads files that are a part of the program, so an error is a fault of the build.
func shippedTools() toolmap.Map {
	maps, err := toolmap.Load(clients.Files)
	if err != nil {
		panic(err)
	}
	if len(maps) != 1 {
		panic(fmt.Sprintf("%d client profiles have tools, want 1", len(maps)))
	}
	return maps[0]
}
