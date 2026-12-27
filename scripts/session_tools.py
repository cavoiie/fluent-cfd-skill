"""Local attached-session protection and opt-in PyFluent launch options.

No function launches, closes, reconnects, retries, or restores a session.
"""

from __future__ import annotations

import inspect
from pathlib import Path
import re
from tempfile import mkdtemp


def resilient_launch_options(launcher, *, pyfluent_version, origin, mode, transport,
                             requested=False):
    """Return validated optional launch kwargs for a supported PyFluent solver."""
    if type(requested) is not bool:
        raise ValueError("requested must be boolean")
    if not requested:
        return {}
    if (origin, mode, transport) != ("pyfluent_launch", "solver", "grpc"):
        raise ValueError("Resilience requires a new PyFluent-launched gRPC solver")
    release = re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?", str(pyfluent_version))
    if release is None or tuple(map(int, release.groups("0"))) < (0, 45, 0):
        raise ValueError("Verify a stable PyFluent release >= 0.45.0 before opting in")
    try:
        option = inspect.signature(launcher).parameters.get("resilient_mode")
    except (ValueError, TypeError) as exc:
        raise ValueError("Cannot inspect launcher signature") from exc
    if option is None or option.kind not in (
        inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY
    ):
        raise ValueError("The launcher does not expose an explicit resilient_mode keyword")
    return {"resilient_mode": True}


def capture_outcome(solver):
    """Snapshot the last outcome object before dispatch, or None if unavailable."""
    try:
        return solver.resilient.last_outcome
    except Exception:
        return None


def rollback_status(solver, previous):
    """Return a fresh, explicit rollback flag. A stale or uncertain flag is unknown."""
    current = capture_outcome(solver)
    if current is None or current is previous:
        return None
    try:
        flag = current.rolled_back
    except Exception:
        return None
    return flag if type(flag) is bool else None


class SessionReplacementError(RuntimeError):
    """Stop on a failed write, read or readback. Preserve all recovery paths."""

    def __init__(self, stage, checkpoint, reason):
        self.stage = stage
        self.checkpoint = checkpoint
        self.state_uncertain = stage != "checkpoint"
        super().__init__(f"{stage} failed: {reason}. Inspect session and files before any retry. "
                         f"Checkpoint paths: {checkpoint}")


def _check_file(path, *, hdf5):
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise OSError(f"Missing, empty or linked file: {path}")
    if hdf5:
        # HDF5 permits a user block preceding the signature.
        size = path.stat().st_size
        position = 0
        with path.open("rb") as stream:
            while position + 8 < size:
                stream.seek(position)
                if stream.read(8) == b"\x89HDF\r\n\x1a\n":
                    return
                position = 512 if position == 0 else position * 2
        raise OSError(f"HDF5 signature missing or truncated: {path}")


def _input_files(case_path, with_data):
    case = Path(case_path).expanduser().absolute()
    if case.name.endswith(".cas.h5"):
        suffix = ".cas.h5"
    elif case.name.endswith(".cas"):
        suffix = ".cas"
    else:
        raise ValueError("Expected a .cas.h5 or .cas file")
    if not case.name[:-len(suffix)]:
        raise ValueError("Expected a named case file")
    _check_file(case, hdf5=suffix == ".cas.h5")
    if with_data:
        data = case.with_name(case.name[:-len(suffix)] + suffix.replace(".cas", ".dat"))
        _check_file(data, hdf5=suffix == ".cas.h5")
    return case.resolve(strict=True)


def replace_attached_case(solver, case_path, checkpoint_root, *, authorized, current_state,
                          with_data, readback, verify_checkpoint=None):
    """Replace the input of a known, idle, exclusively controlled attached solver.

    current_state describes the resident solution, not the requested file. Check the
    existing session before calling. Use only with shared local paths. A successful
    read requires readback(solver, resolved_case_path, with_data) to return True.
    """
    if authorized is not True:
        raise PermissionError("Replacing the resident case requires user authorization")
    if current_state not in ("empty", "case", "case_data"):
        raise ValueError("Confirm the current session state: empty, case, or case_data")
    if type(with_data) is not bool:
        raise ValueError("Specify with_data as a boolean for the new input")
    if not callable(readback) or (verify_checkpoint is not None and not callable(verify_checkpoint)):
        raise ValueError("A callable readback and, if supplied, checkpoint verifier are required")
    case = _input_files(case_path, with_data)
    settings = solver.settings
    if settings.solution.run_calculation.iterating() is not False:
        raise ValueError("The attached solver is busy or its idle state is unknown")
    load = settings.file.read_case_data if with_data else settings.file.read_case
    if not callable(load):
        raise ValueError("Required read command unavailable")
    checkpoint = {}
    stage = "checkpoint"
    try:
        if current_state != "empty":
            paired = current_state == "case_data"
            save = settings.file.write_case_data if paired else settings.file.write_case
            if not callable(save):
                raise ValueError("Required checkpoint command unavailable")
            root = Path(checkpoint_root).expanduser().resolve()
            root.mkdir(parents=True, exist_ok=True)
            directory = Path(mkdtemp(prefix="before-load-", dir=root))
            checkpoint["case"] = directory / "resident.cas.h5"
            if paired:
                checkpoint["data"] = directory / "resident.dat.h5"
            if save(file_name=checkpoint["case"].as_posix()) is False:
                raise OSError("Fluent rejected the checkpoint write")
            for path in checkpoint.values():
                _check_file(path, hdf5=True)
            if verify_checkpoint is not None and verify_checkpoint(dict(checkpoint)) is not True:
                raise ValueError("Checkpoint verification did not pass")
        stage = "read"
        if load(file_name=case.as_posix()) is False:
            raise OSError("Fluent rejected the input")
        stage = "readback"
        if readback(solver, case, with_data) is not True:
            raise ValueError("Loaded case identity or data state could not be verified")
    except Exception as exc:
        raise SessionReplacementError(stage, checkpoint, exc) from exc
    return {"case": str(case), "with_data": with_data, "readback": True,
            "checkpoint": {key: str(path) for key, path in checkpoint.items()}}
