# RapidWright FPGA partitioner

Split a 50,000-LUT VP1902 design across a J4 board. Each run writes the FPGA assignments to `mapping.txt`.

## Clone and build

```bash
git clone --branch Partitioner_Extreme_Overhaul --single-branch \
    https://github.com/pnewlin-amd/RapidWright.git
cd RapidWright
module load jdk/21.0.2 kahypar/1.6.2 python/3.13.0
./gradlew compileJava --no-daemon

mkdir example_partition
cp test/resources/partition/example_50k/pipeline_50k.{edf.gz,dcp} example_partition/
cp test/resources/partition/topologies/j4_board_topology.json example_partition/j4.json
cd example_partition
```

## Partition an EDIF netlist (Example 1)

`--no-vivado` reads plain or gzipped EDIF directly. This example assigned 25,000 logical LUTs to each VP1902.

```bash
../partitioner --input pipeline_50k.edf.gz --no-vivado --system-topology j4.json \
    --target-part VP1902 --fpga-count 2 --quality fast --output edif
cat edif/mapping.txt edif/logical_lut_report.txt
```

## Partition an EDIF netlist (Example 2)

Run this setup once for Example 2 and the DCP example. By default, **Vivado 2025.1 or newer** measures LUT usage and samples timing paths when available.

```bash
module load vivado/2025.1
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r ../scripts/partition/requirements.txt
```

Model four custom 25,000-LUT FPGAs. Lowering the default 75% limit to 70% allows 17,500 LUTs per chip. Vivado measures LUT usage in all three iterations. `--timing off` skips timing analysis.

```bash
gzip -dc pipeline_50k.edf.gz > pipeline_50k.edf
../partitioner --input pipeline_50k.edf --system-topology j4.json \
    --fpga-count 4 --custom-fpga-luts 25000 --lut-utilization 0.70 \
    --balance 0.10 --search-balance 0.10 --leaf-luts 1000 \
    --objective cut --iterations 3 --timing off --output custom
cat custom/mapping.txt custom/lut_report.txt
```

- `--balance 0.10` targets at most 10% above average. `--search-balance 0.10` applies that range during the search.
- `--leaf-luts 1000` keeps up to 1,000 LUTs together, giving 50 blocks here. The default `auto` gives 500.
- `--objective cut` asks Mt-KaHyPar to minimize crossing nets. The default `steiner_tree` favors fewer hops and wider links. Other choices are `km1` and `soed`.

## Partition a DCP netlist

Vivado extracts the netlist from the DCP. See `dcp/report.html` for LUT usage and signals crossing between FPGAs.

```bash
../partitioner --input pipeline_50k.dcp --system-topology j4.json \
    --target-part VP1902 --fpga-count 2 --quality fast --output dcp
cat dcp/mapping.txt dcp/lut_report.txt
```

Use a new `--output` directory per run. In `mapping.txt`, children inherit their parent’s FPGA unless listed separately.
The first iteration’s raw Mt-KaHyPar output is in `<output>/candidate_00/partition.log`.

## Describe your board in JSON

Save this as `board.json` and use `--system-topology board.json`. Keep the format version (`schema`) set to `c/1`.

```json
{
  "schema": "c/1",
  "fpgas": [{"id": 0, "path": "C01/S01/E"}, {"id": 1, "path": "C01/S01/F"}],
  "edges": [{"a_id": 0, "a": "C01/S01/E", "b_id": 1, "b": "C01/S01/F", "lanes": 16}]
}
```

- **`id`** is a unique nonnegative integer you assign each FPGA. Here `0` identifies chip E. `--fpga-count 2` maps the two lowest IDs to `FPGA_A` and `FPGA_B` in order.
- **`path`** names the chip’s location. `C01/S01/E` means chassis 1, slot 1, position E. For virtual chips, use unique names like `left` and `right`.
- **`edges`** lists each direct link once. `a_id` and `a` give one chip’s ID and path, `b_id` and `b` the other’s. `lanes` counts parallel channels (16 here). All chips must be reachable, directly or through other chips.

[J4 example in test/][j4] · [Topology format][topology] · [All switches][options]

[j4]: https://github.com/pnewlin-amd/RapidWright/blob/Partitioner_Extreme_Overhaul/test/resources/partition/topologies/j4_board_topology.json
[topology]: https://github.com/pnewlin-amd/RapidWright/blob/Partitioner_Extreme_Overhaul/doc/partition/BOARD_TOPOLOGY_INPUT.md
[options]: https://github.com/pnewlin-amd/RapidWright/blob/Partitioner_Extreme_Overhaul/doc/partition/README.md#all-high-level-options

## Ask the partitioner assistant

After cloning, start a new Codex session with the [partitioner instructions](doc/partition/AGENTS.md) loaded automatically.

```bash
cd RapidWright
module load slai.codex
codex --cd doc/partition
```
