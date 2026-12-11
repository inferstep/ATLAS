// Run with an empty, private output folder and a client in a toy workspace.
package main

import (
	"context"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/http/httptest"
	"os"
	"os/signal"
	"path/filepath"

	"github.com/itigges22/atlas-proxy/internal/conformance/managed"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

func main() {
	if len(os.Args) != 2 {
		log.Fatal("usage: observe OUTPUT_DIRECTORY")
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /v1/models", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		if _, err := fmt.Fprint(w, `{"object":"list","data":[{"id":"test-model","object":"model","owned_by":"fixture"}]}`); err != nil {
			log.Print(err)
		}
	})
	mux.HandleFunc("POST /v1/chat/completions", func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		f, err := os.CreateTemp(os.Args[1], "request-*.json")
		if err != nil {
			log.Fatal(err)
		}
		if _, err := f.Write(body); err != nil {
			log.Fatal(err)
		}
		if err := f.Close(); err != nil {
			log.Fatal(err)
		}
		log.Printf("received %s", filepath.Base(f.Name()))
		err = managed.Write(r.Context(), w, body, func(context.Context) (openai.SelectedReply, error) {
			return managed.TextReply(), nil
		})
		if err != nil {
			log.Print(err)
		}
	})
	server := httptest.NewServer(mux)
	defer server.Close()
	fmt.Println(server.URL + "/v1")
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	<-ctx.Done()
}
