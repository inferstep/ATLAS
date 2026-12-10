// Run this loopback fixture to observe a client's display after a stream fails.
package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"os/signal"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/endpoint/testdata/streamfault"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func main() {
	if len(os.Args) != 2 || (os.Args[1] != "error" && os.Args[1] != "cut") {
		fmt.Fprintln(os.Stderr, "usage: serve error|cut")
		os.Exit(2)
	}
	engine := httptest.NewServer(streamfault.Engine(os.Args[1]))
	defer engine.Close()
	mux := http.NewServeMux()
	h := endpoint.ChatCompletions{
		ClientKey: func() string { return "fixture" }, EngineURL: engine.URL,
		Sessions: session.NewStore(session.Options{Disabled: true}),
	}
	h.Register(mux)
	server := httptest.NewServer(mux)
	defer server.Close()
	fmt.Println(server.URL + "/v1")
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt)
	<-stop
}
