import json
import os
from pathlib import Path
import subprocess
import unittest

from engine.zone_game import ZoneGame


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "godot" / "data" / "scenarios"
SCENARIO = json.loads((DATA / "zone_duel.json").read_text())
CASES = json.loads((DATA / "zone_duel_cases.json").read_text())


def assert_subset(test, expected, actual):
    for key, value in expected.items():
        if isinstance(value, dict):
            assert_subset(test, value, actual[key])
        else:
            test.assertEqual(value, actual[key])


def run_cases():
    output = []
    for case in CASES:
        game = ZoneGame(dict(SCENARIO, **case.get("scenario_override", {})))
        steps = []
        for command in case["commands"]:
            result = game.apply(command)
            steps.append({"result": result, "state": game.snapshot()})
        output.append({"name": case["name"], "steps": steps})
    return output


class TestZoneGame(unittest.TestCase):
    def test_scenarios(self):
        for case, result in zip(CASES, run_cases()):
            with self.subTest(case=case["name"]):
                self.assertEqual(case["results"], [step["result"] for step in result["steps"]])
                assert_subset(self, case["final"], result["steps"][-1]["state"])

    def test_invalid_scenario(self):
        scenario = dict(SCENARIO, routes=[["1", "missing"]])
        with self.assertRaises(ValueError):
            ZoneGame(scenario)
        for objective in ({"id": "", "zone": "13", "exit_zone": "1"},
                          {"id": "obj", "zone": "missing", "exit_zone": "1"},
                          {"id": "obj", "zone": "13", "exit_zone": "missing"}):
            with self.subTest(objective=objective), self.assertRaises(ValueError):
                ZoneGame(dict(SCENARIO, objective=objective))

    def test_optional_objective_and_pickup_at_exit(self):
        game = ZoneGame({key: value for key, value in SCENARIO.items() if key != "objective"})
        self.assertEqual(game.apply({"type": "pickup", "actor": "conan"}), "no_object")
        same_zone = dict(SCENARIO, objective={"id": "item", "zone": "1", "exit_zone": "1"})
        game = ZoneGame(same_zone)
        self.assertEqual(game.apply({"type": "pickup", "actor": "conan"}), "ok")
        self.assertEqual(game.winner, "heroes")

    def test_rejected_commands_do_not_change_state(self):
        for case in CASES:
            game = ZoneGame(dict(SCENARIO, **case.get("scenario_override", {})))
            for command in case["commands"]:
                before = game.snapshot()
                result = game.apply(command)
                if result != "ok":
                    with self.subTest(case=case["name"], command=command):
                        self.assertEqual(before, game.snapshot())

    @unittest.skipUnless(os.environ.get("GODOT_BIN"), "Set GODOT_BIN to run cross-engine conformance")
    def test_godot_matches_every_step(self):
        proc = subprocess.run(
            [os.environ["GODOT_BIN"], "--headless", "--path", str(ROOT / "godot"),
             "--script", "res://scripts/zone_conformance.gd"],
            capture_output=True, text=True, timeout=60, check=True,
        )
        lines = [line for line in proc.stdout.splitlines() if line.startswith("ZONE_CONFORMANCE=")]
        self.assertEqual(len(lines), 1, proc.stdout + proc.stderr)
        self.assertEqual(run_cases(), json.loads(lines[0].split("=", 1)[1]))


if __name__ == "__main__":
    unittest.main()
