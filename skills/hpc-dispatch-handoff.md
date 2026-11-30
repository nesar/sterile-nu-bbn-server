---
name: hpc-dispatch-handoff
description: Run this server's compute kernels (sterile_nu.kernels.scan_parameter_space for (m_s, sin^2 2theta) plane scans, sterile_nu.kernels.predict_points for benchmark tables) on ALCF Polaris or NERSC Perlmutter through the hep-genesis IRI engine - client-side pack export (hosted) or server-side set_dispatch (own machine)
---

# HPC dispatch handoff

This server holds NO facility credentials, project, workdir or environment
settings. All facility access goes through IRI (job submission) and Globus /
the IRI filesystem API (staging) via the hep-genesis engine; nothing here
writes batch scripts or opens SSH sessions. Tool names `set_dispatch`,
`get_dispatch`, `auth_status`, `export_dispatch_pack` are a cross-server
convention matched by the hep-genesis harness.

## Is it worth it?
Usually not: every tool here is analytic. A 150 x 150 scan takes ~0.5 s
locally and a 400-point grid well under a second. Dispatch when a facility
run is the point (batch campaigns, many mechanisms / ranges in parallel,
reproducing a run next to other facility jobs) - never to speed up a single
call. Facility jobs cost minutes of staging and queueing.

## Kernels in this server
| kernel | backs the tool | duration_hint_s |
|---|---|---|
| `sterile_nu.kernels.scan_parameter_space` | `scan_sterile_nu_parameters` | 600 |
| `sterile_nu.kernels.predict_points` | `predict_sterile_nu_grid` | 300 |

Args (JSON):
- scan: `{"m_min_eV": 100, "m_max_eV": 1e5, "theta_min": 1e-15,
  "theta_max": 1e-5, "n_points": 60, "mechanism": "DW"}` -> `m_s_eV`,
  `sin2_2theta` (1-D), `neff`, `omega_h2`, `chi2_bbn`, `delta_chi2_bbn`,
  `lifetime_s` as n x n nested lists (row i = mass i).
- predict: `{"points": [[7100, 7e-11], [1.14, 0.42]], "mechanism": "DW",
  "lepton_asymmetry": 0.001}` -> `rows`, one dict per point with every
  column of the local grid CSV.

pip_deps: numpy, scipy, pydantic (the family package is imported on the node).
Results are identical to the local tools (unit-tested).

## Client-side (hosted servers - recommended)
1. `export_dispatch_pack` -> the client saves `files` locally (do NOT echo
   their contents) and reads `kernels`: each has `function`, `args_shape`,
   `pip_deps`, `duration_hint_s`, `returns`.
2. On the client's facility server call
   `run_pack_kernel(pack=<saved>/tools, function="sterile_nu.kernels.scan_parameter_space",
   args={...}, pip_deps=["numpy","scipy","pydantic"], duration>=600,
   artifact_dir=<run dir>)`.
3. Several ranges or mechanisms: one job each with `wait=False`, then
   `find_dispatched_jobs` / `collect_dispatched_job(record=...)`.
4. To plot a returned scan, write its arrays to an NPZ with the same keys
   (plus `mechanism`) and pass it to `plot_sterile_nu_exclusion`.

## Server-side (server runs on the user's own machine)
1. `auth_status` -> IRI + transfer tokens must be "available".
2. `set_dispatch("perlmutter" | "polaris")`. `scan_sterile_nu_parameters`
   and `predict_sterile_nu_grid` now run their kernel as one facility job;
   the CSV / NPZ are still written locally to `output_dir`, and the scan's
   metadata reports `computed_on` (the facility host). Every other tool
   stays local. `set_dispatch("local")` to undo.
3. Never blind-retry a failed dispatch: surface the error. A walltime
   rejection may be resubmitted ONCE with a shorter duration.
