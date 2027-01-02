package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"net/http"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
	"unicode/utf8"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/modeltext"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// B1. Switch off: a request with one pair gives a byte-equal body and writes no cut_reasoning log line.
func TestCutReasoningSwitchOffReturnsByteEqualBody(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	body := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "system", "content": "help"},
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": "first plan"},
			map[string]any{"role": "user", "content": limitRow},
		},
	})
	var fields chatFields
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatal(err)
	}
	var log bytes.Buffer
	handler := ChatCompletions{
		ReturnCutReasoning: false,
		Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
	}

	got, ok := handler.engineBody(context.Background(), "chatcmpl-off", &fields, body)

	if !ok {
		t.Fatalf("engineBody returned ok = false, want true")
	}
	if !bytes.Equal(got, body) {
		t.Errorf("engineBody returned\n%s\nwant byte-equal\n%s", got, body)
	}
	if strings.Contains(log.String(), "stage=cut_reasoning") {
		t.Errorf("log holds stage=cut_reasoning with switch off: %s", log.String())
	}
}

// B2. Switch on, one pair at the end: the user row holds client text, fixed line, then reasoning; no other message changes.
func TestCutReasoningOnePairAtEnd(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	reasoning := "step 1: check edge cases"
	body := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "system", "content": "help"},
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": nil, "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": limitRow},
		},
	})
	want := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "system", "content": "help"},
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": nil, "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": limitRow + "\n\n" + modeltext.CutReasoningLine + "\n" + reasoning},
		},
	})
	var fields chatFields
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatal(err)
	}
	var log bytes.Buffer
	handler := ChatCompletions{
		ReturnCutReasoning: true,
		Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
	}

	got, ok := handler.engineBody(context.Background(), "chatcmpl-one", &fields, body)

	if !ok {
		t.Fatalf("engineBody returned ok = false, want true")
	}
	if !bytes.Equal(got, want) {
		t.Errorf("engineBody returned\n%s\nwant\n%s", got, want)
	}
	if gotRow := textOf(fields.Messages[3].Content); gotRow != limitRow {
		t.Errorf("fields.Messages[3] changed to %q, want %q", gotRow, limitRow)
	}
}

// B3. Switch on, two pairs at the end: both user rows change, each with its own reasoning.
func TestCutReasoningTwoPairsAtEnd(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	firstReasoning := "first reasoning draft"
	secondReasoning := "second reasoning draft"
	body := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "system", "content": "help"},
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": firstReasoning},
			map[string]any{"role": "user", "content": limitRow},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": secondReasoning},
			map[string]any{"role": "user", "content": limitRow},
		},
	})
	want := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "system", "content": "help"},
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": firstReasoning},
			map[string]any{"role": "user", "content": limitRow + "\n\n" + modeltext.CutReasoningLine + "\n" + firstReasoning},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": secondReasoning},
			map[string]any{"role": "user", "content": limitRow + "\n\n" + modeltext.CutReasoningLine + "\n" + secondReasoning},
		},
	})
	var fields chatFields
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatal(err)
	}
	var log bytes.Buffer
	handler := ChatCompletions{
		ReturnCutReasoning: true,
		Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
	}

	got, ok := handler.engineBody(context.Background(), "chatcmpl-two", &fields, body)

	if !ok {
		t.Fatalf("engineBody returned ok = false, want true")
	}
	if !bytes.Equal(got, want) {
		t.Errorf("engineBody returned\n%s\nwant\n%s", got, want)
	}
}

// B4. Switch on, a pair not at the end (followed by a tool result or a user message): no change.
func TestCutReasoningPairNotAtEndIsUnchanged(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	cases := []struct {
		name     string
		messages []any
	}{
		{
			name: "followed by tool call and tool result",
			messages: []any{
				map[string]any{"role": "user", "content": "solve the exercise"},
				map[string]any{"role": "assistant", "content": "", "reasoning_content": "old reasoning"},
				map[string]any{"role": "user", "content": limitRow},
				map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
					map[string]any{"id": "call_1", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"a.go"}`}},
				}},
				map[string]any{"role": "tool", "tool_call_id": "call_1", "content": "package a\n"},
			},
		},
		{
			name: "followed by later user message",
			messages: []any{
				map[string]any{"role": "user", "content": "solve the exercise"},
				map[string]any{"role": "assistant", "content": "", "reasoning_content": "old reasoning"},
				map[string]any{"role": "user", "content": limitRow},
				map[string]any{"role": "user", "content": "also check empty input"},
			},
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			body := marshal(t, map[string]any{"model": "test-model", "messages": tc.messages})
			var fields chatFields
			if err := json.Unmarshal(body, &fields); err != nil {
				t.Fatal(err)
			}
			var log bytes.Buffer
			handler := ChatCompletions{
				ReturnCutReasoning: true,
				Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
			}

			got, ok := handler.engineBody(context.Background(), "chatcmpl-non-end", &fields, body)

			if !ok || !bytes.Equal(got, body) {
				t.Errorf("engineBody = (%s, %v), want unchanged body and true", got, ok)
			}
			if strings.Contains(log.String(), "stage=cut_reasoning") {
				t.Errorf("log holds stage=cut_reasoning: %s", log.String())
			}
		})
	}
}

// B5. Switch on, non-matching pairs produce no change.
func TestCutReasoningNonMatchingPairsAreUnchanged(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	cases := []struct {
		name      string
		assistant map[string]any
		user      map[string]any
	}{
		{
			name: "assistant has tool call",
			assistant: map[string]any{
				"role": "assistant", "content": "", "reasoning_content": "thinking",
				"tool_calls": []any{map[string]any{"id": "call_1", "type": "function", "function": map[string]any{"name": "read", "arguments": `{}`}}},
			},
			user: map[string]any{"role": "user", "content": limitRow},
		},
		{
			name:      "assistant has content",
			assistant: map[string]any{"role": "assistant", "content": "partial answer", "reasoning_content": "thinking"},
			user:      map[string]any{"role": "user", "content": limitRow},
		},
		{
			name:      "reasoning is empty",
			assistant: map[string]any{"role": "assistant", "content": "", "reasoning_content": ""},
			user:      map[string]any{"role": "user", "content": limitRow},
		},
		{
			name:      "user row has different text",
			assistant: map[string]any{"role": "assistant", "content": "", "reasoning_content": "thinking"},
			user:      map[string]any{"role": "user", "content": "please continue"},
		},
		{
			name:      "user row is second client row",
			assistant: map[string]any{"role": "assistant", "content": "", "reasoning_content": "thinking"},
			user:      map[string]any{"role": "user", "content": profiles.Compaction.ClientRows[1] + "."},
		},
		{
			name:      "user row is third client row",
			assistant: map[string]any{"role": "assistant", "content": "", "reasoning_content": "thinking"},
			user:      map[string]any{"role": "user", "content": profiles.Compaction.ClientRows[2] + " note"},
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			body := marshal(t, map[string]any{
				"model":    "test-model",
				"messages": []any{map[string]any{"role": "user", "content": "task"}, tc.assistant, tc.user},
			})
			var fields chatFields
			if err := json.Unmarshal(body, &fields); err != nil {
				t.Fatal(err)
			}
			var log bytes.Buffer
			handler := ChatCompletions{
				ReturnCutReasoning: true,
				Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
			}

			got, ok := handler.engineBody(context.Background(), "chatcmpl-nomatch", &fields, body)

			if !ok || !bytes.Equal(got, body) {
				t.Errorf("engineBody = (%s, %v), want unchanged body and true", got, ok)
			}
			if strings.Contains(log.String(), "stage=cut_reasoning") {
				t.Errorf("log holds stage=cut_reasoning: %s", log.String())
			}
		})
	}
}

// B6. Switch on, user content as a list of parts: the text part gets the added text.
func TestCutReasoningUserContentPartsList(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	reasoning := "reasoning for parts test"
	body := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": []any{map[string]any{"type": "text", "text": limitRow}}},
		},
	})
	want := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": []any{
				map[string]any{"type": "text", "text": limitRow + "\n\n" + modeltext.CutReasoningLine + "\n" + reasoning},
			}},
		},
	})
	var fields chatFields
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatal(err)
	}
	var log bytes.Buffer
	handler := ChatCompletions{
		ReturnCutReasoning: true,
		Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
	}

	got, ok := handler.engineBody(context.Background(), "chatcmpl-parts", &fields, body)

	if !ok {
		t.Fatalf("engineBody returned ok = false, want true")
	}
	if !bytes.Equal(got, want) {
		t.Errorf("engineBody returned\n%s\nwant\n%s", got, want)
	}
}

// B7. Switch on, a request that does not fit the mask budget with the added text is sent without the added text.
func TestCutReasoningDroppedWhenOverBudget(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	longReasoning := strings.Repeat("thinking step\n", 400)
	t.Run("with tool results that cannot fit after masking", func(t *testing.T) {
		engine, _ := startEngine(t, http.StatusOK, `{"choices":[]}`)
		body := marshal(t, map[string]any{
			"model": "test-model", "max_tokens": 4096,
			"tools": []any{map[string]any{"type": "function", "function": map[string]any{"name": "read"}}},
			"messages": []any{
				map[string]any{"role": "user", "content": "solve"},
				map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
					map[string]any{"id": "call_1", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"a.go"}`}},
				}},
				map[string]any{"role": "tool", "tool_call_id": "call_1", "content": "one line"},
				map[string]any{"role": "assistant", "content": "", "reasoning_content": longReasoning},
				map[string]any{"role": "user", "content": limitRow},
			},
		})
		var fields chatFields
		if err := json.Unmarshal(body, &fields); err != nil {
			t.Fatal(err)
		}
		var log bytes.Buffer
		// Budget is 4096 + len(body) + 500 - 4096 = len(body) + 500: base fits, base + longReasoning does not.
		handler := ChatCompletions{
			EngineURL:          engine.URL,
			Masking:            true,
			ReturnCutReasoning: true,
			ContextTokens:      4096 + len(body) + 500,
			OutputTokens:       4096,
			Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
		}

		got, ok := handler.engineBody(context.Background(), "chatcmpl-over-tool", &fields, body)

		if !ok || !bytes.Equal(got, body) {
			t.Errorf("engineBody returned ok=%v and changed body (len %d, want %d)", ok, len(got), len(body))
		}
		if strings.Contains(log.String(), "stage=cut_reasoning") {
			t.Errorf("log holds stage=cut_reasoning after budget fallback: %s", log.String())
		}
	})

	t.Run("without tool results when added text exceeds budget", func(t *testing.T) {
		engine, _ := startEngine(t, http.StatusOK, `{"choices":[]}`)
		body := marshal(t, map[string]any{
			"model": "test-model", "max_tokens": 4096,
			"tools": []any{map[string]any{"type": "function", "function": map[string]any{"name": "read"}}},
			"messages": []any{
				map[string]any{"role": "user", "content": "solve"},
				map[string]any{"role": "assistant", "content": "", "reasoning_content": longReasoning},
				map[string]any{"role": "user", "content": limitRow},
			},
		})
		var fields chatFields
		if err := json.Unmarshal(body, &fields); err != nil {
			t.Fatal(err)
		}
		var log bytes.Buffer
		handler := ChatCompletions{
			EngineURL:          engine.URL,
			Masking:            true,
			ReturnCutReasoning: true,
			ContextTokens:      4096 + len(body) + 500,
			OutputTokens:       4096,
			Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
		}

		got, ok := handler.engineBody(context.Background(), "chatcmpl-over-notool", &fields, body)

		if !ok || !bytes.Equal(got, body) {
			t.Errorf("engineBody returned ok=%v and changed body (len %d, want %d)", ok, len(got), len(body))
		}
		if strings.Contains(log.String(), "stage=cut_reasoning") {
			t.Errorf("log holds stage=cut_reasoning after budget fallback: %s", log.String())
		}
	})
}

// B8. Handler test with fake engine in both switch positions: checks engine body and unchanged stored session.
func TestCutReasoningHandlerSwitchAndSessionUnchanged(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	reasoning := "reasoning kept only for the engine"
	requestBody := marshal(t, map[string]any{
		"model": "test-model", "max_tokens": 4096,
		"tools": []any{map[string]any{"type": "function", "function": map[string]any{"name": "read"}}},
		"messages": []any{
			map[string]any{"role": "system", "content": "help"},
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": limitRow},
		},
	})
	wantOnBody := marshal(t, map[string]any{
		"model": "test-model", "max_tokens": 4096,
		"tools": []any{map[string]any{"type": "function", "function": map[string]any{"name": "read"}}},
		"messages": []any{
			map[string]any{"role": "system", "content": "help"},
			map[string]any{"role": "user", "content": "solve the exercise"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": limitRow + "\n\n" + modeltext.CutReasoningLine + "\n" + reasoning},
		},
	})
	var original openai.Request
	if err := json.Unmarshal(requestBody, &original); err != nil {
		t.Fatal(err)
	}

	for _, tc := range []struct {
		name       string
		switchOn   bool
		wantEngine []byte
	}{
		{"off", false, requestBody},
		{"on", true, wantOnBody},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[{"message":{"role":"assistant","content":"done"}}]}`)
			dir := t.TempDir()
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey:          func() string { return "client" },
				EngineURL:          engine.URL,
				Masking:            true,
				ReturnCutReasoning: tc.switchOn,
				ContextTokens:      32768,
				OutputTokens:       4096,
				Sessions:           session.NewStore(session.Options{DataDir: dir, Compaction: profiles.Compaction}),
				Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
			})

			resp, _ := postChat(t, server, "Bearer client", requestBody)
			if resp.StatusCode != http.StatusOK {
				t.Fatalf("status = %d, want 200", resp.StatusCode)
			}
			if sent := <-chats; !bytes.Equal(sent, tc.wantEngine) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, tc.wantEngine)
			}
			storedPath := filepath.Join(dir, "sessions", session.Identify("", http.Header{}, original.Messages).String(), "messages")
			if got := storedMessages(t, storedPath); !reflect.DeepEqual(got, original.Messages) {
				t.Errorf("stored session messages = %+v, want unchanged %+v", got, original.Messages)
			}
		})
	}
}

// B9. The log line of A7 passes through logsafe.Writer with stage, request_id, pairs, added_chars and no reasoning text.
func TestCutReasoningLogThroughLogsafeWriter(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	reasoning := "SECRET_REASONING_TEXT_DO_NOT_LOG"
	body := marshal(t, map[string]any{
		"model": "test-model",
		"messages": []any{
			map[string]any{"role": "user", "content": "solve"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": limitRow},
		},
	})
	var fields chatFields
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatal(err)
	}
	var log bytes.Buffer
	handler := ChatCompletions{
		ReturnCutReasoning: true,
		Logger:             slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
	}

	_, ok := handler.engineBody(context.Background(), "chatcmpl-log-1", &fields, body)
	if !ok {
		t.Fatalf("engineBody returned ok = false, want true")
	}

	line := log.String()
	wantChars := utf8.RuneCountInString("\n\n" + modeltext.CutReasoningLine + "\n" + reasoning)
	for _, needle := range []string{
		"stage=cut_reasoning",
		"request_id=chatcmpl-log-1",
		"pairs=1",
		fmt.Sprintf("added_chars=%d", wantChars),
	} {
		if !strings.Contains(line, needle) {
			t.Errorf("log line %q missing %q", line, needle)
		}
	}
	if strings.Contains(line, reasoning) || strings.Contains(line, "SECRET_REASONING") {
		t.Errorf("log line leaked reasoning text: %q", line)
	}
}

// A6. Masking runs after cut reasoning is added, so masking counts the added text and keeps it when masking fits.
func TestCutReasoningIncludedInMaskTokenCount(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	reasoning := strings.Repeat("reasoning ", 60)
	oldResult := strings.Repeat("old line\n", 120)
	body := marshal(t, map[string]any{
		"model": "test-model", "max_tokens": 4096,
		"tools": []any{map[string]any{"type": "function", "function": map[string]any{"name": "read"}}},
		"messages": []any{
			map[string]any{"role": "user", "content": "solve"},
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
				map[string]any{"id": "call_1", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"a.go"}`}},
			}},
			map[string]any{"role": "tool", "tool_call_id": "call_1", "content": oldResult},
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
				map[string]any{"id": "call_2", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"b.go"}`}},
			}},
			map[string]any{"role": "tool", "tool_call_id": "call_2", "content": "b\n"},
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
				map[string]any{"id": "call_3", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"c.go"}`}},
			}},
			map[string]any{"role": "tool", "tool_call_id": "call_3", "content": "c\n"},
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
				map[string]any{"id": "call_4", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"d.go"}`}},
			}},
			map[string]any{"role": "tool", "tool_call_id": "call_4", "content": "d\n"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": reasoning},
			map[string]any{"role": "user", "content": limitRow},
		},
	})
	var fields chatFields
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatal(err)
	}
	engine, _ := startEngine(t, http.StatusOK, `{"choices":[]}`)
	var log bytes.Buffer
	// Budget fits base and fits the masked request with added reasoning, but not unmasked base + added reasoning.
	handler := ChatCompletions{
		EngineURL:          engine.URL,
		Masking:            true,
		ReturnCutReasoning: true,
		ContextTokens:      4096 + len(body) + 100,
		OutputTokens:       4096,
		Logger:             slog.New(slog.NewJSONHandler(logsafe.Writer{W: &log}, nil)),
	}

	got, ok := handler.engineBody(context.Background(), "chatcmpl-mask-fit", &fields, body)

	if !ok {
		t.Fatalf("engineBody returned ok = false, want true")
	}
	if !bytes.Contains(got, []byte(modeltext.CutReasoningLine)) {
		t.Errorf("engine body missing added cut reasoning after masking fit: %s", got)
	}
	if !bytes.Contains(got, []byte("[result removed: read of a.go, 120 lines]")) {
		t.Errorf("engine body did not mask old tool result: %s", got)
	}
	records := maskRecords(t, &log)
	if len(records) != 1 || records[0].Outcome != "overflow_masked" || records[0].Original <= len(body) {
		t.Errorf("mask records = %+v, want outcome=overflow_masked with original > %d", records, len(body))
	}
}

// One request with one form repair sends two engine bodies. Each body gets the cut reasoning and writes its own log line.
func TestCutReasoningLogLineForEachEngineBody(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	request := wireJSON(t, map[string]any{
		"tools": json.RawMessage(repairTools), "max_completion_tokens": 50,
		"messages": []any{
			map[string]any{"role": "user", "content": "private task"},
			map[string]any{"role": "assistant", "content": "", "reasoning_content": "cut reasoning"},
			map[string]any{"role": "user", "content": limitRow},
		},
	})
	// The first engine reply holds a cut tool call. The second reply is the repair that passes.
	x := switchedRoute(t, ChatCompletions{FormChecks: true, ReturnCutReasoning: true}, func(call int, _ *http.Request) (*http.Response, error) {
		msg, finish := repairMessage(cutArgs), "length"
		if call == 2 {
			msg, finish = repairMessage(fixedArgs), "tool_calls"
		}
		return wireResponse(200, engineWire(t, msg, finish, openai.Usage{CompletionTokens: 5}, false)), nil
	})

	response := x.post(request)

	if response.Code != http.StatusOK || len(x.generations) != 2 {
		t.Fatalf("status %d, engine bodies %d, want 200 and 2", response.Code, len(x.generations))
	}
	for i, body := range x.generations {
		if got := strings.Count(string(body), modeltext.CutReasoningLine); got != 1 {
			t.Errorf("engine body %d holds the cut reasoning line %d times, want 1", i+1, got)
		}
	}
	if lines := strings.Count(x.log.String(), `"stage":"cut_reasoning"`); lines != 2 {
		t.Errorf("stage=cut_reasoning lines = %d, want 2: one for each engine body", lines)
	}
}
