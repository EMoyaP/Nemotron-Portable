# 0.20.1 — real container acceptance, phase 1

0.20.0 Windows workflow 48130520111 passed all 153 unit tests and installer compilation. It did not load Qwen4 or execute real Docker recipes.

Separate Linux Actions workflow docker-smoke.yml runs fixed first-party synthetic projects on actual Docker: Python (original unittest and build engine), Node.js (build and test), Go (build and test). Each family includes an intentionally failing test. Python checks UID, capabilities, no-new-privileges, loopback-only network, absence of Docker socket, read-only source and writable /tmp. All executions check source snapshots remain unchanged. These are functional smoke tests, not security certification.

CI provisions official public image tags, then resolves immutable digest for execution; tags may move between runs. Record exact digest for reproducibility. No release-wide immutable toolchain lock or publisher attestation. User-facing UGIA still never pulls images or executes builds on host. No model or Python dependency added.

Fixed Go executable temp path (GOTMPDIR inside /work instead of noexec /tmp), shared one in-process lock across test and build engines, improved legacy cleanup and pipe closure. No cross-process lock.

Local reproduction from source with reviewed installed digests and UGIA_BUILD_PYTHON_IMAGE plus matching UGIA_TEST_IMAGE, UGIA_BUILD_NODE_IMAGE, or UGIA_BUILD_GO_IMAGE:

    python tests/docker_smoke.py python --output python-smoke.json

CI exclusively uses public synthetic fixtures. Results pending workflow verification. Remaining: Rust, Maven, .NET, CMake, actual Windows Docker/WSL, model hardware acceptance, competitor evaluations, security/recovery gates. No 1.0 claim. No second model or training; original roadmap unchanged.


## Phase 2 — 0.20.2

Actual 0.20.1 Windows workflow 48133053696: 154/154 tests and installer successful. Linux workflow 48133053932: Python and Go jobs passed all positive/negative checks. Node build and positive test executed successfully, but the smoke checker expected TAP while Node 24 default emitted spec output. Node fixture now explicitly selects TAP; rerun required including negative test.

Added actual Docker smoke fixtures for Rust (offline dependency-free Cargo build, passing and deliberately failing unit tests) and .NET 10 (dependency-free locked restore, successful compilation, and deliberately introduced C# type error). .NET fixture does not test dotnet-test or package-based projects. Empty offline local NuGet feed used only when configured image feed is absent; dependencies still fail closed if not cached. NuGetAudit is disabled for this offline restore; separate authorized vulnerability review required. No package download or network fallback. CI provisioning only, no installed user SDK or extra model.

Remaining: CMake and Maven, .NET test dependencies, external package caches, actual Windows Docker, hardware and security acceptance. New workflow results not yet verified.
