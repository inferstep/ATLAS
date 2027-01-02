#!/bin/bash
set -euo pipefail

# ATLAS Installation Verifier
# Checks all services are running and healthy

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/config.sh"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

PASSED=0
FAILED=0
WARNINGS=0

# Note: setup_kubeconfig is defined in lib/config.sh and called during load_config

check_pass() {
    echo -e "  ${GREEN}✓${NC} $1"
    PASSED=$((PASSED + 1))
}

check_fail() {
    echo -e "  ${RED}✗${NC} $1"
    FAILED=$((FAILED + 1))
}

check_warn() {
    echo -e "  ${YELLOW}!${NC} $1"
    WARNINGS=$((WARNINGS + 1))
}

# Service health check
check_service() {
    local name="$1"
    local url="$2"
    local timeout="${3:-$ATLAS_HEALTH_CHECK_TIMEOUT}"

    if curl -sf --max-time "$timeout" "$url" > /dev/null 2>&1; then
        check_pass "$name is healthy"
    else
        check_fail "$name is not responding at $url"
    fi
    return 0
}

# Pod status check
check_pod() {
    local name="$1"

    local status
    status=$(kubectl get pods -n "$ATLAS_NAMESPACE" -l app="$name" -o jsonpath='{.items[0].status.phase}' 2>/dev/null || echo "")

    if [[ "$status" == "Running" ]]; then
        check_pass "$name pod is Running"
    else
        check_fail "$name pod status: ${status:-NotFound}"
    fi
    return 0
}

# GPU check. ATLAS ships four backends (cuda, rocm, vulkan, metal) and
# `atlas tier` detects NVIDIA, AMD, and Apple GPUs, so an NVIDIA-only probe
# used to hard-fail a perfectly good AMD, Vulkan, or CPU-only install.
check_gpu() {
    local found=false

    if nvidia-smi > /dev/null 2>&1; then
        found=true
        check_pass "NVIDIA GPU: $(nvidia-smi --query-gpu=name,memory.total \
            --format=csv,noheader | head -1)"
        if grep -q "nvidia.com/gpu" <<< "$(kubectl get nodes -o json)"; then
            check_pass "GPU advertised in Kubernetes (nvidia.com/gpu)"
        else
            check_warn "GPU not advertised in Kubernetes (may still work)"
        fi
    fi

    if rocm-smi --showproductname > /dev/null 2>&1; then
        found=true
        check_pass "AMD GPU detected (rocm-smi)"
        if grep -q "amd.com/gpu" <<< "$(kubectl get nodes -o json)"; then
            check_pass "GPU advertised in Kubernetes (amd.com/gpu)"
        else
            check_warn "GPU not advertised in Kubernetes (may still work)"
        fi
    fi

    if [[ "$(uname -s)" == "Darwin" ]] \
        && system_profiler SPDisplaysDataType > /dev/null 2>&1; then
        found=true
        check_pass "Apple GPU detected (Metal hybrid path)"
    fi

    if [[ "$found" == false ]]; then
        # No vendor CLI. Vulkan (lavapipe) and CPU-only are supported
        # deployments, so this is a warning, not a failure.
        check_warn "No GPU detected — CPU/Vulkan fallback only (inference will be slow)"
    fi
}

# Model check
check_models() {
    if [[ -f "$ATLAS_MODELS_DIR/default.gguf" ]] || [[ -f "$ATLAS_MODELS_DIR/$ATLAS_MAIN_MODEL" ]]; then
        check_pass "Main model found"
    else
        check_fail "Main model not found in $ATLAS_MODELS_DIR"
    fi

    if [[ "$ATLAS_ENABLE_SPECULATIVE" == "true" ]] && [[ -n "$ATLAS_DRAFT_MODEL" ]]; then
        if [[ -f "$ATLAS_MODELS_DIR/$ATLAS_DRAFT_MODEL" ]]; then
            check_pass "Draft model found (speculative decoding enabled)"
        else
            check_warn "Draft model not found (speculative decoding disabled)"
        fi
    fi
}

# Passes when a request gets the expected HTTP status. key_name names a key of
# the Secret atlas-secrets, or is "" for no key. The key goes to curl in a config
# on standard input, so it is never in an argument or in the output.
check_status() {
    local name="$1" expected="$2" key_name="$3"
    shift 3
    local config="" status key
    if [[ -n "$key_name" ]]; then
        key=$(kubectl get secret atlas-secrets -n "$ATLAS_NAMESPACE" -o jsonpath="{.data.$key_name}" 2>/dev/null \
            | base64 -d) || true
        config="header = \"Authorization: Bearer $key\""
    fi
    status=$(curl -s -o /dev/null -w '%{http_code}' -K - "$@" <<< "$config" || true)
    if [[ "$status" == "$expected" ]]; then
        check_pass "$name: HTTP $status"
    else
        check_fail "$name: HTTP $status, expected $expected"
    fi
}

# LLM inference test. llama-server checks the service token on each route but /health.
check_llm_inference() {
    local url="http://localhost:${ATLAS_LLAMA_NODEPORT}/v1/chat/completions"
    local body='{"messages":[{"role":"user","content":"Say hello"}],"max_tokens":10}'
    check_status "LLM inference with the service token" 200 service-token \
        --max-time "$ATLAS_LLM_TIMEOUT" -H "Content-Type: application/json" -d "$body" "$url"
    check_status "LLM inference with no token" 401 "" \
        --max-time "$ATLAS_HEALTH_CHECK_TIMEOUT" -H "Content-Type: application/json" -d "$body" "$url"
}

# atlas-endpoint: its pod, its health and its check of the client key.
check_endpoint() {
    local base="http://localhost:${ATLAS_PROXY_NODEPORT}"
    echo ""
    echo "Endpoint:"
    check_pod "atlas-endpoint"
    check_service "atlas-endpoint" "$base/health" "$ATLAS_HEALTH_CHECK_TIMEOUT"
    check_status "atlas-endpoint /v1/models with the key" 200 endpoint-key \
        --max-time "$ATLAS_HEALTH_CHECK_TIMEOUT" "$base/v1/models"
    check_status "atlas-endpoint /v1/models with no key" 401 "" \
        --max-time "$ATLAS_HEALTH_CHECK_TIMEOUT" "$base/v1/models"
}

# Ends the script when there is no kubeconfig or no cluster, because each later check needs both.
check_cluster() {
    # Check kubeconfig
    echo "Kubernetes Cluster:"
    if [[ -z "${KUBECONFIG:-}" ]]; then
        check_fail "No kubeconfig found"
        echo ""
        echo -e "${YELLOW}NOTE:${NC} Could not find a kubeconfig file."
        echo ""
        echo "Tried locations:"
        echo "  - \$KUBECONFIG environment variable"
        echo "  - \$ATLAS_KUBECONFIG from atlas.conf (${ATLAS_KUBECONFIG:-not set})"
        echo "  - ~/.kube/config"
        echo "  - /etc/rancher/k3s/k3s.yaml"
        echo ""
        echo "Solutions:"
        echo "  1. Set KUBECONFIG: export KUBECONFIG=~/.kube/config"
        echo "  2. Copy K3s config: sudo cp /etc/rancher/k3s/k3s.yaml ~/.kube/config"
        echo "                      sudo chown \$(id -u):\$(id -g) ~/.kube/config"
        echo "  3. Set ATLAS_KUBECONFIG in atlas.conf"
        echo "  4. Run as root: sudo ./scripts/install/verify-install.sh"
        echo ""
        exit 1
    fi

    check_pass "Using kubeconfig: $KUBECONFIG"

    # Try to connect
    if kubectl cluster-info > /dev/null 2>&1; then
        check_pass "Cluster is accessible"
    else
        check_fail "Cannot connect to cluster"
        echo ""
        echo -e "${YELLOW}NOTE:${NC} Found kubeconfig at $KUBECONFIG but cannot connect."
        echo ""
        echo "Possible causes:"
        echo "  - K3s/Kubernetes is not running: sudo systemctl status k3s"
        echo "  - Kubeconfig has wrong permissions: ls -la $KUBECONFIG"
        echo "  - Cluster address is incorrect in kubeconfig"
        echo ""
        echo "Try:"
        echo "  - Check K3s status: sudo systemctl status k3s"
        echo "  - Test manually: kubectl get nodes"
        echo "  - Check kubeconfig: cat $KUBECONFIG | head -20"
        echo ""
        exit 1
    fi
}

main() {
    echo "=========================================="
    echo "  ATLAS Installation Verifier"
    echo "=========================================="
    echo ""
    echo "Configuration:"
    echo "  Namespace:   $ATLAS_NAMESPACE"
    echo "  Models dir:  $ATLAS_MODELS_DIR"
    echo ""

    check_cluster

    # GPU checks
    echo ""
    echo "GPU:"
    check_gpu

    # Model checks
    echo ""
    echo "Models:"
    check_models

    # Pod status - using actual app labels from manifests
    echo ""
    echo "Pod Status:"
    check_pod "llama-server"
    check_pod "v3-service"

    # Service health endpoints - using NodePort values from config
    echo ""
    echo "Service Health:"
    check_service "llama-server"   "http://localhost:${ATLAS_LLAMA_NODEPORT}/health"  "$ATLAS_HEALTH_CHECK_TIMEOUT"
    check_service "v3-service"     "http://localhost:${ATLAS_V3_NODEPORT}/health"     "$ATLAS_HEALTH_CHECK_TIMEOUT"

    # Functional checks
    echo ""
    echo "Functional Tests:"
    check_llm_inference
    check_endpoint

    # Summary
    echo ""
    echo "=========================================="
    echo "  Verification Summary"
    echo "=========================================="
    echo ""
    echo -e "  ${GREEN}Passed:${NC}   $PASSED"
    echo -e "  ${RED}Failed:${NC}   $FAILED"
    echo -e "  ${YELLOW}Warnings:${NC} $WARNINGS"
    echo ""

    if [[ $FAILED -gt 0 ]]; then
        echo -e "${RED}VERIFICATION FAILED${NC}"
        echo "Check failed items above and review logs:"
        echo "  kubectl logs -n $ATLAS_NAMESPACE -l app=<service-name>"
        exit 1
    elif [[ $WARNINGS -gt 0 ]]; then
        echo -e "${YELLOW}VERIFICATION PASSED WITH WARNINGS${NC}"
        exit 0
    else
        echo -e "${GREEN}VERIFICATION PASSED${NC}"
        exit 0
    fi
}

main "$@"
