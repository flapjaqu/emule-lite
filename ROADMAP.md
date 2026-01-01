# eMule Lite Roadmap

## Vision
A lightweight, search-only eMule-style desktop client that connects to server lists and KAD/ed2k networks without handling downloads.

## Current State (2025-12)
- Tkinter GUI with server.dat fetch, stubbed server/KAD connect, and stubbed search results.
- No persistence, error telemetry, or real network protocol implementation.

## Near-Term (0–2 weeks)
1. **Stability & UX**
   - Add input validation and better status/error messaging.
   - Make network interactions non-blocking with clearer threading boundaries.
2. **Config & Persistence**
   - Remember last-used server.dat URL and window state.
   - Add simple settings file for defaults (e.g., favorite server URLs).
3. **Testing & CI**
   - Add unit tests for parsing (e.g., `parse_servers`) and UI-free helpers.
   - Basic CI workflow to run linting/tests.

## Mid-Term (2–6 weeks)
1. **Network Layer Foundations (No Downloads)**
   - Implement real server list parsing and connection handshake stubs with proper error handling/timeouts.
   - Implement query pipeline for KAD/ed2k searches (protocol-compliant requests and parsed responses) behind an interface, still returning stubbed data until verified.
2. **UI/UX Improvements**
   - Structured results view (columns: name, size, sources, network) with sorting/filtering.
   - Progress/indicator states for fetch/connect/search actions.
3. **Observability & Logging**
   - Add debug logging toggle and log file rotation.
   - Surface network failures and retry counts in the UI status bar.

## Longer-Term (6–12 weeks)
1. **Real Search Execution**
   - Wire search UI to real KAD/ed2k queries with safe rate limits and retries.
   - Display partial/intermediate results streaming.
2. **Server/KAD Health Management**
   - Auto-refresh server lists; mark bad/unresponsive servers.
   - Basic connection stats (latency, success rate) surfaced in UI.
3. **Hardening & Safety**
   - Sandboxed network interactions, clear “no downloads” guardrails.
   - Handle malformed server.met files robustly.

## Nice-to-Haves
- Cross-platform packaging (Windows/macOS/Linux) with a minimal installer.
- Internationalization support for UI strings.
- Theming (light/dark) while keeping the default simple.

## Risks & Assumptions
- Implementing real KAD/ed2k interactions requires careful protocol compliance and may need test harnesses or public nodes for validation.
- Network sources for server.met may change or become unreliable; allow user-provided sources.
