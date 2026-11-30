"""Sterile-neutrino -> BBN / X-ray tools exposed over MCP.

Tool names carry a sterile_nu token so they cannot be confused with other
servers' tools (e.g. a BBN abundance server's scan/plot tools, or a client
harness's describe/load_skill tools). The physics lives in tools/physics.py
and the result builders in tools/sterile_tools.py; these wrappers only
validate arguments and return the result dict as a JSON string (the
server's long-standing wire format).

Units: masses in eV, mixing as sin^2(2 theta), Omega_s h^2, lifetimes in s.
"""

from __future__ import annotations

import json
from typing import Annotated, Literal

from pydantic import Field, validate_call

from ..sterile_tools import (
    check_sbl_anomaly,
    plot_bbn_vs_neff,
    plot_exclusion,
    predict_from_particle_params,
    predict_grid,
    predict_xray_signal,
    scan_constraints,
)
from ..sterile_tools import describe_sterile_nu_tools as _describe

__all__ = [
    "describe_sterile_nu_tools",
    "predict_sterile_nu",
    "predict_sterile_nu_grid",
    "check_sterile_nu_sbl_anomaly",
    "predict_sterile_nu_xray_line",
    "scan_sterile_nu_parameters",
    "plot_sterile_nu_exclusion",
    "plot_sterile_nu_bbn_impact",
]

DISPATCH_KERNELS = {
    "scan_sterile_nu_parameters": {
        "function": "sterile_nu.kernels.scan_parameter_space",
        "args_shape": "{'m_min_eV': float, 'm_max_eV': float, 'theta_min': float, 'theta_max': float, "
                      "'n_points': int (grid is n_points x n_points), 'mechanism': 'DW'|'SF'}",
        "pip_deps": ["numpy", "scipy", "pydantic"],  # pydantic: the family __init__ is imported on the node
        "duration_hint_s": 600,
        "returns": "m_s_eV [n], sin2_2theta [n], neff / omega_h2 / chi2_bbn / delta_chi2_bbn / lifetime_s "
                   "[n][n] nested lists (row i = mass i), mechanism",
    },
    "predict_sterile_nu_grid": {
        "function": "sterile_nu.kernels.predict_points",
        "args_shape": "{'points': [[m_s_eV, sin2_2theta], ...] (<= 400), 'mechanism': 'DW'|'SF', "
                      "'lepton_asymmetry': float, 'omega_b_h2': float, 'tau_n': float}",
        "pip_deps": ["numpy", "scipy", "pydantic"],  # pydantic: the family __init__ is imported on the node
        "duration_hint_s": 300,
        "returns": "rows: one dict per point (delta_neff, neff, omega_s_h2, Yp, DH_x1e5, Li7H_x1e10, chi2_bbn, "
                   "delta_chi2_bbn, bbn_excluded_95, E_gamma_keV, lifetime_s, free_streaming_kpc, regime, ...)",
    },
}

Mechanism = Literal["DW", "SF"]
MassEV = Annotated[float, Field(gt=0, le=1e10, description="Sterile neutrino mass in eV (1.14 = BEST; 7100 = 3.5 keV line)")]
Mixing = Annotated[float, Field(gt=0, le=1.0, description="Mixing sin^2(2 theta)")]
OutputDir = Annotated[str, Field(min_length=1, description="Directory for output files (default: the client's project output dir, else ./output)")]


def _json(result: dict) -> str:
    return json.dumps(result, indent=2, default=str)


@validate_call
def describe_sterile_nu_tools() -> str:
    """Describe this sterile-neutrino server: its tools, physics, validity range, and the observational data it uses. Call this first."""
    return _json(_describe())


@validate_call
def predict_sterile_nu(
    m_s_eV: MassEV,
    sin2_2theta: Mixing,
    mechanism: Annotated[Mechanism, Field(description="'DW' (Dodelson-Widrow, non-resonant) or 'SF' (Shi-Fuller, resonant; its Delta N_eff is a heuristic)")] = "DW",
    lepton_asymmetry: Annotated[float, Field(gt=0, le=0.1, description="Lepton asymmetry L (SF only)")] = 1e-3,
    omega_b_h2: Annotated[float, Field(ge=0.019, le=0.0257, description="Baryon density (Planck 2018: 0.02237)")] = 0.02237,
    tau_n: Annotated[float, Field(ge=866.4, le=890.4, description="Neutron lifetime [s]")] = 878.4,
) -> str:
    """Predict everything ONE sterile neutrino (m_s, sin²2θ) produces and its constraints.

    Returns Delta N_eff and relic density, the BBN abundances it implies
    (Yp, D/H, Li7; PRyMordial-calibrated fit) with Delta chi^2 vs the SM and
    a 95% verdict, the radiative-decay X-ray line and lifetime, the
    free-streaming length, and a regime flag — for m_s >= ~1 MeV the BBN
    numbers ignore decay injection and are NOT constraints. For more than
    a couple of points use predict_sterile_nu_grid (one call, one table).
    """
    return _json(predict_from_particle_params(
        m_s_eV, sin2_2theta, mechanism, lepton_asymmetry, omega_b_h2, tau_n))


@validate_call
def predict_sterile_nu_grid(
    masses_eV: Annotated[list[float], Field(min_length=1, max_length=100, description="Masses in eV")],
    sin2_2thetas: Annotated[list[float], Field(min_length=1, max_length=100, description="Mixings sin^2(2 theta)")],
    combine: Annotated[Literal["product", "zip"], Field(description="'product' = every mass with every mixing; 'zip' = pair the lists element-wise (benchmark points)")] = "product",
    mechanism: Mechanism = "DW",
    lepton_asymmetry: Annotated[float, Field(gt=0, le=0.1)] = 1e-3,
    output_dir: OutputDir = "output",
) -> str:
    """Predict sterile-neutrino observables for MANY points in one call (max 400).

    Same physics as predict_sterile_nu; returns a compact inline table
    (Delta N_eff, Omega_s h^2, BBN Delta chi^2 and verdict, overclosure,
    lifetime, regime) and a CSV with every column. Use for benchmark
    tables, mass or mixing sweeps, and Delta N_eff-vs-parameter curves.
    """
    return _json(predict_grid(masses_eV, sin2_2thetas, combine, mechanism,
                              lepton_asymmetry, output_dir))


@validate_call
def check_sterile_nu_sbl_anomaly() -> str:
    """Assess the BEST short-baseline sterile neutrino (Δm² = 1.3 eV², sin²2θ = 0.42) against BBN and Planck N_eff."""
    return _json(check_sbl_anomaly())


@validate_call
def predict_sterile_nu_xray_line(
    m_s_eV: MassEV = 7.1e3,
    sin2_2theta: Mixing = 7e-11,
    target: Annotated[Literal["Perseus", "M31", "Milky_Way_center", "Coma", "stacked_galaxies", "all"], Field(description="Astrophysical target, or 'all' to compare every target in one call")] = "all",
) -> str:
    """Predict the X-ray decay line (E = m_s/2) of sterile-neutrino dark matter.

    Gives the line energy, radiative lifetime, whole-halo photon flux per
    target (assuming the sterile ν is all the dark matter; no field-of-view
    cut), and which tabulated X-ray limits (NuSTAR, XMM) exclude the point.
    Default target='all' returns every target in one call.
    """
    return _json(predict_xray_signal(m_s_eV, sin2_2theta, target))


@validate_call
def scan_sterile_nu_parameters(
    m_min_eV: Annotated[float, Field(gt=0)] = 1e2,
    m_max_eV: Annotated[float, Field(gt=0, le=1e10)] = 1e5,
    theta_min: Annotated[float, Field(gt=0)] = 1e-15,
    theta_max: Annotated[float, Field(gt=0, le=1.0)] = 1e-5,
    n_points: Annotated[int, Field(ge=10, le=150)] = 60,
    mechanism: Mechanism = "DW",
    output_dir: OutputDir = "output",
) -> str:
    """Scan the sterile-neutrino (m_s, sin²2θ) plane for BBN and relic-density constraints.

    Writes CSV + NPZ (pass the NPZ to plot_sterile_nu_exclusion) and returns
    counts of BBN-excluded (Delta chi^2 > 3.84) and overclosing points plus
    the largest BBN-allowed sin^2 2theta at sampled masses. Different
    ranges get different file names. Masses >= ~1 MeV are flagged as
    outside model validity.
    """
    if m_min_eV >= m_max_eV or theta_min >= theta_max:
        raise ValueError("Need m_min_eV < m_max_eV and theta_min < theta_max.")
    return _json(scan_constraints(output_dir, m_min_eV, m_max_eV, theta_min,
                                  theta_max, n_points, mechanism))


@validate_call
def plot_sterile_nu_exclusion(
    scan_file: Annotated[str, Field(min_length=1, description="NPZ path returned by scan_sterile_nu_parameters")],
    output_dir: OutputDir = "output",
    title: Annotated[str | None, Field(description="Optional title (default names the production mechanism)")] = None,
    save_pdf: Annotated[bool, Field(description="Also write a vector PDF")] = False,
) -> str:
    """Plot the sterile-neutrino exclusion plane from a scan file.

    BBN exclusion, overclosure and the Omega_DM line, NuSTAR/XMM X-ray
    limits, the Lyman-alpha thermal-WDM bound, the 3.5 keV line, and
    hatching where the BBN treatment is invalid. Publication style.
    """
    return _json(plot_exclusion(scan_file, output_dir, title, save_pdf))


@validate_call
def plot_sterile_nu_bbn_impact(
    neff_min: Annotated[float, Field(ge=2.0, description="Lower N_eff (fit calibrated for N_eff >= 2.044)")] = 2.0,
    neff_max: Annotated[float, Field(le=6.0, description="Upper N_eff (fit calibrated up to 6.044)")] = 5.0,
    n_points: Annotated[int, Field(ge=20, le=1000)] = 200,
    output_dir: OutputDir = "output",
    save_pdf: Annotated[bool, Field(description="Also write a vector PDF")] = False,
) -> str:
    """Plot how extra radiation from sterile neutrinos shifts Yp and D/H.

    Yp and D/H vs N_eff (PRyMordial-calibrated fit) with observed bands,
    the Planck N_eff band, the SM and +1 thermalised-sterile lines, and the
    95% BBN limit on Delta N_eff (quoted in the result).
    """
    if neff_min >= neff_max:
        raise ValueError("Need neff_min < neff_max.")
    return _json(plot_bbn_vs_neff(output_dir, neff_min, neff_max, n_points,
                                  save_pdf))


# Dispatchable compute: serialized + heartbeated by the server wrapper, and
# routed to the active HPC site when set_dispatch picked one.
scan_sterile_nu_parameters.weight = "heavy"
predict_sterile_nu_grid.weight = "heavy"
