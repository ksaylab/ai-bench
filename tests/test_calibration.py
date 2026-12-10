import csv
import json
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from aibench import calibration, cases, client, run, verdict
from tests.test_run import QUIET, FakeServer, pinned, read

ANCHORS = {"ceil-a": "ceiling", "ceil-b": "ceiling", "floor-x": "floor"}
PINNED = {"order": ["host/fp8"], "allow_fallbacks": False, "require_parameters": True}


class TestRelativeScores(unittest.TestCase):
    def test_pct_of_ceiling_and_normalized(self):
        ref = {"ceiling": 95.0, "floor": 35.0}
        self.assertEqual(verdict.relative(65.0, ref), (95.0, 35.0, 68.4, 50.0, 1))
        self.assertEqual(verdict.relative(35.0, ref)[3], 0.0)
        self.assertEqual(verdict.relative(95.0, ref)[3], 100.0)
        self.assertEqual(verdict.relative(20.0, ref)[3], -25.0)  # below the floor: not clamped
        self.assertEqual(verdict.relative(50.0, None), ("", "", "", "", ""))
        self.assertEqual(verdict.relative(50.0, {"ceiling": 60.0, "floor": 60.0})[3], "")

    def test_reference_uses_the_best_ceiling_and_the_floor(self):
        rows = [{"use_case": "coding", "battery": "b1", "model": "a", "role": "ceiling", "score_pct": 90.0},
                {"use_case": "coding", "battery": "b1", "model": "b", "role": "ceiling", "score_pct": 96.0},
                {"use_case": "coding", "battery": "b1", "model": "f", "role": "floor", "score_pct": 30.0},
                {"use_case": "rag", "battery": "b2", "model": "a", "role": "ceiling", "score_pct": 99.0}]
        ref = calibration.reference(rows)
        self.assertEqual(ref, {("coding", "b1"): {"ceiling": 96.0, "ceiling_model": "b", "floor": 30.0}})

    def test_a_reference_anchor_is_shown_but_does_not_move_the_ruler(self):
        rows = [{"use_case": "coding", "battery": "b1", "model": "a", "role": "ceiling", "score_pct": 90.0},
                {"use_case": "coding", "battery": "b1", "model": "f", "role": "floor", "score_pct": 30.0},
                {"use_case": "coding", "battery": "b1", "model": "r", "role": "reference", "score_pct": 10.0},
                {"use_case": "coding", "battery": "b1", "model": "r2", "role": "reference", "score_pct": 99.0}]
        self.assertEqual(calibration.reference(rows),
                         {("coding", "b1"): {"ceiling": 90.0, "ceiling_model": "a", "floor": 30.0}})

    def test_scores_and_anchors_carry_the_battery_version_next_to_the_hash(self):
        self.assertEqual(verdict.SCORE_COLUMNS[3:5], ["battery", "battery_version"])
        self.assertEqual(calibration.ANCHOR_COLUMNS[1:3], ["battery", "battery_version"])
        rows = [{"run_id": "r", "machine": "m", "model": "x", "use_case": "chat_pt", "case": f"c{i}", "rep": rep,
                 "passed": 1, "reason": "", "time_s": 1, "tok_s": 1, "cost_usd": "", "battery": "c44d435a4459"}
                for rep in range(3) for i in range(5)]
        self.assertEqual(verdict.scores(rows, {})[0]["battery_version"], "v3")
        a = calibration.anchor_scores([{**r, "model": "f", "role": "floor"} for r in rows])
        self.assertEqual(a[0]["battery_version"], "v3")

    def test_the_verdict_table_names_the_battery_versions(self):
        rows = [{"run_id": "r", "machine": "m", "model": "x", "use_case": "chat_pt", "case": f"c{i}", "rep": rep,
                 "passed": 1, "reason": "", "time_s": 1, "tok_s": 1, "cost_usd": "", "battery": "c44d435a4459"}
                for rep in range(3) for i in range(5)]
        s = verdict.scores(rows, {})
        md = verdict.markdown(verdict.verdicts(s), s)
        self.assertIn("Batteries: Chat & summaries in Portuguese v3 (`c44d435a4459`).", md)

    def test_not_calibrated_battery_has_no_verdict(self):
        rows = [{"run_id": "r", "machine": "m", "model": "x", "use_case": "coding", "case": f"c{i}", "rep": rep,
                 "passed": 1, "reason": "", "time_s": 1, "tok_s": 1, "cost_usd": "", "battery": "b1"}
                for rep in range(3) for i in range(5)]
        s = verdict.scores(rows, {("coding", "b1"): {"ceiling": 100.0, "floor": 60.0}})[0]
        self.assertEqual((s["verdict"], s["calibrated"]), ("Not calibrated", 0))
        s = verdict.scores(rows, {("coding", "b1"): {"ceiling": 100.0, "floor": 20.0}})[0]
        self.assertEqual((s["verdict"], s["calibrated"], s["normalized"]), ("Good for", 1, 100.0))
        s = verdict.scores(rows, {("coding", "other"): {"ceiling": 100.0, "floor": 20.0}})[0]
        self.assertEqual((s["pct_of_ceiling"], s["calibrated"]), ("", ""))  # other battery version: no reference


class TestTiersAndPruning(unittest.TestCase):
    def rows(self, results):
        """results: {(model, role): {case: [passed per repeat]}}"""
        out = []
        for (model, role), by_case in results.items():
            for case, reps in by_case.items():
                for rep, p in enumerate(reps):
                    out.append({"run_id": "r", "machine": "openrouter", "model": model, "role": role,
                                "use_case": "coding", "case": case, "tier": "easy", "rep": rep, "passed": p,
                                "battery": "b1"})
        return out

    def test_discrimination_check(self):
        rows = self.rows({
            ("c1", "ceiling"): {"easy": [1, 1, 1], "broken": [0, 0, 0], "split": [1, 1, 1], "good": [1, 1, 0]},
            ("c2", "ceiling"): {"easy": [1, 1, 1], "broken": [0, 0, 0], "split": [0, 0, 0], "good": [1, 1, 1]},
            ("f", "floor"): {"easy": [1, 1, 1], "broken": [0, 0, 0], "split": [0, 0, 0], "good": [0, 1, 0]}})
        battery = [{"use_case": "coding", "id": i, "tier": "easy"} for i in ("easy", "broken", "split", "good")]
        per_case, summary = calibration.pruning(rows, battery)
        actions = {r["case"]: r["action"] for r in per_case}
        self.assertEqual(actions, {"easy": "too_easy", "broken": "suspect", "split": "ceilings_disagree",
                                   "good": "keep"})
        self.assertEqual((summary["coding"]["kept"], summary["coding"]["too_easy"]), (2, 1))
        self.assertIn("add 13 to 18", summary["coding"]["advice"])
        md = calibration.pruning_markdown(per_case, summary)
        self.assertIn("`broken`", md)
        self.assertNotIn("`good`", md)

    def test_summary_counts_only_the_current_battery_version(self):
        old = self.rows({("c1", "ceiling"): {"a": [1, 1, 1], "b": [1, 1, 1]}, ("f", "floor"): {"a": [1, 1, 1], "b": [1, 1, 1]}})
        new = self.rows({("c1", "ceiling"): {"a": [1, 1, 1], "b": [1, 1, 0]}, ("f", "floor"): {"a": [1, 1, 1], "b": [0, 0, 0]}})
        for r in new:
            r["battery"] = "b2"
        battery = [{"use_case": "coding", "id": i, "tier": "easy"} for i in ("a", "b")]
        per_case, summary = calibration.pruning(old + new, battery, current={"coding": "b2"})
        s = summary["coding"]
        self.assertEqual((s["checked"], s["too_easy"], s["kept"]), (2, 1, 1))  # not 4 checked, 3 too easy
        self.assertEqual({(r["battery"], r["case"]) for r in per_case if r["action"] == "too_easy"},
                         {("b1", "a"), ("b1", "b"), ("b2", "a")})               # the CSV keeps the history
        md = calibration.pruning_markdown(per_case, summary, current={"coding": "b2"})
        self.assertEqual(md.count("| `coding` | `a` |"), 1)                     # act on the current version only
        self.assertNotIn("| `coding` | `b` |", md)

    def test_a_reference_anchor_does_not_decide_the_pruning_but_is_reported(self):
        rows = self.rows({("c1", "ceiling"): {"easy": [1, 1, 1], "hard": [1, 1, 1]},
                          ("f", "floor"): {"easy": [1, 1, 1], "hard": [0, 0, 0]},
                          ("r", "reference"): {"easy": [0, 0, 0], "hard": [1, 1, 1]}})
        per_case, _ = calibration.pruning(rows, [{"use_case": "coding", "id": i, "tier": "easy"} for i in ("easy", "hard")])
        by = {r["case"]: r for r in per_case}
        self.assertEqual((by["easy"]["action"], by["hard"]["action"]), ("too_easy", "keep"))
        self.assertEqual((by["easy"]["reference"], by["hard"]["reference"]), ("r 0/3", "r 3/3"))
        self.assertIn("reference", calibration.PRUNING_COLUMNS)

    def test_only_anchor_results_decide(self):
        self.assertEqual(calibration.classify({"local": ("", 3, 3)})[0], "")

    def test_scores_per_tier_and_the_tier_qualifier(self):
        rows = []
        for rep in range(3):
            for i, tier in enumerate(["easy"] * 6 + ["medium"] * 3 + ["hard"] * 1):
                rows.append({"run_id": "r", "machine": "m", "model": "x", "use_case": "coding", "case": f"c{i}",
                             "tier": tier, "rep": rep, "passed": int(tier != "hard" and not (tier == "medium" and
                                                                                             i == 6)),
                             "reason": "", "time_s": 1, "tok_s": 1, "cost_usd": ""})
        s = verdict.scores(rows)[0]
        self.assertEqual((s["easy_pct"], s["medium_pct"], s["hard_pct"]), (100.0, 66.7, 0.0))
        self.assertEqual((s["score_pct"], s["verdict"], s["tier_qualifier"]), (80.0, "Good for", "easy only"))
        self.assertEqual(verdict.verdicts([s])[0]["good_for"], "Coding (easy only) (borderline)")
        self.assertEqual(verdict.tier_qualifier({"easy": 100.0, "medium": 90.0, "hard": 50.0}, 80), "easy and medium")
        self.assertEqual(verdict.tier_qualifier({"easy": 100.0, "medium": 90.0}, 80), "")


class Models(BaseHTTPRequestHandler):
    def do_GET(self):
        data = json.dumps({"data": [{"id": "ceil-a", "pricing": {"prompt": "0.0000016", "completion": "0.0000032"},
                                     "supported_parameters": ["tools", "seed", "temperature"]}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class GuardedModels(Models):
    """A /models behind a token, like a local proxy in front of OpenRouter: 401 without `Authorization: Bearer test-token`."""
    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer test-token":
            self.send_response(401)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        data = json.dumps({"data": [{"id": "z-ai/glm-5.3-flash",
                                     "pricing": {"prompt": "0.0000004", "completion": "0.0000016"}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class TestAnchorRuns(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "episodes" / "99-test" / "results").mkdir(parents=True)
        for target, value in ((run, "EPISODES"), (calibration, "CALIBRATION")):
            p = mock.patch.object(target, value, self.tmp / value.lower())
            p.start()
            self.addCleanup(p.stop)
        FakeServer.requests.clear()
        FakeServer.bad_models = set()

    def serve(self, handler):
        srv = HTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/v1"

    def test_anchors_toml_has_two_ceilings_the_floor_and_a_reference(self):
        a = {x["name"]: x for x in calibration.anchors()}
        self.assertEqual({n: x["role"] for n, x in a.items()},
                         {"deepseek/deepseek-v4-pro": "ceiling", "z-ai/glm-5.3-flash": "ceiling",
                          "mistralai/ministral-3b-2512": "floor", "ibm-granite/granite-4.2-8b": "reference",
                          "qwen/qwen3-vl-235b-a22b-instruct": "ceiling"})
        run.check_sampling(list(a), {n: x["sampling"] for n, x in a.items()})
        run.check_provider(list(a), {n: x.get("provider") for n, x in a.items()})
        run.check_reasoning(list(a), {n: x.get("reasoning") for n, x in a.items()})
        self.assertEqual({n: (x.get("reasoning") or {}).get("effort") for n, x in a.items()},
                         {"deepseek/deepseek-v4-pro": "high", "z-ai/glm-5.3-flash": "max",
                          "mistralai/ministral-3b-2512": None,  # the floor's only endpoint has no reasoning
                          "ibm-granite/granite-4.2-8b": None,   # thinking modes, no effort levels
                          "qwen/qwen3-vl-235b-a22b-instruct": None})  # an instruct model: no reasoning
        self.assertEqual(a["ibm-granite/granite-4.2-8b"]["reasoning"], {"enabled": True})

    def test_prices_come_from_the_public_model_list(self):
        info = client.models_info(["ceil-a", "gone"], url=self.serve(Models))
        self.assertEqual(info["ceil-a"]["usd_per_1m_input"], 1.6)
        self.assertEqual(info["ceil-a"]["usd_per_1m_output"], 3.2)
        self.assertIn("error", info["gone"])

    def test_prices_are_read_through_a_proxy_that_wants_the_key(self):
        # through a local proxy, /models without the key gave HTTP 401 and calibrate recorded no prices
        url = self.serve(GuardedModels)
        with self.assertRaises(client.ClientError):
            client.models_info(["z-ai/glm-5.3-flash"], url=url)
        info = client.models_info(["z-ai/glm-5.3-flash"], url=url, key="test-token")
        self.assertEqual(info["z-ai/glm-5.3-flash"]["usd_per_1m_output"], 1.6)

    def test_calibrate_sends_the_key_when_it_reads_the_prices(self):
        from aibench import __main__ as cli
        url = self.serve(GuardedModels)
        with mock.patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-token"}), \
                mock.patch.object(run, "run", return_value=self.tmp) as fake_run, \
                mock.patch("sys.stdout"), mock.patch("sys.stderr"), \
                mock.patch.object(Path, "read_text", return_value=""):
            cli.main(["calibrate", "--url", url, "--models", "z-ai/glm-5.3-flash", "--use-cases", "coding"])
        info = fake_run.call_args.kwargs["model_info"]
        self.assertEqual(info["z-ai/glm-5.3-flash"]["usd_per_1m_input"], 0.4)

    def test_an_anchor_run_pins_one_provider_and_records_who_answered(self):
        url = self.serve(FakeServer)
        with mock.patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-token"}), \
                mock.patch.object(run.env, "capture", return_value={}):
            d = run.run(None, "openrouter", ["ceil-a"], url=url, use_cases={"agent"}, sampling=pinned("ceil-a"),
                        providers={"ceil-a": PINNED}, anchors={"ceil-a": "ceiling"}, root=calibration.CALIBRATION,
                        **QUIET)
        self.assertTrue(FakeServer.requests)
        self.assertTrue(all(p["provider"] == PINNED for p in FakeServer.requests))
        meta = json.loads((d / "meta.json").read_text())
        self.assertEqual(meta["anchors"]["ceil-a"]["provider"], PINNED)
        lines = [json.loads(line) for line in (d / "responses.jsonl").read_text().splitlines()]
        self.assertEqual({line["provider"] for line in lines}, {"FakeHost"})

    def test_an_anchor_run_pins_the_reasoning_effort_only_where_it_is_set(self):
        url = self.serve(FakeServer)
        with mock.patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-token"}), \
                mock.patch.object(run.env, "capture", return_value={}):
            d = run.run(None, "openrouter", ["ceil-a", "floor-x"], url=url, use_cases={"agent"},
                        sampling=pinned("ceil-a", "floor-x"), providers={"ceil-a": PINNED, "floor-x": PINNED},
                        reasoning={"ceil-a": {"effort": "max"}}, anchors={"ceil-a": "ceiling", "floor-x": "floor"},
                        root=calibration.CALIBRATION, **QUIET)
        sent = {(p["model"], json.dumps(p["reasoning"])) for p in FakeServer.requests}
        self.assertEqual(sent, {("ceil-a", '{"effort": "max"}'), ("floor-x", "null")})
        self.assertTrue(all(p["provider"] == PINNED for p in FakeServer.requests))
        meta = json.loads((d / "meta.json").read_text())
        self.assertEqual(meta["anchors"]["ceil-a"]["reasoning"], {"effort": "max"})
        self.assertNotIn("reasoning", meta["anchors"]["floor-x"])

    def test_anchor_use_cases(self):
        toml = self.tmp / "anchors.toml"
        toml.write_text('[[anchor]]\nname = "text"\nrole = "ceiling"\n'
                        '[[anchor]]\nname = "eyes"\nrole = "floor"\nimages = true\n'
                        '[[anchor]]\nname = "docs-only"\nrole = "ceiling"\nimages = true\nuse_cases = ["docs"]\n',
                        encoding="utf-8")
        a = {x["name"]: x for x in calibration.anchors(toml)}
        default = set(cases.DEFAULT_USE_CASES)
        self.assertEqual(calibration.anchor_use_cases(a["text"]), default)
        self.assertEqual(calibration.anchor_use_cases(a["eyes"]), default | {"docs"})
        self.assertEqual(calibration.anchor_use_cases(a["docs-only"]), {"docs"})
        self.assertEqual([x["name"] for x in calibration.anchors_for({"docs"}, toml)], ["eyes", "docs-only"])
        self.assertEqual([x["name"] for x in calibration.anchors_for({"rag"}, toml)], ["text", "eyes"])

    def test_calibrate_docs_picks_only_image_anchors(self):
        self.assertEqual({x["name"] for x in calibration.anchors_for({"docs"})},
                         {"z-ai/glm-5.3-flash", "qwen/qwen3-vl-235b-a22b-instruct", "mistralai/ministral-3b-2512"})
        self.assertNotIn("qwen/qwen3-vl-235b-a22b-instruct",
                         {x["name"] for x in calibration.anchors_for(set(cases.DEFAULT_USE_CASES))})
        from aibench import __main__ as cli
        with mock.patch("sys.stdout"):
            self.assertEqual(cli.main(["calibrate", "--simulate", "--use-cases", "docs"]), 0)
        meta = json.loads(next((self.tmp / "calibration" / "runs").glob("*/meta.json")).read_text())
        self.assertEqual(set(meta["models"]), {x["name"] for x in calibration.anchors_for({"docs"})})

    def test_mixed_use_cases_with_different_anchors_are_refused(self):
        from aibench import __main__ as cli
        with mock.patch("sys.stdout"), mock.patch("sys.stderr") as err:
            self.assertEqual(cli.main(["calibrate", "--simulate", "--models", "deepseek/deepseek-v4-pro",
                                       "--use-cases", "docs"]), 1)
            self.assertIn("deepseek/deepseek-v4-pro", "".join(c.args[0] for c in err.write.call_args_list))
        with mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            self.assertEqual(cli.main(["calibrate", "--simulate", "--use-cases", "docs,rag",
                                       "--models", "qwen/qwen3-vl-235b-a22b-instruct"]), 1)
        with mock.patch("sys.stdout"), mock.patch("sys.stderr") as err:
            # no --models: the docs ruler and the rag ruler are different anchors, so it is refused, not narrowed
            self.assertEqual(cli.main(["calibrate", "--simulate", "--use-cases", "docs,rag"]), 1)
            self.assertIn("docs apart", "".join(c.args[0] for c in err.write.call_args_list))
        self.assertFalse((self.tmp / "calibration" / "runs").exists())

    def test_the_pruning_report_covers_docs(self):
        seen = {}
        real = calibration.write_pruning
        def spy(rows, battery_cases, root, current):
            seen["batteries"] = {c["use_case"] for c in battery_cases}
            return real(rows, battery_cases, root, current)
        with mock.patch.object(calibration, "write_pruning", spy):
            calibration.consolidate()
        self.assertIn("docs", seen["batteries"])

    def test_the_vision_ceiling_never_moves_the_text_ruler(self):
        rows = [{"use_case": "rag", "battery": "b1", "model": "glm", "role": "ceiling", "score_pct": 90.0},
                {"use_case": "rag", "battery": "b1", "model": "floor", "role": "floor", "score_pct": 30.0},
                {"use_case": "docs", "battery": "d1", "model": "qwen-vl", "role": "ceiling", "score_pct": 99.0},
                {"use_case": "docs", "battery": "d1", "model": "floor", "role": "floor", "score_pct": 20.0}]
        ref = calibration.reference(rows)
        self.assertEqual(ref[("rag", "b1")]["ceiling"], 90.0)
        self.assertEqual(ref[("docs", "d1")]["ceiling_model"], "qwen-vl")

    def test_calibrate_gives_the_anchors_room_to_reason(self):
        # the first anchor run cut deepseek-v4-pro at 8192 tokens while it reasoned on humaneval_129: a cut ceiling
        # fails for lack of room, not of skill, and lowers the ruler of every battery
        from aibench import __main__ as cli
        with mock.patch("sys.stdout"):
            cli.main(["calibrate", "--simulate", "--use-cases", "coding", "--models", "z-ai/glm-5.3-flash"])
        meta = json.loads(next((self.tmp / "calibration" / "runs").glob("*/meta.json")).read_text())
        self.assertEqual(meta["max_tokens"], 32768)

    def test_a_few_cases_by_id_make_a_smoke_run(self):
        # screening a few cases on the anchors: a partial battery would give a misleading battery score
        picked = ["weather_call", "is_palindrome"]
        with self.assertRaises(run.RunError):
            run.run(None, "openrouter", ["ceil-a"], simulate=True, case_ids=picked, anchors={"ceil-a": "ceiling"},
                    root=calibration.CALIBRATION, **QUIET)
        d = run.run(None, "openrouter", ["ceil-a"], simulate=True, smoke=True, case_ids=picked,
                    anchors={"ceil-a": "ceiling"}, root=calibration.CALIBRATION, **QUIET)
        meta = json.loads((d / "meta.json").read_text())
        self.assertEqual(sorted(meta["cases"]), sorted(picked))
        self.assertEqual(meta["use_cases"], ["agent", "coding"])
        self.assertFalse(meta["publishable"])

    def test_unknown_case_ids_are_refused(self):
        with self.assertRaisesRegex(run.RunError, "no_such_case"):
            run.run(None, "openrouter", ["ceil-a"], simulate=True, smoke=True,
                    case_ids=["weather_call", "no_such_case"], anchors={"ceil-a": "ceiling"},
                    root=calibration.CALIBRATION, **QUIET)
        with self.assertRaisesRegex(run.RunError, "weather_call"):  # an agent case, outside --use-cases coding
            run.run(None, "openrouter", ["ceil-a"], simulate=True, smoke=True, use_cases={"coding"},
                    case_ids=["weather_call"], anchors={"ceil-a": "ceiling"}, root=calibration.CALIBRATION, **QUIET)

    def test_calibrate_passes_the_case_filter(self):
        from aibench import __main__ as cli
        with mock.patch("sys.stdout"):
            cli.main(["calibrate", "--simulate", "--smoke", "--runs", "1", "--models", "z-ai/glm-5.3-flash",
                      "--cases", "weather_call,is_palindrome"])
        meta = json.loads(next((self.tmp / "calibration" / "runs").glob("*/meta.json")).read_text())
        self.assertEqual(sorted(meta["cases"]), ["is_palindrome", "weather_call"])

    def test_unknown_reasoning_keys_are_refused(self):
        with self.assertRaises(run.RunError):
            run.run(None, "openrouter", ["ceil-a"], use_cases={"coding"}, simulate=True,
                    reasoning={"ceil-a": {"effort": "max", "efort": "high"}}, anchors={"ceil-a": "ceiling"},
                    root=calibration.CALIBRATION, **QUIET)

    def test_an_anchor_run_without_one_pinned_provider_needs_smoke(self):
        loose = (None, {"order": ["host/fp8"]}, {**PINNED, "order": []}, {**PINNED, "allow_fallbacks": True},
                 {**PINNED, "require_parameters": False}, {**PINNED, "note": "sent to OpenRouter as is"})
        for provider in loose:
            with self.subTest(provider=provider), self.assertRaises(run.RunError):
                run.run(None, "openrouter", ["ceil-a"], url="http://127.0.0.1:9/v1", sampling=pinned("ceil-a"),
                        providers={"ceil-a": provider}, anchors={"ceil-a": "ceiling"}, root=calibration.CALIBRATION,
                        **QUIET)
        run.run(None, "openrouter", ["ceil-a"], use_cases={"coding"}, simulate=True, anchors={"ceil-a": "ceiling"},
                root=calibration.CALIBRATION, **QUIET)

    def test_the_judge_cannot_be_an_anchor(self):
        with self.assertRaises(run.RunError):
            run.run("99-test", "pc-rtx2060", ["m1"], judge_model="z-ai/glm-5.3-flash", simulate=True, **QUIET)

    def test_anchor_run_then_episode_scores_relative_to_the_anchors(self):
        url = self.serve(FakeServer)
        FakeServer.bad_models = {"floor-x", "weak"}
        with mock.patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-token"}), \
                mock.patch.object(run.env, "capture", return_value={}):
            d = run.run(None, "openrouter", list(ANCHORS), url=url, use_cases={"coding", "agent"},
                        sampling=pinned(*ANCHORS), providers={n: PINNED for n in ANCHORS}, anchors=ANCHORS,
                        root=calibration.CALIBRATION, label="anchors",
                        model_info={"ceil-a": {"usd_per_1m_input": 1.6}}, **QUIET)
        meta = json.loads((d / "meta.json").read_text())
        self.assertEqual(meta["anchors"]["ceil-a"], {"role": "ceiling", "usd_per_1m_input": 1.6, "provider": PINNED})
        self.assertEqual(meta["anchors"]["floor-x"]["role"], "floor")
        self.assertTrue(all(p["auth"] == "Bearer test-token" for p in FakeServer.requests))
        self.assertNotIn("test-token", json.dumps(meta) + (d / "executions.csv").read_text())
        path, n, ref = calibration.consolidate()
        self.assertEqual(n, len(read(d / "executions.csv")))
        self.assertEqual({k[0]: (v["ceiling"], v["floor"]) for k, v in ref.items()},
                         {"coding": (100.0, 0.0), "agent": (100.0, 0.0)})
        self.assertEqual({r["role"] for r in read(path)}, {"ceiling", "floor"})
        # an episode run on the same battery version gets the relative columns; anchors never appear there
        with mock.patch.object(run.env, "capture", return_value={}):
            e = run.run("99-test", "pc-rtx2060", ["good", "weak"], url=url, use_cases={"coding", "agent"},
                        sampling=pinned("good", "weak"), **QUIET)
        s = {(r["model"], r["use_case"]): r for r in read(e / "scores.csv")}
        self.assertEqual((s["good", "coding"]["pct_of_ceiling"], s["good", "coding"]["normalized"]), ("100.0", "100.0"))
        self.assertEqual((s["weak", "agent"]["pct_of_ceiling"], s["weak", "agent"]["normalized"]), ("0.0", "0.0"))
        self.assertEqual(s["good", "coding"]["calibrated"], "1")
        _, merged, _ = run.consolidate("99-test")
        self.assertEqual({r["model"] for r in read(run.EPISODES / "99-test" / "results" / "scores.csv")},
                         {"good", "weak"})
        self.assertTrue(merged)

    def test_runs_of_different_battery_versions_are_not_merged(self):
        url = self.serve(FakeServer)
        with mock.patch.object(run.env, "capture", return_value={}):
            d = run.run("99-test", "pc-rtx2060", ["m1"], url=url, use_cases={"agent"}, sampling=pinned("m1"),
                        **QUIET)
        other = d.parent / (d.name + "-b")
        shutil.copytree(d, other)
        rows = read(other / "executions.csv")
        for r in rows:
            r["battery"] = "000000000000"
        run.write_csv(other / "executions.csv", run.COLUMNS, rows)
        with self.assertRaises(run.RunError):
            run.consolidate("99-test")


if __name__ == "__main__":
    unittest.main()
