# Soft Việt Studio 2.5.0 for macOS

This is a separate macOS packaging layer, intentionally not changing the released
Windows payload or its SHA-256. It adapts shared UI playback to native afplay/open,
selects CPU ONNX wheels for CPython 3.13 (arm64 or Intel), uses separate pinned
Kokoro Runtime wheels, and pins Python standalone 3.13.18 from Astral.

User data: ~/Library/Application Support/Soft Viet Studio/data.
First launch installs in a version-specific directory and only changes the
current pointer after Vietnamese preset and clone smoke tests succeed. Optional
Kokoro is fail-closed on failure; existing valid English runtime is reused.
No Homebrew, Python system modification, or sudo is required. Source app remains
offline once models are downloaded. The Apple Silicon and Intel locks are
separate because current ONNX and Numba wheels have stopped publishing Mac Intel
variants; Intel uses the last matching tested versions, 1.23.2/0.62.1, with
NumPy 2.3.5. Both native GitHub Actions macOS 15 runner jobs passed the clean install, pinned model preset/clone, Kokoro US/UK offline and 2/2 hidden Tk integration tests. See https://github.com/greatman1612/SoftVietStudio/actions/runs/52053375496. Physical machine acceptance and Apple Developer ID notarization remain separate.

Build on macOS: bash macos/build.sh
Test real first installation: see the macOS workflow. The output app is
ad-hoc signed but not Developer ID signed or notarized.

Licenses: Software-specific code remains copyright Soft Việt Digital as stated
in LICENSE. Python-build-standalone, VieNeu, Kokoro, sherpa-onnx, and all
dependencies retain their upstream licenses; runtime tarballs and model
weights are downloaded from official pinned URLs instead of distributed in DMG.
