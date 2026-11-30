"""Dispatchable compute kernels (pure functions: JSON-safe args -> JSON-safe dict).

These run either locally (the MCP tools call the same physics directly) or on
an HPC compute node through the hep-genesis IRI engine (mcp_server.dispatch
run_kernel / export_dispatch_pack), where the pack is imported as the package
``tools`` (``from tools.sterile_nu.kernels import ...``). They import only
numpy and this package's own numpy-only physics modules - never pydantic,
matplotlib or mcp.
"""

from __future__ import annotations

import numpy as np

from .. import physics, sterile_tools


def _py(v):
    """numpy scalar/bool -> plain python (JSON-safe)."""
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, np.generic):
        return v.item()
    return v


def scan_parameter_space(m_min_eV: float = 1e2, m_max_eV: float = 1e5, theta_min: float = 1e-15,
                         theta_max: float = 1e-5, n_points: int = 60, mechanism: str = "DW") -> dict:
    """BBN / relic-density / lifetime grid over (m_s, sin^2 2theta), log-spaced, n_points^2 points.

    Same numbers as tools.physics.scan_parameter_space (which the local
    scan_sterile_nu_parameters tool calls); arrays come back as nested lists,
    row i = mass i.
    """
    if mechanism not in ("DW", "SF"):
        raise ValueError(f"mechanism must be 'DW' or 'SF', got {mechanism!r}")
    data = physics.scan_parameter_space(m_range_eV=(float(m_min_eV), float(m_max_eV)),
                                        theta_range=(float(theta_min), float(theta_max)),
                                        n_m=int(n_points), n_theta=int(n_points), mechanism=mechanism)
    out = {k: np.asarray(v, dtype=float).tolist() for k, v in data.items()}
    out["mechanism"] = mechanism
    return out


def predict_points(points: list, mechanism: str = "DW", lepton_asymmetry: float = 1e-3,
                   omega_b_h2: float = 0.02237, tau_n: float = 878.4) -> dict:
    """All observables for many (m_s_eV, sin2_2theta) points: one flat row dict per point.

    The rows are exactly what predict_sterile_nu_grid tabulates locally.
    """
    rows = []
    for m, t in points:
        r = sterile_tools._point(float(m), float(t), mechanism, float(lepton_asymmetry),
                                 float(omega_b_h2), float(tau_n))
        rows.append({k: _py(v) for k, v in r.items()})
    return {"rows": rows, "n_rows": len(rows), "mechanism": mechanism}
