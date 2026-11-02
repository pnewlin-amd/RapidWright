import tempfile
import tkinter
import unittest
from pathlib import Path


class PartitionResourceLabelsTests(unittest.TestCase):
    def setUp(self):
        self.tcl = tkinter.Tcl()
        source = Path(__file__).with_name("report_partition_resources.tcl").read_text()
        start = source.index("proc parse_used {report_file}")
        end = source.index("\nset columns", start)
        self.tcl.eval(source[start:end])

    def parse(self, rows):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "utilization.rpt"
            path.write_text("\n".join("| {} | {} | 0 | 8460288 |".format(label, value) for label, value in rows) + "\n")
            return self.tcl.call("parse_used", str(path))

    def common(self):
        return [("CLB LUTs*", 235874), ("LUT as Logic", 235335), ("LUT as Memory", 539),
                ("Register as Flip Flop", 147144), ("Register as Latch", 0)]

    def test_versal_counts_and_imux_rows(self):
        result = self.parse(self.common() + [("Registers", 147144), ("DSP Slices", 7),
                                           ("URAM", 53), ("URAM Imux registers", 0), ("DSP Imux registers", 0)])
        for key, expected in {"registers": 147144, "clb_luts": 235874, "dsps": 7, "uram": 53}.items():
            self.assertEqual(int(self.tcl.call("dict", "get", result, key)), expected)

    def test_older_labels_and_footnotes(self):
        for label in ("CLB Registers", "Slice Registers*"):
            with self.subTest(label=label):
                result = self.parse(self.common() + [(label, 147144), ("DSPs*", 4), ("URAM*", 6)])
                self.assertEqual(int(self.tcl.call("dict", "get", result, "registers")), 147144)
                self.assertEqual(int(self.tcl.call("dict", "get", result, "uram")), 6)

    def test_missing_mandatory_category_still_fails(self):
        with self.assertRaisesRegex(tkinter.TclError, "Missing native utilization row registers"):
            self.parse(self.common())


if __name__ == "__main__":
    unittest.main()
