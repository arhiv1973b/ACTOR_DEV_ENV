#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="$REPO_ROOT/neurohub-hash-graph"

MATRIX_LOCALES="${MATRIX_LOCALES:-0}"
for arg in "$@"; do
  case "$arg" in
    --matrix-locales)
      MATRIX_LOCALES="1"
      ;;
    *)
      echo "ERROR: unknown argument: $arg" >&2
      exit 2
      ;;
  esac
done

SCRIPTS=(
  "$TARGET_DIR/hash-graph.sh"
  "$TARGET_DIR/action-chain.sh"
  "$TARGET_DIR/record-audit-link.sh"
  "$TARGET_DIR/verify-audit-link.sh"
  "$TARGET_DIR/sign-hash-graph.sh"
  "$TARGET_DIR/verify-hash-graph.sh"
  "$TARGET_DIR/verify-snapshot.sh"
  "$TARGET_DIR/rotational-memory.sh"
  "$TARGET_DIR/tests/test-hash-graph.sh"
  "$TARGET_DIR/tests/test-rotational-memory.sh"
)

SUMMARY_ROWS=()
SUMMARY_FAILED=0

record_locale_result() {
  local loc_name="$1"
  local loc_rc="$2"
  local loc_artifacts="$3"
  local loc_status="OK"

  if [[ "$loc_rc" -ne 0 ]]; then
    loc_status="FAILED"
    SUMMARY_FAILED=$((SUMMARY_FAILED + 1))
  fi

  SUMMARY_ROWS+=("locale=${loc_name} status=${loc_status} rc=${loc_rc} artifacts=${loc_artifacts}")
}

print_locale_summary() {
  echo "=========================================="
  echo "=== LOCALE VERIFICATION SUMMARY ==="
  local row
  for row in "${SUMMARY_ROWS[@]}"; do
    echo " - $row"
  done
  echo "failed_locales=${SUMMARY_FAILED}"
}

run_locale_pass() {
  local locale_val="$1"
  local artifact_root="$2"

  export LC_ALL="$locale_val"
  export LANG="$locale_val"

  echo "=========================================="
  echo "=== LOCAL CI DIAGNOSTICS (locale=$locale_val) ==="
  echo "repo_root=$REPO_ROOT"
  echo "target_dir=$TARGET_DIR"
  echo "artifact_root=$artifact_root"
  echo "lc_all=${LC_ALL:-unset}"
  echo "lang=${LANG:-unset}"
  bash --version | head -n 1
  python3 --version 2>&1 || true
  jq --version 2>&1 || true
  openssl version 2>&1 || true
  sha256sum --version 2>&1 | head -n 1 || true

  echo "=== 1. DEPENDENCY CHECK ==="
  for cmd in bash python3 jq openssl sha256sum find git awk grep; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
      echo "ERROR: missing required dependency: $cmd" >&2
      return 2
    fi
  done
  echo "DEPENDENCIES CHECK: OK"

  echo "=== 2. BASH SYNTAX CHECK (bash -n) ==="
  for script in "${SCRIPTS[@]}"; do
    [[ -f "$script" ]] && bash -n "$script"
  done
  echo "BASH SYNTAX CHECK: OK"

  echo "=== 3. LINE LIMITS AND SHELL SCRIPT STRUCTURE CHECK ==="
  local max_lines="${MAX_SCRIPT_LINES:-1200}"
  if ! [[ "$max_lines" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: MAX_SCRIPT_LINES must be a positive integer" >&2
    return 1
  fi
  local violations=0
  for script in "${SCRIPTS[@]}"; do
    if [[ ! -f "$script" ]]; then
      echo "ERROR: missing required script: $script" >&2
      violations=$((violations + 1))
      continue
    fi
    local line_count shebang
    line_count="$(awk 'END {print NR}' "$script")"
    shebang="$(head -n 1 "$script")"
    if (( line_count > max_lines )); then
      echo "ERROR: $script exceeds line limit ($line_count > $max_lines)" >&2
      violations=$((violations + 1))
    fi
    case "$shebang" in
      "#!/usr/bin/env bash")
        if ! grep -Eq '^[[:space:]]*set -euo pipefail([[:space:]]|$)' "$script"; then
          echo "ERROR: missing Bash strict mode in $script" >&2
          violations=$((violations + 1))
        fi
        ;;
      "#!/usr/bin/env sh")
        if ! grep -Eq '^[[:space:]]*set -eu([[:space:]]|$)' "$script"; then
          echo "ERROR: missing POSIX sh strict mode in $script" >&2
          violations=$((violations + 1))
        fi
        ;;
      *)
        echo "ERROR: invalid shebang in $script: $shebang" >&2
        violations=$((violations + 1))
        ;;
    esac
  done
  if (( violations > 0 )); then
    echo "SHELL STRUCTURE CHECK: FAILED ($violations violations)" >&2
    return 1
  fi
  echo "LINE LIMIT AND STRUCTURE CHECK: OK (max_lines=$max_lines)"

  echo "=== 4. CRLF AND YAML CHECK ==="
  local crlf_count=0
  for script in "${SCRIPTS[@]}"; do
    if [[ -f "$script" ]] && grep -q $'\r' "$script"; then
      echo "ERROR: CRLF detected in $script" >&2
      crlf_count=$((crlf_count + 1))
    fi
  done
  [[ "$crlf_count" -eq 0 ]]

  python3 -c '
import pathlib, sys
try:
    import yaml
except ImportError:
    yaml = None

target = pathlib.Path(sys.argv[1])
yaml_files = list(target.rglob("*.yml")) + list(target.rglob("*.yaml"))
for yf in sorted(set(yaml_files)):
    raw = yf.read_bytes()
    if b"\r\n" in raw:
        print(f"ERROR: CRLF detected in YAML: {yf}", file=sys.stderr)
        sys.exit(1)
    if yaml is not None:
        list(yaml.safe_load_all(raw.decode("utf-8")))
    else:
        text = raw.decode("utf-8")
        assert text.strip(), f"Empty YAML file: {yf}"
print("CRLF AND YAML CHECK: OK")
' "$TARGET_DIR"

  echo "=== 5. JSON MANIFESTS INTEGRITY CHECK ==="
  local json_count=0
  while IFS= read -r -d '' jf; do
    json_count=$((json_count + 1))
    jq empty "$jf"
    case "$(basename "$jf")" in
      *.manifest.json|active_checkpoint.json)
        jq -e 'type == "object" and (.rotation_id | type == "string") and (.state_version | type == "string")' "$jf" >/dev/null
        ;;
      deployment-manifest.json)
        jq -e 'type == "object"' "$jf" >/dev/null
        ;;
    esac
  done < <(find "$TARGET_DIR" -name "*.json" -not -path "*/ci-artifacts/*" -print0)
  echo "JSON INTEGRITY CHECK: OK (files_checked=$json_count)"

  echo "=== 6. EXECUTABLE PERMISSIONS CHECK ==="
  local missing_exec=0
  for script in "${SCRIPTS[@]}"; do
    if [[ -f "$script" ]] && [[ ! -x "$script" ]]; then
      echo "ERROR: script is not executable: $script" >&2
      missing_exec=$((missing_exec + 1))
    fi
  done
  [[ "$missing_exec" -eq 0 ]]
  echo "EXECUTABLE PERMISSIONS CHECK: OK"

  echo "=== 7. ED25519 AND ISO-8601 VERIFICATION ==="
  local tmp_dir
  tmp_dir="$(mktemp -d)"

  openssl genpkey -algorithm Ed25519 -out "$tmp_dir/ed25519_priv.pem" >/dev/null 2>&1
  openssl pkey -in "$tmp_dir/ed25519_priv.pem" -pubout -out "$tmp_dir/ed25519_pub.pem" >/dev/null 2>&1
  printf '{"component":"audit","status":"ok"}\n' > "$tmp_dir/state.json"

  bash "$TARGET_DIR/sign-hash-graph.sh" \
    "$tmp_dir/ed25519_priv.pem" \
    "$tmp_dir/hash-graph.json" \
    "$tmp_dir/state.json" >/dev/null

  bash "$TARGET_DIR/verify-hash-graph.sh" \
    "$tmp_dir/ed25519_pub.pem" \
    "$tmp_dir/hash-graph.json" "$tmp_dir/state.json" >/dev/null

  printf '{"snapshot_time_utc":"2026-12-05T18:39:00Z","root":"valid"}\n' > "$tmp_dir/snap_valid.json"
  bash "$TARGET_DIR/verify-snapshot.sh" "$tmp_dir/snap_valid.json" >/dev/null

  printf '{"snapshot_time_utc":"2100-02-29T00:00:00Z","root":"invalid_leap"}\n' > "$tmp_dir/snap_invalid.json"
  local rc=0
  bash "$TARGET_DIR/verify-snapshot.sh" "$tmp_dir/snap_invalid.json" >/dev/null 2>&1 || rc=$?
  if [[ "$rc" -ne 1 ]]; then
    rm -rf "$tmp_dir"
    echo "ERROR: expected exit code 1 for invalid ISO-8601 date, got $rc" >&2
    return 1
  fi

  python3 -c '
from datetime import datetime, timezone
ts = "2026-12-05T18:39:00Z"
parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
assert parsed.tzinfo == timezone.utc
assert parsed.year == 2026 and parsed.month == 12 and parsed.day == 5
'
  rm -rf "$tmp_dir"
  echo "ED25519 AND ISO-8601 VERIFICATION: OK"

  echo "=== 8. TEST SUITES EXECUTION ==="
  mkdir -p "$artifact_root/rotation-logs"
  local test_rc=0
  bash "$TARGET_DIR/tests/test-hash-graph.sh" > "$artifact_root/test-hash-graph.log" 2>&1 || test_rc=$?
  cat "$artifact_root/test-hash-graph.log"
  if [[ "$test_rc" -eq 0 ]]; then
    bash "$TARGET_DIR/tests/test-rotational-memory.sh" > "$artifact_root/test-rotational-memory.log" 2>&1 || test_rc=$?
    cat "$artifact_root/test-rotational-memory.log"
  fi
  find "$TARGET_DIR" -maxdepth 4 \( -name "rotation_journal.jsonl" -o -name "*.manifest.json" -o -name "active_checkpoint.json" \) \
    -exec cp --parents -t "$artifact_root/rotation-logs" {} + 2>/dev/null || true

  if [[ "$test_rc" -ne 0 ]]; then
    echo "ERROR: test suite exited with code $test_rc" >&2
    return "$test_rc"
  fi

  echo "=== 9. REPOSITORY CLEANLINESS CHECK ==="
  local dirty_entries
  dirty_entries="$(git -C "$REPO_ROOT" status --porcelain -- . ':!ci-artifacts' ':!ci-artifacts/**')"
  if [[ -n "$dirty_entries" ]]; then
    echo "ERROR: repository working tree is dirty after test execution:" >&2
    printf '%s\n' "$dirty_entries" >&2
    return 1
  fi
  echo "REPOSITORY STATE: CLEAN"
  echo "LOCALE PASS COMPLETE: $locale_val"
}

if [[ "$MATRIX_LOCALES" == "1" ]]; then
  for loc in "C.UTF-8" "C"; do
    loc_artifacts="${ARTIFACT_ROOT:-$REPO_ROOT/ci-artifacts}/local-$loc"
    pass_rc=0
    run_locale_pass "$loc" "$loc_artifacts" || pass_rc=$?
    record_locale_result "$loc" "$pass_rc" "$loc_artifacts"
  done
  print_locale_summary
  if (( SUMMARY_FAILED > 0 )); then
    echo "ERROR: local matrix verification failed ($SUMMARY_FAILED locale(s) failed)" >&2
    exit 1
  fi
  echo "LOCAL MATRIX VERIFICATION (C.UTF-8, C): OK"
else
  current_locale="${LC_ALL:-${LANG:-C.UTF-8}}"
  loc_artifacts="${ARTIFACT_ROOT:-$REPO_ROOT/ci-artifacts/local-${current_locale}}"
  pass_rc=0
  run_locale_pass "$current_locale" "$loc_artifacts" || pass_rc=$?
  record_locale_result "$current_locale" "$pass_rc" "$loc_artifacts"
  print_locale_summary
  if (( SUMMARY_FAILED > 0 )); then
    exit "$pass_rc"
  fi
  echo "LOCAL CI VERIFICATION: OK"
fi
