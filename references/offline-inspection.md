# Offline Fluent snapshot inspection

Use `scripts/inspect_case.py` for a local Fluent CFF `.cas.h5` and optionally a matching `.dat.h5`. Use a Python environment with h5py and NumPy. These packages can be independent of the live PyFluent runtime. This reader opens inputs read-only, requires no license and never starts or attaches to Fluent.

```text
python scripts/inspect_case.py ../project/elbow1.cas.h5 --json
python scripts/inspect_case.py ../project/elbow1.cas.h5 --data ../project/elbow1.dat.h5 --json
python scripts/inspect_case.py ../project/elbow1.cas.h5 --data ../project/elbow1.dat.h5 --zone wall --export-y-plus ../project/wall.json
python scripts/calculators y-plus ../project/wall.json
```

Replace `../project` with the directory containing your case and data. Relative paths resolve from the working directory. JSON goes to stdout. `--json` adds indentation. A failed request exits with code 2 and a JSON error. The export requires one zone, a new JSON path and complete verified coverage. Preserve the original data source and checkpoint alongside the export. For a model-specific comparison, add `target_range` to a copy of the distribution, as described in [calculators.md](calculators.md).

## Read the evidence

- Check `unverified_zones` and individual `type_verified` flags. The reader cross-checks IDs, names and type families from `meshes/1/faces/zoneTopology` against entries in `settings/Thread Variables`. Ambiguous, unsupported or inconsistent types stay null. Verify these in Fluent before any zone edits. Never infer a type from the zone name alone.
- The data file must reference the exact case basename and the same Fluent version. The selected phase must have compatible face and cell field ranges and at least one complete cell field. Same-name cases with equal sizes can still differ. Confirm run provenance or file hashes before relying on a pair. Choose the exact `--phase` if multiple phases are present. The tool reads `results/1` only.
- Inspect `stored_face_ranges` and each zone's `y_plus.status`. Only `covered` yields statistics. Distinguish `not_applicable`, `unverified_zone`, `missing`, `partial`, `invalid` and `not_selected` from a stored zero. A fully stored all-zero field still needs a physical explanation. The reader selects `SV_WALL_YPLUS` unless `--field SV_WALL_YPLUS_UTAU` is requested. Check the variable definition for the chosen solver and wall treatment before comparing fields.
- For 3-D single-block face connectivity and coordinates, the reader uses the magnitude of each polygon area vector, half the sum of consecutive vertex cross products, with coordinates assumed in metres. Confirm mesh scale. Warped faces can differ from the solver's reported area. For 2-D, axisymmetric or unsupported geometry, only face-count statistics are available. `area_unavailable` explains the omission. Never substitute face counts for area fractions.
- Treat `inspected` as extraction status. A snapshot cannot establish iterative convergence, mesh quality, wall-model applicability or physical validation. Locate monitor histories, mesh checks and independent comparison data separately.

## Scope and sources

The HDF5 layout was tested against the Fluent 24.1 [official elbow sample](https://github.com/ansys/example-data/tree/main/pyfluent/file_session). Other CFF variants, multiple mesh groups, nonzero offsets, adapted meshes and legacy binary formats may require a version-matched reader or live inspection. The published [grid codes](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/tgd_user_format_gridsect.html) and [zone sections](https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/flu_ug/tgd_user_format_nongridsect.html) document the legacy format. The script uses the subset that can be corroborated in the supported HDF5 layout.

PyFluent 0.37.2 [offline surface lookup](https://github.com/ansys/pyfluent/blob/v0.37.2/src/ansys/fluent/core/file_session.py) may supply the same wall type and ID −1 for every surface. Its [scalar field reader](https://github.com/ansys/pyfluent/blob/v0.37.2/src/ansys/fluent/core/filereader/data_file.py) can return zeros when the selected surface has no matching stored field range. Never use those defaults as zone or field evidence. See [the sample checks](../examples/offline/elbow1.json) for a reproducible regression baseline. To exercise both command-line tools against those exact files, set the environment variable `FLUENT_ELBOW_EXAMPLE` to their containing folder, then run `python -B -m unittest discover -s tests -p test_elbow_example.py` from the source root. This test verifies the two SHA-256 hashes before reading.
