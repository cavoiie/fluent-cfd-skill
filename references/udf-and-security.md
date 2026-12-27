# UDF and Execution Security

Treat UDFs as native C code executed inside Fluent. Compilation and loading are code-execution operations, not ordinary solver settings.

## Review Gate

Before compilation:

- Identify source provenance, requested hooks, Fluent version, platform, compiler mode, parallel use, and output directory.
- Review filesystem, process, network, environment-variable, dynamic-library, pointer, allocation, and unsafe string operations.
- Reject or isolate unexplained external commands, arbitrary path access, downloaded binaries, credential access, or obfuscated code.
- Verify macro selection, units, thread/domain lookup, initialization, host/node guards, parallel reductions, and memory lifetime.

Do not compile or load unreviewed UDF code merely because the user supplied a source file.

## Build and Load

- Preserve source and hashes.
- Build in a dedicated case output directory using the compiler workflow supported by the detected Fluent version.
- Capture the complete build log and warnings.
- Load only the newly built library with an explicit path.
- Verify hooks by read-back and perform a minimal smoke test.
- Never copy libraries into the Ansys installation tree.

## Failure Handling

On crash, load failure, ABI/version mismatch, or parallel-only failure, unload or restart from the pre-UDF checkpoint. Do not keep solving with uncertain hook state.

## Diffusivity hooks

Check the [DEFINE_DIFFUSIVITY contract](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_udf/flu_udf_ModelSpecificDEFINE.html) for the selected equation. Verify material ordering and index range before returning one real coefficient for the requested cell and index. Test the mapping with distinct positive constants. A mass diffusivity in m²/s and a coefficient in a conservative scalar equation such as ρD have different units. For [full multicomponent diffusion](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_mass_diff.html) check binary pair inputs and release support separately.

## Event boundaries

[General solver macros](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_udf/flu_udf_GeneralSolverDEFINE.html) distinguish the start of an inner iteration from the end of a physical step. Neither implies a coupling iteration boundary. Count-based sampling drifts with early convergence, retries and restarts. Use a [coupling iteration record](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/pdf/System_Coupling_Users_Guide.pdf#page=326) or verified driver synchronization. Match physical step, coupling iteration and solver iteration against the transferred data before accepting the samples.
