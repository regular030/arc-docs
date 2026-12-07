"""D1 sweep fixture tests; no solver or native automation is simulated here."""

import unittest
from pathlib import Path

import aedt_prepare_pb13_sweep as sweep
import aedt_run_pb13_case as runner
import test_aedt_run_pb13_case as fixtures


class D1SweepTests(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.FreshPb13Tests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.folder, self.original, self.s2p = fixture.folder, fixture.original, fixture.s2p
        designer = self.folder.parent / "p.siwaveresults" / "Designer"
        designer.mkdir(parents=True)
        self.original.rename(designer / self.original.name)
        self.s2p.rename(designer / self.s2p.name)
        self.original = designer / "p74a.sp"
        self.s2p = designer / "p74a.s2p"
        # Fixture's quoted Touchstone path must match the moved input.
        text = self.original.read_text()
        self.original.write_text(text.replace(str(self.folder / "p74a.s2p"), str(self.s2p)))
        self.folder = designer

    def test_prepares_all_four_without_solving_or_changing_originals(self):
        original = runner.sha256(self.original)
        network = runner.sha256(self.s2p)
        source = self.folder.parent.parent
        values = sweep.prepare_all(vars(runner), original, network, str(source))
        self.assertEqual([v["case_stem"] for v in values], ["p74b", "p74r", "p74s", "p74t"])
        self.assertEqual([v["driver_resistance_ohm"] for v in values], [0, 33, 47, 68])
        self.assertTrue(all(Path(v["netlist_path"]).is_file() for v in values))
        self.assertTrue(all(not Path(v["output_dir"]).exists() for v in values))
        self.assertEqual(runner.sha256(self.original), original)
        self.assertEqual(runner.sha256(self.s2p), network)

    def test_existing_fourth_target_blocks_before_creating_first(self):
        (self.folder / "p74t.sp").write_text("preserve")
        with self.assertRaisesRegex(ValueError, "already exists"):
            sweep.prepare_all(
                vars(runner),
                runner.sha256(self.original),
                runner.sha256(self.s2p),
                str(self.folder.parent.parent),
            )
        self.assertFalse((self.folder / "p74b.sp").exists())
