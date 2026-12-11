# Can I get the same partition twice?

**Use `--partition-preset deterministic` and pin the seed, thread count and search settings.** In the November 11, 2026 check, all ten tested deterministic configurations produced a byte-identical `mapping.txt` on three independent runs apiece. With the default preset, both control cases produced three distinct mappings apiece despite a fixed seed. The test used one Windows/WSL host, RapidWright revision `dc0ba0c71ac18d7a49c70f1c92795e5cac2f35c4`, Mt-KaHyPar 1.6.2, Vivado 2025.1 and Python 3.13.3.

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

Compare the two hashes. For a constrained checkpoint where you want timing guidance, use `--timing required` on both runs, as in the SHA-256 tests. The frontend rejects explicit `--mapping-constraints` with the deterministic preset in this version. Runtime statistics can differ between otherwise identical mappings. Cross-host and cross-version repeatability remain untested. [Reproducibility](README.md#reproducibility) · [Source timing](README.md#source-timing) · [Fixed hierarchy assignments](README.md#constraints-and-logical-resources)

## Evidence from the full partitioner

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

## OpenTitan solver check

With the same OpenTitan hypergraph (168,886 vertices), four-FPGA J4 target graph, Steiner-tree objective and seed 1, all 16 deterministic solver runs returned the same vertex assignment. Eight used one thread and eight used four. The assignment file's SHA-256 was `8f2bd8eb9b202e82aae8734f442d906334ca5db48a5436a06b8b65d7b10a0777`. Eight four-thread runs with the default preset returned eight different assignments. This experiment measured the Mt-KaHyPar solver stage only. End-to-end repeatability evidence comes from the designs in the table above.
