"""HPC dispatch: the export_dispatch_pack handoff and the sterile_nu kernels.

The pack must be stageable by any hep-genesis client that receives it
(sanitized relative paths, engine size caps, a manifest naming kernel entry
points and node-side pip requirements), and every kernel must give the same
numbers as the local tool path. The generic contract (tests/test_contract.py)
checks the pack shape too; these tests pin this server's kernels.
"""

import json
import shutil
import subprocess
import sys

import numpy as np
import pytest

from mcp_server.dispatch import _PACK_MAX_BYTES, _PACK_MAX_FILES, export_dispatch_pack
from tools.physics import scan_parameter_space
from tools.sterile_nu import DISPATCH_KERNELS, kernels
from tools.sterile_tools import predict_grid, scan_constraints


def test_pack_shape_and_caps():
    pack = export_dispatch_pack()["dispatch_pack"]
    assert pack["name"] == "tools"
    assert pack["server"] == "sterile-nu-bbn-server"
    assert 0 < pack["file_count"] <= _PACK_MAX_FILES
    assert 0 < pack["bytes"] <= _PACK_MAX_BYTES
    assert pack["file_count"] == len(pack["files"])
    json.dumps(pack)  # serializable as one JSON tool result


def test_paths_are_safe_and_rooted():
    files = export_dispatch_pack()["dispatch_pack"]["files"]
    for rel in files:
        assert rel.startswith("tools/"), rel
        assert not rel.startswith("/"), rel
        parts = rel.split("/")
        assert all(p and p != ".." and not p.startswith(".") for p in parts), rel
        assert "__pycache__" not in rel, rel
    # the modules the kernels import must ship
    for rel in ("tools/__init__.py", "tools/physics.py", "tools/sterile_tools.py",
                "tools/sterile_nu/__init__.py", "tools/sterile_nu/kernels.py"):
        assert rel in files, rel


def test_manifest_matches_kernels():
    pack_kernels = export_dispatch_pack()["dispatch_pack"]["kernels"]
    assert pack_kernels == DISPATCH_KERNELS
    assert pack_kernels["scan_sterile_nu_parameters"]["function"] == "sterile_nu.kernels.scan_parameter_space"
    assert pack_kernels["predict_sterile_nu_grid"]["function"] == "sterile_nu.kernels.predict_points"
    for key, k in pack_kernels.items():
        assert "numpy" in k["pip_deps"], key
        fn = getattr(kernels, k["function"].rsplit(".", 1)[1])
        assert callable(fn), key


def test_scan_kernel_matches_local_scan():
    res = kernels.scan_parameter_space(m_min_eV=1e3, m_max_eV=1e5, theta_min=1e-13, theta_max=1e-7,
                                       n_points=12, mechanism="DW")
    json.dumps(res)
    ref = scan_parameter_space((1e3, 1e5), (1e-13, 1e-7), 12, 12, "DW")
    for key, arr in ref.items():
        np.testing.assert_allclose(np.asarray(res[key]), arr, rtol=0, atol=0)
    assert np.asarray(res["neff"]).shape == (12, 12)


def test_predict_points_kernel_matches_grid_tool(tmp_path):
    res = kernels.predict_points([[1e3, 1e-9], [7.1e3, 7e-11]], mechanism="DW")
    json.dumps(res)
    assert res["n_rows"] == 2
    grid = predict_grid([1e3, 7.1e3], [1e-9, 7e-11], combine="zip", output_dir=str(tmp_path))
    for row, inline in zip(res["rows"], grid["metadata"]["rows"], strict=True):
        assert row["m_s_eV"] == inline["m_s_eV"]
        assert row["delta_chi2_bbn"] == pytest.approx(inline["delta_chi2_bbn"], abs=1e-3)
        assert row["bbn_excluded_95"] == inline["bbn_excluded_95"]
        assert isinstance(row["bbn_excluded_95"], bool)


def test_scan_tool_uses_kernel_result_when_dispatched(tmp_path, monkeypatch):
    """With a remote site set, scan_constraints routes through run_kernel and
    writes the same CSV it writes locally (engine replaced by the local kernel)."""
    import mcp_server.dispatch as dispatch

    local = scan_constraints(str(tmp_path / "local"), 1e3, 1e5, 1e-13, 1e-7, 10, "DW")
    calls = []

    def fake_run_kernel(function, args, pip_deps=None, duration=600, **kw):
        calls.append(function)
        fn = getattr(kernels, function.rsplit(".", 1)[1])
        return {"status": "success", "result": json.loads(json.dumps(fn(**args))), "host": "fake-node"}

    monkeypatch.setitem(dispatch._state, "site", "perlmutter")
    monkeypatch.setattr(dispatch, "run_kernel", fake_run_kernel)
    remote = scan_constraints(str(tmp_path / "remote"), 1e3, 1e5, 1e-13, 1e-7, 10, "DW")
    assert calls == ["sterile_nu.kernels.scan_parameter_space"]
    assert remote["metadata"]["computed_on"] == "fake-node"
    assert open(remote["files"][0]).read() == open(local["files"][0]).read()
    assert remote["metadata"]["n_bbn_excluded"] == local["metadata"]["n_bbn_excluded"]


def test_kernel_imports_from_a_bare_pack(tmp_path):
    """On a node the pack is imported as the package ``tools`` from the job dir
    (hep-genesis runner: ``from tools.sterile_nu.kernels import <fn>``)."""
    pack = export_dispatch_pack()["dispatch_pack"]["files"]
    for rel, text in pack.items():
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
    code = ("import json, sys; sys.path.insert(0, '.'); "
            "from tools.sterile_nu.kernels import predict_points; "
            "print(json.dumps(predict_points([[7100.0, 7e-11]])['rows'][0]['E_gamma_keV']))")
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, check=True)
    assert float(out.stdout.strip()) == pytest.approx(3.55)
    shutil.rmtree(tmp_path / "tools")
