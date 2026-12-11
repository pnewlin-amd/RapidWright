# Can I get the same partition twice?

**Yes, for the configurations tested on this host.** The result compared here
is the accepted, ordered `mapping.txt` produced by the full frontend. The
separate OpenTitan solver experiment at the end compares the solver's raw
vertex assignments.

## Which switches should I use?

Add `--partition-preset deterministic --seed 1 --threads 4` to the normal
multi-FPGA command. Four threads have been tested. One thread is also a
tested option. Pick a count and keep it fixed for the comparison. A fixed
seed by itself leaves the default multithreaded preset active.

Keep the source netlist, board and selected devices, target parts, solver
binary and version, and search settings fixed. Pin the iteration, start and
cleanup budgets if the command will be reused. For a timing-aware run use
`--timing required` with the same constrained checkpoint or source-bound
timing data. The `--timing off` example below reproduces the structural mesh
test. Disabling timing or using a single thread is optional.

## Try it on your design

From the checkout root in PowerShell, supply your DCP and two fresh output directories. This example uses the settings from the three-FPGA mesh run. Keep the source checkpoint, topology, tool versions and all options the same between runs.

```powershell
$env:PYTHONHASHSEED = '0'
$settings = @(
    '--input', 'synth.dcp', '--system-topology', 'test/resources/partition/topologies/j4_board_topology.json',
    '--fpga-count', '3', '--target-part', 'VP1902',
    '--partition-preset', 'deterministic', '--seed', '1', '--threads', '1',
    '--quality', 'balanced', '--iterations', '3', '--starts', '3', '--refine-passes', '3',
    '--timing', 'off', '--native-session', 'off', '--heap', '8G'
)
.\partitioner.cmd @settings --output run-a
.\partitioner.cmd @settings --output run-b
Get-FileHash -Algorithm SHA256 run-a/mapping.txt, run-b/mapping.txt
```

Compare the two hashes. For a constrained checkpoint where you want timing guidance, use `--timing required` on both runs, as in the SHA-256 tests. Runtime statistics can differ between otherwise identical mappings. Cross-host and cross-version repeatability remain untested. [Reproducibility](README.md#reproducibility) · [Source timing](README.md#source-timing)

To check the actual solver settings as well as the bytes, point the
[comparison script](evidence/check_repeated_mappings.py) at two or more
independently generated output folders. It reads completed multi-FPGA runs
that used the full requested budget. It returns zero on a match and prints
the settings or evidence that differ on failure.

```shell
python doc/partition/evidence/check_repeated_mappings.py run-a run-b
```

## What should match?

Compare the **published `mapping.txt` bytes**, including FPGA labels and record
order. Sorting records can change their placement meaning. Each output's
`STATUS.json` records its `accepted_mapping_sha256`. Each
`candidate_*/partition.log` records the solver's actual version, preset,
objective, seed and thread count for each start. The frontend's
`partition_preset_requested` field records what you asked for.

With several starts the seed advances on purpose. For example, base seed 1,
three iterations and three starts uses seeds 1 through 9 on **each** repeat.
A later iteration can lose to an earlier one. Compare the final published
mapping after the run completes.

The Windows frontend writes the mapping using its Java host's line endings.
Running the solver through WSL still uses the Windows mapping writer.
Different line endings alone change a file's SHA-256. For a cross-platform
investigation, compare the ordered records separately and preserve the
original files and hashes for validation. Timing export headers, output
paths and runtime statistics can also vary between otherwise repeatable
runs. See the [mapping writer](../../src/com/xilinx/rapidwright/edif/partition/HierMappingWriter.java)
and the [mapping contract](README.md#required-mapping-contract).

## December 10 full partitioner results

All ten fresh deterministic runs produced byte-identical maps **within their
respective groups**. Each run launched a separate frontend process into a
fresh directory on the same Windows host. Vivado 2025.1 accepted the native
LUT counts on every FPGA, and every mapping passed the contract check. The
logs identified Mt-KaHyPar 1.6.2, the actual preset, thread count, Steiner-tree
objective and sequence of seeds.

| Input and board | Timing and search settings | Published mapping result |
| --- | --- | --- |
| OpenTitan Earl Grey DCP, four J4 FPGAs | 1,000 constrained setup paths, four threads, one round with two starts | Two complete runs gave the same 429,174-byte map, with 4,018 ordered records covering 427,171 functional leaves. SHA-256 starts `a3f5ac51773d`. |
| SHA-256 farm DCP, three J4 FPGAs | 1,000 constrained setup paths, four threads, three rounds with three starts each | All three fresh maps matched each other and the three November maps. SHA-256 starts `0fb6d386eecb`. |
| PicoRV32 mesh DCP, sparse three-FPGA chain | Structural analysis, four threads, two rounds with two starts each | Three runs gave the same 44,016-byte map and all 15,136 functional leaves kept their FPGA owners. SHA-256 starts `c9a640c05b54`. |
| Registered pipeline EDIF, two J4 FPGAs | Structural analysis, two threads, base seed 37, two rounds with two starts each | Two runs gave the same 72-byte map covering 624 functional leaves. SHA-256 starts `c66ce530c5e0`. Vivado's two intermediate checkpoint files had different hashes. |

**What if I only set the seed?** We reran the sparse mesh three times with
the same base seed, four threads, board and budget, changing only the preset
to `default`. All three published mappings differed. Even after choosing
the best possible renaming of FPGAs, each pair differed on at least five
functional leaves.

**Can I pin a module and still ask for deterministic mode?** The frontend
rejected a valid fixed-hierarchy rule on the timing-constrained SHA design
when combined with this preset. It exited with code 1 before any solver
candidate and did not publish a mapping. [Fixed hierarchy assignments](README.md#constraints-and-logical-resources)

**Was OpenTitan tested all the way through?** Yes. Both December DCP runs
included fresh timing export, solver starts, refinement, native LUT checks
and final mapping publication. Vivado reported the same 61,159 / 51,908 /
57,912 / 59,711 LUTs on FPGAs A through D in both runs. The older November
experiment below tested only the solver stage. The separate historical
12-round OpenTitan quality study was not repeated in this check.

The [December run receipt](evidence/repeatability_20261210.json) records
input and tool fingerprints, settings, observed status, final map hashes,
native LUT counts and timing sample sizes. These experiments establish
repeatability for those inputs and settings. They do not measure whether
one preset produces a better partition than another.

## November 11 full partitioner results

All ten deterministic configurations below produced a byte-identical
`mapping.txt` on three independent runs apiece. Both default-preset controls
gave three distinct maps despite a fixed seed. The test used one Windows/WSL
host, RapidWright revision `dc0ba0c71ac18d7a49c70f1c92795e5cac2f35c4`,
Mt-KaHyPar 1.6.2, Vivado 2025.1 and Python 3.13.3.

Each row below used the J4 topology and three fresh output directories **per thread setting**. Each run completed all three feedback rounds and all nine solver starts. The fingerprints are the first 12 hexadecimal characters of the SHA-256 hash of the final `mapping.txt`. The checks compared the complete hashes against the files on disk.

| Design and search setting | FPGAs | Solver preset | Threads tested | Mapping fingerprints |
| --- | ---: | --- | --- | --- |
| PicoRV32 mesh, small checkpoint | 3 | deterministic | 1 and 4 | `cf7c11b4e518` |
| PicoRV32 mesh, small checkpoint, balance limits | 3 | deterministic | 4 | `260eae14a39b` |
| PicoRV32 mesh, assembled checkpoint | 4 | deterministic | 4 | `3afdbcceca9d` |
| SHA-256 farm | 3 | deterministic | 1 and 4 | `0fb6d386eecb` |
| SHA-256 farm, 3,000-LUT cap | 3 | deterministic | 4 | `21c2c4c2284d` |
| Smoke-test design | 4 | deterministic | 1 and 4 | `9d439a386cc3` |
| Smoke-test design, balance limits | 4 | deterministic | 4 | `d3329b3e2abd` |
| PicoRV32 mesh, small checkpoint, balance limits | 3 | default | 4 | `1c39720fddeb`, `4db9d68da6d0`, `8a8e0110e91d` |
| SHA-256 farm, 3,000-LUT cap | 3 | default | 4 | `319cd7e14bdc`, `497b8e45e906`, `c1d0502311f0` |

The full fingerprint for the first row was `cf7c11b4e518516964ebd0f00fe1bccf8eefb155545ba325d20b57e0c6fd1563`. The balance-limit rows set both `--search-balance 0.70` and `--logical-balance 0.70`. The LUT-cap rows set `--max-luts 3000`. SHA-256 runs required source timing. The other designs used structural analysis. The deterministic balance-limit and LUT-cap trials varied `PYTHONHASHSEED` through 11, 17 and 23. Other rows fixed it at 0.

## November 11 OpenTitan solver check

With the same OpenTitan hypergraph (168,886 vertices), four-FPGA J4 target graph, Steiner-tree objective and seed 1, all 16 deterministic solver runs returned the same vertex assignment. Eight used one thread and eight used four. The assignment file's SHA-256 was `8f2bd8eb9b202e82aae8734f442d906334ca5db48a5436a06b8b65d7b10a0777`. Eight four-thread runs with the default preset returned eight different assignments. This experiment measured the Mt-KaHyPar solver stage only. End-to-end repeatability evidence comes from the designs in the table above.
