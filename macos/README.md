# Soft Việt Studio 2.6.4 for macOS

This is a separate macOS packaging layer for the current shared 2.6.4 application
payload. Previously released artifacts and checksums remain immutable. It adapts
shared UI playback to native afplay/open,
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
NumPy 2.3.5. Both native GitHub Actions macOS 15 runner jobs for the earlier 2.5.0 build passed clean installation, pinned model preset/clone, Kokoro US/UK offline and hidden Tk integration. See https://github.com/greatman1612/SoftVietStudio/actions/runs/52053375496. 2.6.4 requires its own CI results; the workflow now triggers for shared payload and test changes as well. Physical machine acceptance and Apple Developer ID notarization remain separate.

### Optional maintenance (never automatic)

The 2.6.4 app can upgrade a valid 2.5.0, 2.5.1, 2.5.2 or 2.5.3 installation or launch the old version instead. Its installer retains the rollback pointer. Once a marked 2.5.1, 2.5.2, 2.5.3 or 2.6.4 is active, open Terminal and list retained versions:

```bash
"/Applications/Soft Viet Studio.app/Contents/Resources/maintenance.command"
```

To remove one explicitly eligible version, copy its exact name from the list:

```bash
"/Applications/Soft Viet Studio.app/Contents/Resources/maintenance.command" --delete 2.5.1-arm64-XXXXXXXX
```

Type the requested confirmation phrase in Terminal. No deletion occurs by default.
The list shows estimated logical GiB for verified versions and actual disk free
space. After a confirmed removal it reports actual free space before and after;
APFS sharing and concurrent activity can cause recovery to differ from the estimate.
Current and previous rollback candidates, cross-version Kokoro references, running
or uncertain processes, linked/unverified files, and the shared data directory are
not removed. Verified 2.5.1, 2.5.2, 2.5.3 and 2.6.4 installer directories are recognized; current and previous rollback protection always takes priority. The 2.5.0 installer did not issue ownership markers, so its directories
are intentionally kept as unverified. Keep the DMG and back up shared data before
any separate manual administration. The setup lock coordinates maintenance with
installer activation; a stale lock causes a safe refusal, not automatic removal.

Release download: https://github.com/greatman1612/SoftVietStudio/releases/latest (select the DMG and checksum in Assets; if absent, consult release history).

Version 2.5.2 added long-text generation up to 100,000 characters in one job, with chunk progress and cancellation. Version 2.5.3 adds the always-visible progress monitor and configurable WAV export directory and sidecars. The Mac workflow exercises shared long-text and storage fixtures on the adapted payload without using a private voice or model download for those tests.

Build on macOS: bash macos/build.sh
Test real first installation: see the macOS workflow. The output app is
ad-hoc signed but not Developer ID signed or notarized.

Licenses: Software-specific code remains copyright Soft Việt Digital as stated
in LICENSE. Python-build-standalone, VieNeu, Kokoro, sherpa-onnx, and all
dependencies retain their upstream licenses; runtime tarballs and model
weights are downloaded from official pinned URLs instead of distributed in DMG.

Version 2.6.4 adds resumable TXT file jobs (2 million characters), one WAV/FLAC output, light/dark UI, optional public GitHub release checks and a voluntary support QR.
