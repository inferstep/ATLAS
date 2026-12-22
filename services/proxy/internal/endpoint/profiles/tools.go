package profiles

import (
	"fmt"

	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/profiles/clients"
)

// Client is the one client profile that has tools.
var Client = shippedClient()

// Tools holds the tools of Client.
var Tools = Client.Tools

// shippedClient reads files that are a part of the program, so an error is a fault of the build.
func shippedClient() toolmap.Client {
	loaded, err := toolmap.Load(clients.Files)
	if err != nil {
		panic(err)
	}
	if len(loaded) != 1 {
		panic(fmt.Sprintf("%d client profiles have tools, want 1", len(loaded)))
	}
	return loaded[0]
}
