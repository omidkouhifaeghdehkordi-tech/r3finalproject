# Milestone 3 test and evidence

## Results as of 2026-11-20

| Check | Result | Authority |
| --- | --- | --- |
| Original scene: robot/kitchen/four objects displayed; RRTConnect GetPath and complete Start Move | Passed | User-reported manual GUI test; no screenshot committed |
| Baseline launcher X11 backend | `QT_QPA_PLATFORM=xcb` selected by default, with environment override | Code and local GUI launch |
| Custom XML/model/control dependencies | Passed static validation and xacro expansion | Local commands |
| Custom Kautham problem load and RRTConnect solution | Exact solution, `solved=1`, `status=6` in one-run console log | Raw log in `docs/evidence/kautham/milestone3_single_query_console.txt` |
| Custom GUI launch | Window started without immediate crash | Local command; visual content not verified |
| Custom GUI GetPath and Start Move | Pending manual verification | No usable screenshot or GUI interaction in this session |
| Custom GUI GetPath and Start Move, later follow-up | Passed by user report on 2026-11-20: custom RRTConnect path completed while avoiding obstacles | Manual user test; screenshot still not supplied |
| Recycling/glass-storage placement clearance | Pending | Candidate former object sites only |

The console probe used Kautham 5.3.0 `kautham-console -b` with one problem, one RRTConnect run, 15-second per-run limit and 2048 MB limit. It is a **single path check**, not the required multi-planner benchmark. The raw log reports exact solution status; no benchmark comparison or timing conclusion is drawn from one stochastic run.

## Manual GUI check

From the project root:

```bash
./scripts/run_kitchen_sorting.sh --check
./scripts/run_kitchen_sorting.sh
```

The script sets `QT_QPA_PLATFORM=xcb` only in its launch process. In Kautham, use **File > Open** and select the printed custom XML path. Confirm that the Problem tab shows Tiago, the kitchen, `cokecan_1`, and `glass_1`, with no `cokecan_2` or `glass_2`. Confirm the Planner tab shows `omplRRTConnect` and the reversed torso/arm endpoints. Click **GetPath** and record the exact message, whether start/goal are valid, and any planning time shown. If it succeeds, click **Start Move** and verify the full arm retract. Check the Control tab and the two vacant candidate sites before using them as destinations. Save genuine screenshots under `docs/evidence/kautham/`: scene, planner/query, path or success message, and candidate target regions. Record Kautham version and outcome in `VALIDATION_LOG.md`.

The original Codex desktop window could be started but screen captures returned black; no screenshot was retained or presented as evidence. The user later confirmed the visible custom run succeeded. Archive real GUI screenshots and check destination placement clearance before treating the scene as a complete sorting environment.
