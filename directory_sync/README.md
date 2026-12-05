# Directory synchronization

Serial and OpenMP C11/POSIX utility for one-way, whole-file version tracking and synchronization.

## Build and use

Dependencies: C11 compiler, make, pkg-config, OpenSSL development headers and Python 3.9+ (tests). Debian/Ubuntu: `build-essential pkg-config libssl-dev python3`.

```sh
cd directory_sync
make
./parsync SOURCE DESTINATION --manifest STATE         # dry-run
./parsync SOURCE DESTINATION --manifest STATE --apply # synchronize
make test
OMP_NUM_THREADS=4 OMP_SCHEDULE=dynamic,1 ./parsync-omp SOURCE DESTINATION --manifest STATE --apply
python3 test_m6.py ./parsync ./parsync-omp evidence/tests
python3 benchmark_m6.py ./parsync ./parsync-omp evidence/benchmark
make sanitize CC=clang
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 python3 test_sync.py ./parsync-san
python3 benchmark.py ./parsync evidence/benchmark
```

Both roots and the state parent must exist. Roots must be disjoint; STATE must be outside both trees and bound to the same root pair. Missing state means first run. **SOURCE is authoritative; `--apply` deletes destination-only entries.** Inspect the dry-run first.

Exit codes: 0 = successful plan or verified apply; 1 = operational/validation failure; 2 = CLI syntax error. Plans go to stdout; timing and diagnostics to stderr. A printed plan alone does not establish success.

## Synchronization contract

- Mirror regular-file bytes, relative paths and directories, including empty directories. No metadata, hard-link topology, sparse allocation, historical restoration, networking, bidirectional sync or rename inference. New files use mode 0600; directories 0700 subject to umask. Unchanged entries stay in place. Reads can update atime; unlinking hard links changes link count.
- Stable POSIX trees and state required; no protection against concurrent or hostile edits. Reject symlink roots, symlink/special entries, path overlaps, repeated directory device/inode identities, state-parent aliases, type conflicts and invalid manifests before mutation. Parent aliases resolve through `realpath`; mount aliases not independently tested.
- Paths are raw POSIX bytes (no Unicode normalization), sorted by `strcmp` and encoded as lowercase hex. Limit: 4095 bytes for supplied, canonical, relative, joined and temporary paths; 128 components; filesystem and descriptor limits apply. O(entries + path bytes) memory; two 64 KiB streaming buffers.
- Output: `operation<TAB>hex-relative-path<LF>`. Ascending source paths (`mkdir`, `copy`, `update`, `skip`); descending obsolete destination paths (`delete`, `rmdir`); ascending version events (`version-new`, `version-changed`, `version-removed`). Version events compare source identity with prior state, independently of destination drift.
- SHA-256 identifies versions; same-size destination files are compared byte-for-byte. Final verification rescans and compares all file bytes. Copies use same-directory temporary files, checked I/O, fsync and atomic rename; removals follow source operations. No writes through source paths.
- Publish state atomically only after successful verification, including empty trees; leave unchanged valid state untouched. Ordinary failures preserve prior state but may leave partial destination updates. No whole-tree atomicity or crash durability (parent directories not fsynced); forced termination may leave temporary files.

## Manifest v1

ASCII, LF-terminated; lowercase hex paths, file records ordered by decoded path:

```text
PARSYNC<TAB>1
S<TAB>hex-canonical-source-root
D<TAB>hex-canonical-destination-root
F<TAB>decimal-byte-size<TAB>64-lowercase-hex-SHA256<TAB>hex-relative-path
END<TAB>64-lowercase-hex-SHA256-of-all-preceding-lines-including-LF
```

Current regular files only; no counters or tombstones. Reject malformed/noncanonical records, duplicates, ordering and file-ancestor conflicts, invalid sizes, root mismatch, truncation, trailing data and checksum mismatch. Footer detects accidental corruption, not tampering. State never substitutes for actual destination comparison.

## Evaluation

`test_sync.py`: independent path/type/byte, plan and manifest oracle; POSIX failure tests (`RLIMIT_FSIZE`, `/dev/full`). `benchmark.py`: six seeded workloads, shuffled 3 warmups + 15 samples each; equivalent destination/state recreated and results checked outside timing; warm-biased cache. CSV retains raw runs and phase output; JSON records environment, workload hashes, median/IQR.

Primary metric: CLI wall time. `TIMING` reports elapsed seconds for `scan`, `content`, `plan`, `apply`, `verify_commit`, `total`; dry-run has zero apply/verify times. See `../agents/EXPERIMENTS.md` for results.

## OpenMP (M6)

`parsync.c` remains the exact M5 baseline (SHA-256 `1c0e8f9c1293baa3c9527556920719c46d7fffdbcd68f9adf2735b17838a1ee7`); `parsync_omp.c` builds separately. Same positional CLI, plan and manifest. Set `OMP_NUM_THREADS` (default 1) and `OMP_SCHEDULE=static` (default) or `dynamic,1`. Dynamic team sizing disabled, no nested teams. Set `PARSYNC_REPORT_TEAMS=1` for actual team sizes on stderr (0 means no iterations). Serial traversal, structural checks, mkdir, ordered output, deletion and state publication surround three joined parallel loops. Workers use private streaming buffers (at most 128 KiB plus bounded paths, stdio and EVP overhead), at most two file descriptors per worker, private errors, and same-directory atomic replacement. Failed jobs are joined before abort; other independent jobs may finish, but no new state is published. Existing contract otherwise unchanged. Build sanitizer variant with `make parsync-omp-san CC=clang-18` (requires libomp development package).
