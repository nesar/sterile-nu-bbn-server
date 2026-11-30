---
name: sterile-nu-tour
description: Two-minute all-local tour of the sterile-neutrino server - describe it, check the BEST anomaly, predict one keV dark-matter candidate and its X-ray line, tabulate benchmarks, scan the (m_s, sin^2 2theta) plane and draw the exclusion and BBN-impact plots
---

# Sterile-neutrino x BBN tour (all local, < 2 min)

Goal: one call per tool so a new user sees every capability and the
headline numbers. Everything is analytic and runs locally in seconds; no
downloads. Use one `output_dir`, e.g. `output/tour`. Every tool returns a
JSON string `{status, files, message, metadata}`: quote numbers from
`metadata`, show `message` when a human summary helps.

## 1. What the server does
`describe_sterile_nu_tools()` -> tools, observational data (Yp, D/H, N_eff),
BBN fit validity box, X-ray limits and targets. Then
`list_sterile_nu_skills()` to see the recipes.

## 2. The BEST short-baseline anomaly
`check_sterile_nu_sbl_anomaly()` (m_s = 1.14 eV, sin^2 2theta = 0.42).
Expect Delta N_eff = 1.0 (fully thermalised), `bbn.delta_chi2_vs_sm` = 23.1
(BBN-excluded at 95%), `sbl_assessment.tension_with_planck_sigma` = 6.2.

## 3. One keV dark-matter candidate (the 3.5 keV line)
`predict_sterile_nu(m_s_eV=7100, sin2_2theta=7e-11)` -> E_gamma = 3.55 keV,
lifetime 5.8e27 s, Omega_s h^2 = 0.033 for DW production (subdominant DM),
Delta N_eff = 4e-4 (BBN blind to it, `bbn.excluded_95` false).
`predict_sterile_nu_xray_line(m_s_eV=7100, sin2_2theta=7e-11, target="all")`
-> fluxes for every target in one call; `excluded_by` lists NuSTAR M31 and
XMM-Newton blank sky.

## 4. Benchmarks in one call
`predict_sterile_nu_grid(masses_eV=[1.14, 7100, 50000],
sin2_2thetas=[0.42, 7e-11, 1e-12], combine="zip", output_dir=...)` -> inline
rows + CSV. Only the BEST point is BBN-excluded and overcloses.

## 5. The exclusion plane
`scan_sterile_nu_parameters(output_dir=...)` (defaults: 100 eV - 100 keV,
sin^2 2theta 1e-15 - 1e-5, 60 x 60, DW) -> `scan_DW.csv` + `scan_DW.npz`;
658 / 3600 points BBN-excluded, 1433 overclose. Quote
`bbn_max_allowed_sin2_2theta_by_mass_eV` from the metadata.
`plot_sterile_nu_exclusion(scan_file=<the .npz just returned>, output_dir=...)`
-> `exclusion_scan_DW.png`.

## 6. BBN response to extra radiation
`plot_sterile_nu_bbn_impact(output_dir=...)` -> `bbn_vs_neff.png`; metadata
gives the 95% BBN limit Delta N_eff < 0.55 and the slopes dYp/dNeff = 0.0135,
d(D/H x 1e5)/dNeff = 0.33.

## Report
Show the two PNGs, the benchmark table, and state the caveats: BBN is a fit
to PRyMordial (not a network run), results for m_s >= ~1 MeV are flagged
and are not constraints, X-ray fluxes are whole-halo with f_DM = 1. Next
steps: the `sterile-nu-bbn-constraints` and `kev-sterile-dm-xray` recipes;
very large or many scans can go to an HPC facility (`hpc-dispatch-handoff`).
