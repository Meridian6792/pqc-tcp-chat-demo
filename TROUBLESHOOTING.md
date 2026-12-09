# Troubleshooting Log

Documented bugs, their root causes, and fixes for this project.

---

## Bug #1 — `import oqs` fails: liboqs auto-installer cannot find CMake

**Date:** 2026-12-09
**Affected files:** none (environment issue — no project code changes required)
**Affected entry points:** `server.py`, `client.py` (both crash on `import oqs` before any code runs)

### Symptom

Running `python server.py` (or `client.py`) crashed immediately on line 2 (`import oqs`)
with the following traceback:

```
RuntimeError: No oqs shared libraries found
```

followed by the auto-installer attempting to build liboqs and failing with:

```
FileNotFoundError: [WinError 2] The system cannot find the file specified
```

raised from `subprocess.Popen` / `_winapi.CreateProcess` inside
`oqs/oqs.py` → `_install_liboqs` → `subprocess.run(cmd, ...)`.

### Why it is confusing

The `WinError 2` message ("The system cannot find the file specified") does **not**
name the missing executable. It refers to the command the installer tried to launch:
**`cmake`**, which was installed on the machine but not present on `PATH`.

### Root cause chain

1. The `oqs` package (liboqs-python) is a ctypes binding over the native C library
   `oqs.dll`. On import it searches for the DLL in `%USERPROFILE%\_oqs\bin`
   (or `$OQS_INSTALL_PATH\bin`).
2. The DLL was not installed → `RuntimeError: No oqs shared libraries found`.
3. liboqs-python then auto-installs liboqs: it clones the liboqs repo (git was
   available, so this step succeeded) and runs
   `cmake -S <src> -B <build> -DBUILD_SHARED_LIBS=ON ...` via `subprocess.run`
   **without a shell**, so the command is resolved through `PATH`.
4. `C:\Program Files\CMake\bin` was **not on `PATH`**, so `CreateProcess` failed with
   `WinError 2` and the import aborted.

Toolchain state at the time (everything was present except the PATH entry):

| Component                        | Status |
| -------------------------------- | ------ |
| Python 3.14.3                    | ✅ installed |
| `cryptography` 50.0.1            | ✅ installed |
| `oqs` (liboqs-python)            | ✅ pip-installed, but unusable without `oqs.dll` |
| CMake 4.4.4                      | ✅ at `C:\Program Files\CMake\bin` — ❌ **not on PATH** |
| Visual Studio 2026 (v18) Community + C++ workload | ✅ installed |
| `oqs.dll`                        | ❌ missing → built during fix |

### Fix applied

1. **Added `C:\Program Files\CMake\bin` to the user `PATH`** (permanent, via
   `[Environment]::SetEnvironmentVariable(..., "User")`).
2. **Re-ran the liboqs auto-installer** by re-importing the package:

   ```powershell
   python -c "import oqs"
   ```

   It cloned liboqs (tag pinned by liboqs-python), configured with CMake using the
   Visual Studio 18 2026 generator, built with MSVC, and installed the result to
   `C:\Users\Banna\_oqs\bin\oqs.dll`.

### Verification

- `import oqs` succeeds; enabled mechanisms include **ML-KEM-768** and
  **ML-DSA-65** (the exact algorithms used in `pqc_common.py`).
- End-to-end smoke test: `server.py` started and bound `127.0.0.1:9000`, and
  `client.py` completed the full handshake — ML-DSA-65 signature verified,
  ML-KEM-768 encapsulation/decapsulation produced matching shared secrets, and
  three AES-256-GCM messages round-tripped successfully.

### Notes

- `PATH` was only needed for the **one-time build**. Since `oqs.dll` now exists in
  `C:\Users\Banna\_oqs\bin`, `import oqs` works from any terminal regardless of
  `PATH`.
- If `_oqs` is deleted or moved, set `OQS_INSTALL_PATH` to the install directory, or
  re-run the auto-installer (requires `cmake` on `PATH` + a C++ build toolchain).
- First build takes several minutes; warnings like `MSB8029` (intermediate/output
  dir under `%TEMP%`) and `non-GNUC/Clang toolchain` are expected and harmless for a
  demo build.
- The installer prints `liboqs-python faulthandler is disabled` on every import —
  this is normal, not an error.
