# M4 CI verification outcome — 2026-12-05

**Verified / directly run on declared workloads.** Final acceptance remains with the main agent.

Successful run: https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47507059318
As-run commit: `fc1ad4e58b844ef443c65f16ecf26c31c48cf535`
Artifact: https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47507059318/artifacts/15926792796
Artifact SHA-256: `0a594fe5ccddcc2f3e8d997312b6e0d8b958bf62a0ab858c3af54b6b27366a8f`

- Fixed Clang/libomp/Archer 18.1.8 package build verified, actual libomp linkage checked.
- All 18 predeclared controls passed (9 injected-race reports with exit 66; 9 clean safe controls).
- All 240 application runs passed across correctness, skewed-100, real-10 and task-10; 1/2/4/8 requested threads; intra-file cutoffs 64/1024/SIZE_MAX and inter-file static/dynamic, three repetitions.
- Independent local audit of downloaded artifact passed: 8,460 exact pair hunk/status comparisons against original Git 2.47.3 capture, 282 input-file occurrence checks, 16 compiled source/header digest checks, actual team size, task counts, startup diagnostics, logs and process exits.
- Non-null task-positive cutoffs created 10 explicit tasks per invocation. Null-task controls created zero. No application TSan warnings or fatal reports.
- Runner: Ubuntu 24.04, AMD EPYC 9V45, four visible logical CPUs and two physical cores. Eight threads oversubscribe logical CPUs. No CI timing results pooled with previous performance data.

## Earlier attempts retained

- Probe 47506264873: default Clang 18.1.3, not acceptable.
- Run 47506769026: fixed toolchain installed; ordinary clone lacked pinned M3 object. Staged exact reference blobs through connector and verified Git hashes.
- Run 47506930644: all 18 controls passed; first application stdout had 89-byte Archer verbose startup banner before the otherwise exact frame. Failed strict check; artifact retained. Disabled only stdout verbosity (`ARCHER_OPTIONS=verbose=0`), retained `OMP_TOOL_VERBOSE_INIT=stderr`, and reran every control and workload with no output stripping.

All writes confined to this sandbox. No changes to official C implementation, original repository, milestone trackers or M5. This verifies the declared dynamic test scope; it does not establish unrestricted race freedom.
