# UGIA Universal Build Engine 0.11 — offline profiles

The main agent can inspect project technologies (build_detect) and request a fixed build/test recipe (build). UI: Agente de proyecto → Detectar tecnologías y perfiles. CLI: python agent_cli.py --project my-app --detect-build. The model never chooses arbitrary shell commands or images. Each execution is individually reviewed and bound to the exact source snapshot, fixed recipe and configured image digest. Specialists may detect profiles but may not run them.

## Supported profiles (implementation, not real runtime certification)

| Family | Profiles | Required input / local dependency material |
|---|---|---|
| Python | python-test | tests/test*.py; if requirements.txt exists, hashed pinned binary wheels in /opt/ugia/wheels |
| Node | node-build, node-test | package.json + package-lock.json; preseeded npm cache at /opt/ugia/npm-cache; npm ci offline, no install lifecycle scripts |
| Go | go-build, go-test | go.mod; preseeded /opt/ugia/go-mod-cache if dependencies needed; no module proxy or automatic toolchain download |
| Rust | rust-build, rust-test | Cargo.toml, Cargo.lock; preseeded /opt/ugia/cargo-cache |
| Java/Maven | maven-build, maven-test | pom.xml; preseeded /opt/ugia/maven-repo |
| .NET | dotnet-build, dotnet-test | unambiguous root project/solution and packages.lock.json; preseeded /opt/ugia/nuget-feed; locked restore |
| C/C++ | cmake-build, cmake-test | CMakeLists.txt; CMake/compiler and dependencies already installed in image |

Gradle, Android, Flutter, Swift/iOS, Ruby, PHP and other stacks may be detected/generated but do not yet have verified execution recipes. No deployment, GUI preview, binary export or full IDE capability.

## Operator setup

Requires a trusted, already installed local Linux Docker engine (on Windows, a compatible local Docker/WSL setup). Docker Desktop licensing depends on usage; check applicable terms. Each family uses UGIA_BUILD_PYTHON_IMAGE, UGIA_BUILD_NODE_IMAGE, UGIA_BUILD_GO_IMAGE, UGIA_BUILD_RUST_IMAGE, UGIA_BUILD_MAVEN_IMAGE, UGIA_BUILD_DOTNET_IMAGE or UGIA_BUILD_CMAKE_IMAGE. Set only approved, locally available images as repository@sha256:<64 hex digits> or (build engine only) the complete local image ID sha256:<64 hex digits> obtained from docker image inspect. Local IDs enable operator-provisioned images containing offline caches, are checked against the exact inspected image ID before execution and do not establish publisher trust. Obtain the digest from the image publisher or inspect your existing image; no placeholder digest is usable. Images need /bin/sh, cp, the toolchain and optionally the cache paths above. Use trusted digest-pinned images and verified dependency caches. Image creation, downloading SDKs, package-cache provisioning and license checks are operator tasks, not automatic. An image without necessary dependencies will fail. No host fallback or network fallback.

    python agent_cli.py --project my-app --detect-build
    python agent_cli.py --project my-app --steps 48 "Build and test this application; use build_detect and the available approved profiles; report missing dependencies and real outcomes."

## Execution boundary

Up to 800 eligible UTF-8 files, 64 KiB/file, 24 MiB total, scan limit 4000; hidden, generated, secret-pattern paths, binaries and non-allowlisted files excluded. Large eligible files fail rather than silently truncating. Snapshot is copied read-only to /source. Inside the container a fixed /bin/sh recipe copies to writable 768 MiB tmpfs /work; 128 MiB /tmp; root filesystem read-only; non-root UID 65534; no network, capabilities, Docker socket or privileged flags; 2 CPU, 2 GiB memory, 192 process limit and 300 s run timeout. Local dependency caches in the image are copied or used offline. Project scripts, plugins and tests execute within this boundary; review the snapshot and trust the local engine/image. No perfect secret detection or VM-grade guarantee. Only one multistack build at a time; model inference scheduler is unchanged. Output is bounded; container removal attempted even on timeout; no retained binaries or changes to host repository.

Build exit zero means command succeeded, not proof of app correctness or all tests executed. Only Python unittest summary is parsed as a reported test count; other test recipes return raw bounded logs and exit status, not a pass attestation. User/model must review evidence, especially zero-test and skipped-test cases. Build failure is returned to the agent for correction and new approval. No automatic retries without approval. The previous python-unittest tool remains available.

## Validation

Automated tests cover profile detection, lockfile rules, pinned images, fixed commands, snapshot constraints, approvals, cleanup and simulated exit results. They do not execute real Docker builds, install SDKs, certify sandbox security or establish actual Qwen4 performance. Run smoke projects per stack on target hardware with trusted images before production use.


## Target acceptance (0.20.5)

From the reviewed source checkout (tests are not bundled in the installed app), configure trusted local images for all seven families, including the fixture-specific Maven cache and NuGet feed/lockfile described in CONTAINER-VALIDATION.md. The operator must provision these independently, with authorization, before disconnecting the network. The runner never installs, pulls, builds images or invokes a model. Review the fixed fixtures and image provenance before explicitly authorizing execution. Close Studio during the run (execution lock is in-process only).

    python tests/target_docker_acceptance.py --approve-fixed-fixtures --family python --output python-target.json
    python tests/target_docker_acceptance.py --approve-fixed-fixtures --dotnet-lock dotnet-smoke.lock.json --output target-full.json

No --family means all seven families. A partial selection cannot pass the full matrix. Missing image/cache configuration or Docker engine is reported as blocked or failed, not success. Reports include host OS, kernel/version of the local Linux engine, configured immutable images, inspected image IDs, per-family evidence and exact selected/full/Windows flags; no existing report is overwritten. Exit 1 for any blocked/failed selected family. A Windows full-matrix pass is synthetic evidence on that host, not proof of WSL2 vs Hyper-V, general project compatibility or model quality. Reports are local and unsigned; review before sharing.
