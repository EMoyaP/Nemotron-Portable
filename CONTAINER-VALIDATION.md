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


## Phase 3 — 0.20.3

Verified 0.20.2 Windows validation and installer workflow 48133583438 succeeded. Linux real Docker workflow 48133583585 passed every Python, Node.js, Go, Rust and .NET 10 job, including the deliberate negative checks. .NET remains compilation-only, not a package-based unit-test validation.

Added CMake smoke coverage with independent C11 and C++17 executables: positive build, two passing CTest tests, one deliberately failing CTest test, deliberate compiler error, and a zero-test project rejected by --no-tests=error. The existing source immutability and bounded execution checks apply to every invocation. CI provisions the public Microsoft devcontainers C++ Bookworm image and resolves its immutable digest; the runtime remains offline, non-root, and does not pull images or use host execution. No new runtime or model dependencies. CI results for this phase are pending.

Local reproduction with an explicitly approved and installed UGIA_BUILD_CMAKE_IMAGE digest:

    python tests/docker_smoke.py cmake --output cmake-smoke.json

Remaining: Maven requires a trusted pre-provisioned offline repository containing pinned plugins and test dependencies; .NET package-based unit tests require a trusted local NuGet feed. Windows Docker/WSL, target hardware, external integration and security acceptance remain open. No 1.0 claim.


## Phase 4 — 0.20.4

0.20.3 Linux workflow 48134599580: all six family jobs succeeded, including real C/C++ CMake build, passing/failing tests, deliberate compile failure and no-tests rejection. Windows workflow 48134599581 must be checked separately.

Added CI-only fixed synthetic Java 21/Maven/JUnit and .NET 10/MSTest fixtures. Online provisioning runs only for these first-party public fixtures in disposable CI Docker builds; explicit plugin/direct package versions are used, not arbitrary user projects. Maven's local repository is populated by the fixed fixture package lifecycle. NuGet packages and the generated exact restore lockfile are collected in the local derived image. Transitive packages/base tags are not a release-wide reproducible supply-chain lock or security attestation. The actual engine runs the tests with no network, no host fallback and the existing isolation. Full local content-addressed image IDs are now accepted for build profiles, with an explicit identity comparison after inspection; mutable tags and short IDs remain rejected. The legacy Python test image policy is unchanged. No automatic provisioning in Studio. Actual positive/negative results await CI.

Remaining: verify this workflow, reproduce Windows Docker/WSL and target hardware/model evaluations, security/recovery, dependency provenance and comparison gates. No new model or training.


## Phase 5 — 0.20.5 target acceptance harness

Verified 0.20.4 Windows workflow 48135143652 and all seven Linux Docker family jobs in workflow 48135143469 succeeded. This includes fixed package-backed Java/JUnit and .NET/MSTest positive/negative checks. Added a source-checkout-only, explicitly authorized offline target runner that uses the same fixed fixtures and records actual host/engine/image identities and per-family outcomes. Missing prerequisites are not marked passed; a subset is not a full matrix. Linux CI additionally validates the partial Python report; Windows unit tests mock the orchestration, not Windows Docker. Actual Lenovo Windows Docker/WSL and model acceptance remains pending. See BUILD-ENGINE.md for local commands.
