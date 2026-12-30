package wire

import (
	"crypto/sha256"
	"encoding/hex"
)

// V3VerificationEvidence describes the concrete verifier that accepted or
// rejected a V3 candidate. It is intentionally small and bounded by the V3
// service before crossing the wire.
type V3VerificationEvidence struct {
	Verifier   string `json:"verifier"`
	Command    string `json:"command,omitempty"`
	Status     string `json:"status"`
	ExitCode   *int   `json:"exit_code,omitempty"`
	DurationMs int    `json:"duration_ms,omitempty"`
	Stdout     string `json:"stdout,omitempty"`
	Stderr     string `json:"stderr,omitempty"`
}

var evidenceStrengthOrder = []string{"syntax", "runtime", "behavioral", "oracle"}

// StrongestStrength is the top of the evidence strength order.
func StrongestStrength() string {
	return evidenceStrengthOrder[len(evidenceStrengthOrder)-1]
}

// ContentSHA256 is the one hash function this side uses to name bytes. It
// matches contract.content_hash in the V3 service.
func ContentSHA256(s string) string {
	sum := sha256.Sum256([]byte(s))
	return hex.EncodeToString(sum[:])
}
