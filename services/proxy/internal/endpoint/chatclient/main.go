// Serve the registered endpoint in front of the command test's engine.
package main

import (
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func main() {
	mux := http.NewServeMux()
	handler := endpoint.ChatCompletions{
		ClientKey: func() string { return "test-client-key" }, EngineURL: os.Args[1],
		// The store saves the record under HOME. The command test gives a temporary HOME.
		Sessions: session.NewStore(session.Options{}), SaveEngineRequests: true,
	}
	handler.Register(mux)
	server := httptest.NewServer(mux)
	defer server.Close()
	fmt.Println(server.URL)
	_, _ = io.Copy(io.Discard, os.Stdin) // The test closes stdin to stop the server.
}
