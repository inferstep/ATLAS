package endpoint

import (
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
)

func TestKeyedRoutesRefuseAMissingOrWrongKey(t *testing.T) {
	var engineCalls atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { engineCalls.Add(1) }))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client-key" }, EngineURL: engine.URL, EngineKey: "service-token",
	})

	for _, route := range []string{"POST /v1/chat/completions", "GET /v1/models", "GET /events"} {
		for _, auth := range []string{"", "Bearer wrong-key", "Bearer service-token"} {
			method, path, _ := strings.Cut(route, " ")
			req, err := http.NewRequest(method, server.URL+path, strings.NewReader("{}"))
			if err != nil {
				t.Fatal(err)
			}
			if auth != "" {
				req.Header.Set("Authorization", auth)
			}
			resp, err := server.Client().Do(req)
			if err != nil {
				t.Fatal(err)
			}
			body, _ := io.ReadAll(resp.Body)
			resp.Body.Close()
			checkEndpointError(t, resp, string(body), http.StatusUnauthorized, "authentication_error",
				"The API key is missing or wrong. Run `atlas key` to see the key.")
		}
	}
	if engineCalls.Load() != 0 {
		t.Errorf("the engine received %d requests, want 0", engineCalls.Load())
	}
}

func TestOpenRoutesNeedNoKey(t *testing.T) {
	var engineHealth atomic.Int32
	engineHealth.Store(http.StatusOK)
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/health" {
			t.Errorf("engine received %s %s", r.Method, r.URL)
		}
		w.WriteHeader(int(engineHealth.Load()))
	}))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client-key" }, EngineURL: engine.URL})

	for _, path := range []string{"/health", "/ready", "/version"} {
		resp, err := server.Client().Get(server.URL + path)
		if err != nil {
			t.Fatal(err)
		}
		resp.Body.Close()
		if resp.StatusCode != http.StatusOK {
			t.Errorf("GET %s without a key: %s, want 200", path, resp.Status)
		}
	}

	engineHealth.Store(http.StatusServiceUnavailable)
	resp, err := server.Client().Get(server.URL + "/ready")
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != http.StatusServiceUnavailable {
		t.Errorf("GET /ready while the engine is not ready: %s, want 503", resp.Status)
	}
}

func TestModelsGiveTheEngineModelAndSlotWindow(t *testing.T) {
	var slotWindow atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer service-token" {
			t.Errorf("engine received %s without the service token", r.URL)
		}
		switch r.URL.Path {
		case "/v1/models":
			io.WriteString(w, `{"object":"list","data":[{"id":"engine-model","object":"model"}]}`)
		case "/props":
			fmt.Fprintf(w, `{"default_generation_settings":{"n_ctx":%d},"total_slots":1}`, slotWindow.Load())
		default:
			t.Errorf("engine received %s %s", r.Method, r.URL)
		}
	}))
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client-key" }, EngineURL: engine.URL, EngineKey: "service-token",
	})
	get := func() (*http.Response, string) {
		req, err := http.NewRequest(http.MethodGet, server.URL+"/v1/models", nil)
		if err != nil {
			t.Fatal(err)
		}
		req.Header.Set("Authorization", "Bearer client-key")
		resp, err := server.Client().Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer resp.Body.Close()
		body, _ := io.ReadAll(resp.Body)
		return resp, string(body)
	}

	for _, window := range []int32{32768, 16384} {
		slotWindow.Store(window)
		resp, body := get()
		want := fmt.Sprintf(`{"data":[{"id":"engine-model","meta":{"n_ctx":%d},"object":"model","owned_by":"atlas"}],"object":"list"}`+"\n", window)
		if resp.StatusCode != http.StatusOK || body != want {
			t.Errorf("GET /v1/models: %s %s, want 200 %s", resp.Status, body, want)
		}
	}

	engine.Close()
	resp, body := get()
	checkEndpointError(t, resp, body, http.StatusBadGateway, "server_error", "The engine is unavailable.")
}
