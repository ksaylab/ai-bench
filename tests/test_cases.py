import hashlib
import json
import unittest

from aibench import cases, schema, text

ALL = cases.load()
DOCS = cases.load({"docs"})


class TestBatteries(unittest.TestCase):
    def test_every_use_case_has_a_battery(self):
        self.assertEqual({c["use_case"] for c in ALL + DOCS}, set(cases.USE_CASES))
        for uc in cases.USE_CASES:
            self.assertGreaterEqual(sum(c["use_case"] == uc for c in ALL + DOCS), 5, uc)

    def test_every_case_has_a_tier(self):
        for c in ALL:
            self.assertIn(c["tier"], cases.TIERS, c["id"])

    def test_a_case_without_a_tier_is_refused(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            for uc in cases.USE_CASES:
                (Path(d) / f"{uc}.jsonl").write_text("")
            (Path(d) / "coding.jsonl").write_text(json.dumps({"id": "x", "kind": "code"}) + "\n")
            with self.assertRaises(ValueError):
                cases.load(["coding"], folder=d)

    def test_battery_version_changes_with_the_files_and_the_rag_size(self):
        self.assertEqual(cases.battery_hash("coding"), cases.battery_hash("coding"))
        self.assertNotEqual(cases.battery_hash("rag", 3000), cases.battery_hash("rag", 24000))
        self.assertEqual(cases.battery_hash("coding", 3000), cases.battery_hash("coding", 24000))

    def test_battery_version_changes_with_the_checker_version(self):
        # a checker rule that can flip a verdict makes a new battery version, as an edited case does
        from unittest import mock
        before = cases.battery_hash("chat_pt")
        with mock.patch.object(cases, "CHECKER_VERSION", cases.CHECKER_VERSION + 1):
            self.assertNotEqual(cases.battery_hash("chat_pt"), before)

    def test_a_time_a_fraction_or_a_number_is_one_word(self):
        # "14:02" counted as two words failed incident_summary at 61 words, 57 as a reader counts them
        self.assertEqual(text.words("Às 14:02, 100/100 conexões, R$ 1.234,56 em 40."),
                         ["Às", "14:02", "100/100", "conexões", "R", "1.234,56", "em", "40"])

    def test_a_markdown_heading_is_not_a_sentence(self):
        # explain_vpn: "# O que é uma VPN?" over three sentences was counted as four
        self.assertEqual(len(text.sentences("# O que é uma VPN?\n\nUma frase. Outra frase! Mais uma?")), 3)
        self.assertEqual(text.sentences("## Resumo\nO serviço caiu."), ["O serviço caiu."])
        self.assertEqual(len(text.words("# O que é uma VPN?\n\nUma frase.")), 7)  # still counted as words

    def test_an_initial_or_a_title_does_not_end_a_sentence(self):
        # false_premise_holiday: "quando D. Pedro I proclamou" was cut in two, four sentences for three
        self.assertEqual(len(text.sentences("Foi quando D. Pedro I proclamou a independência. Depois veio 1889.")), 2)
        self.assertEqual(len(text.sentences("O Dr. Silva e a Sra. Souza chegaram. A Profa. Lima saiu.")), 2)
        self.assertEqual(len(text.sentences("Ele chegou às 9 h. Ela saiu cedo. Fim.")), 3)  # lowercase: not an initial

    def test_ids_are_unique(self):
        ids = [c["id"] for c in ALL]
        self.assertEqual(len(ids), len(set(ids)))

    def test_good_example_passes_and_bad_example_fails(self):
        for c in ALL + DOCS:
            with self.subTest(case=c["id"]):
                ok, why = cases.check(c, c["example_good"])
                self.assertTrue(ok, why)
                self.assertFalse(cases.check(c, c["example_bad"])[0])

    def test_long_rag_document_is_deterministic(self):
        c = next(c for c in cases.load({"rag"}, context_words=2000) if c["id"] == "long_two_hops")
        again = next(c for c in cases.load({"rag"}, context_words=2000) if c["id"] == "long_two_hops")
        self.assertEqual(c["prompt"], again["prompt"])
        self.assertEqual(hashlib.sha256(c["prompt"].encode()).hexdigest()[:12],
                         hashlib.sha256(again["prompt"].encode()).hexdigest()[:12])
        bigger = next(c for c in cases.load({"rag"}, context_words=8000) if c["id"] == "long_two_hops")
        self.assertGreater(len(bigger["prompt"].split()), 7000)
        self.assertTrue(cases.check(bigger, bigger["example_good"])[0])

    def test_agent_cases_send_the_tools(self):
        for c in cases.load({"agent"}):
            if c["kind"] in ("tool_call", "tool_calls", "no_tool"):
                self.assertTrue(c["tool_specs"], c["id"])
                self.assertEqual(c["tool_specs"][0]["type"], "function")


class TestCodingPublic(unittest.TestCase):
    def test_public_cases_carry_source_and_license_and_are_in_the_notice(self):
        from pathlib import Path
        pub = cases.load(["coding_public"])
        self.assertTrue(9 <= len(pub) <= 12)
        notice = (Path(cases.CASES) / "coding_public" / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) OpenAI", (Path(cases.CASES) / "coding_public" / "LICENSE-HumanEval").read_text())
        for c in pub:
            self.assertIn(c["license"], ("MIT", "CC-BY-4.0"), c["id"])
            self.assertTrue(c["source"].startswith(("HumanEval/", "MBPP")), c["id"])
            self.assertIn(f"`{c['id']}`", notice)
        self.assertEqual({c["license"] for c in pub}, {"MIT", "CC-BY-4.0"})

    def test_public_cases_are_scored_but_never_get_a_verdict(self):
        from aibench import verdict
        rows = [{"run_id": "r", "machine": "m", "model": "x", "use_case": "coding_public", "case": f"c{i}",
                 "rep": rep, "passed": 1, "reason": "", "time_s": 1, "tok_s": 1, "cost_usd": ""}
                for rep in range(3) for i in range(5)]
        s = verdict.scores(rows)[0]
        self.assertEqual((s["score_pct"], s["verdict"]), (100.0, "Reference only"))
        v = verdict.verdicts([s])[0]
        self.assertEqual((v["coding_public_pct"], v["good_for"], v["not_good_for"]), (100.0, "", ""))


class TestCheckers(unittest.TestCase):
    def case(self, cid):
        return next(c for c in ALL if c["id"] == cid)

    def test_rag_needs_the_right_citation(self):
        c = self.case("single_passage")
        good = cases.as_answer(c["example_good"])["text"]
        self.assertFalse(cases.check(c, cases.CITATION.sub("", good))[0])        # no citation
        self.assertFalse(cases.check(c, cases.CITATION.sub("[4]", good))[0])     # wrong passage

    def test_rag_absent_answer_may_cite_what_the_document_does_cover(self):
        c = self.case("answer_absent")
        # glm-5.3-flash in the first anchor run: right answer, citing passages to show what the document covers
        glm = ("It is not in the document. None of the passages mention a maximum hotel rate per night that can be "
               "reimbursed. The passages only cover travel reimbursement filing deadlines [1][3], portal security "
               "[2][8], support desk hours [4] and office parking [5].")
        self.assertEqual(cases.check(c, glm), (True, ""))

    def test_rag_ignores_markdown_emphasis(self):
        # ministral-3b in the rag screening: right answer, failed only because "**not**" broke the phrase
        c = self.case("answer_absent")
        self.assertEqual(cases.check(c, "The maximum hotel rate per night is **not** in the document."), (True, ""))
        self.assertEqual(cases.check(c, "It is *not mentioned* in the passages."), (True, ""))

    def test_rag_absent_answer_with_an_invented_value_fails_even_when_it_says_absent(self):
        c = self.case("answer_absent")
        self.assertFalse(cases.check(c, "It is not stated, but passage [1] suggests 250 per night.")[0])
        self.assertFalse(cases.check(c, "Not in the document; usually $90 [2].")[0])
        self.assertFalse(cases.check(c, c["example_bad"])[0])

    def test_tool_call_wrong_enum_or_extra_call_fails(self):
        c = self.case("weather_call")
        good = cases.as_answer(c["example_good"])
        call = good["tool_calls"][0]
        bad_unit = {"text": "", "tool_calls": [{**call, "arguments": {**call["arguments"], "unit": "kelvin"}}]}
        self.assertFalse(cases.check(c, bad_unit)[0])
        self.assertFalse(cases.check(c, {"text": "", "tool_calls": [call, call]})[0])
        self.assertFalse(cases.check(c, {"text": "", "tool_calls": [{**call, "arguments": "{not json"}]})[0])

    def test_code_timeout_and_crash_fail(self):
        c = self.case("is_palindrome")
        self.assertFalse(cases.check(c, "```python\nwhile True:\n    pass\n```")[0])
        self.assertFalse(cases.check(c, "```python\nraise SystemExit(0)\n```")[0])

    def test_code_runs_without_the_callers_environment(self):
        c = {**self.case("is_palindrome"), "tests": "import os\nassert 'OPENROUTER_API_KEY' not in os.environ"}
        self.assertTrue(cases.check(c, "```python\nx = 1\n```")[0])

    def test_portuguese_cases_reject_english(self):
        c = self.case("explain_vpn")
        self.assertFalse(cases.check(c, "A VPN creates an encrypted tunnel between your computer and the network.")[0])

    def test_schema(self):
        s = {"type": "object", "required": ["a"], "additionalProperties": False,
             "properties": {"a": {"type": "string", "enum": ["x", "y"]}, "b": {"type": ["integer", "null"]}}}
        self.assertEqual(schema.errors({"a": "x", "b": None}, s), [])
        self.assertTrue(schema.errors({"a": "z"}, s))
        self.assertTrue(schema.errors({"a": "x", "c": 1}, s))
        self.assertTrue(schema.errors({"b": 1}, s))
        self.assertTrue(schema.errors({"a": "x", "b": True}, s))

    def test_thinking_is_ignored(self):
        self.assertEqual(text.final_answer("<think>maybe 5</think>The answer is 7"), "The answer is 7")

    def test_reasoning_written_in_the_answer_counts_as_answer(self):
        # no opening tag: the user sees the reasoning and the stray tag, so the checker reads them too
        self.assertEqual(text.final_answer("maybe 5, or 7\n</think>\nThe answer is 7"),
                         "maybe 5, or 7\n</think>\nThe answer is 7")


def weather(city):
    return {"name": "get_weather", "arguments": {"city": city, "unit": "celsius"}}


class TestAgentSteps(unittest.TestCase):
    """Several tool calls in one answer (`tool_calls`) and a fixed history of earlier calls and their results
    (`history`), so a single request can test the next step of an agent."""

    def setUp(self):
        reg = cases.tools_registry()
        self.specs = [{"type": "function", "function": reg[t]} for t in ("get_weather", "convert_currency")]
        self.c = {"id": "t", "kind": "tool_calls", "tool_specs": self.specs,
                  "expected": [weather("Recife"), weather("Natal")]}

    def test_several_calls_match_in_any_order(self):
        for calls in ([weather("Recife"), weather("Natal")], [weather("Natal"), weather("Recife")]):
            self.assertEqual(cases.check(self.c, {"text": "", "tool_calls": calls}), (True, ""))

    def test_a_missing_extra_repeated_or_wrong_call_fails(self):
        wrong_unit = {"name": "get_weather", "arguments": {"city": "Natal", "unit": "fahrenheit"}}
        for calls in ([weather("Recife")], [weather("Recife"), weather("Natal"), weather("Natal")],
                      [weather("Recife"), weather("Recife")], [weather("Recife"), wrong_unit],
                      [weather("Recife"), {"name": "get_weather", "arguments": {"city": "Natal"}}]):
            with self.subTest(calls=calls):
                self.assertFalse(cases.check(self.c, {"text": "", "tool_calls": calls})[0])

    def test_history_becomes_the_assistant_calls_and_the_tool_results(self):
        c = {"system": "S", "prompt": "Weather in Recife and Natal?",
             "history": [{"call": weather("Recife"), "result": {"temp_c": 29}},
                         {"call": weather("Natal"), "result": "28 C"}]}
        m = cases.messages(c)
        self.assertEqual([x["role"] for x in m], ["system", "user", "assistant", "tool", "assistant", "tool"])
        call = m[2]["tool_calls"][0]
        self.assertEqual((call["type"], call["function"]["name"]), ("function", "get_weather"))
        self.assertEqual(json.loads(call["function"]["arguments"]), {"city": "Recife", "unit": "celsius"})
        self.assertEqual(m[3]["tool_call_id"], call["id"])
        self.assertEqual(json.loads(m[3]["content"]), {"temp_c": 29})
        self.assertEqual(m[5]["content"], "28 C")
        ids = [m[2]["tool_calls"][0]["id"], m[4]["tool_calls"][0]["id"]]
        self.assertEqual(len(set(ids)), 2)
        for i in ids:  # Mistral's API (the floor anchor) wants exactly 9 letters or digits
            self.assertRegex(i, r"^[A-Za-z0-9]{9}$")

    def test_a_case_without_history_keeps_two_messages(self):
        self.assertEqual([x["role"] for x in cases.messages({"system": "S", "prompt": "P"})], ["system", "user"])


class TestDocs(unittest.TestCase):
    """Cases with an image (the docs battery): the image goes in the user message, and its bytes are part of the
    request and of the battery version."""

    CASE = {"id": "d1", "kind": "json_schema", "tier": "easy", "image": "docs/a.png",
            "prompt": "Leia o documento e responda só com JSON: {\"total\": número}.",
            "schema": {"type": "object", "properties": {"total": {"type": "number"}}, "required": ["total"]},
            "expected": {"total": 12.5}, "example_good": "{\"total\": 12.5}", "example_bad": "{\"total\": 21.5}"}

    def setUp(self):
        import shutil
        import tempfile
        from pathlib import Path
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        (self.dir / "docs").mkdir()
        (self.dir / "docs" / "a.png").write_bytes(b"\x89PNG first image")

    def write(self, *extra):
        lines = [self.CASE, *extra]
        (self.dir / "docs.jsonl").write_text("".join(json.dumps(c) + "\n" for c in lines), encoding="utf-8")
        return cases.load({"docs"}, folder=self.dir)

    def test_a_docs_case_needs_an_existing_image(self):
        (self.dir / "docs" / "a.png").unlink()
        with self.assertRaisesRegex(ValueError, "d1"):
            self.write()

    def test_messages_carry_text_then_image(self):
        import base64
        c = self.write()[0]
        content = cases.messages(c)[-1]["content"]
        self.assertEqual(content[0], {"type": "text", "text": self.CASE["prompt"]})
        self.assertEqual(content[1], {"type": "image_url", "image_url": {
            "url": "data:image/png;base64," + base64.b64encode(b"\x89PNG first image").decode()}})
        json.dumps(c)  # a loaded case stays plain JSON

    def test_image_mime_follows_the_extension(self):
        for name, mime in (("b.jpg", "image/jpeg"), ("c.jpeg", "image/jpeg"), ("d.JPG", "image/jpeg"),
                           ("e.png", "image/png")):
            (self.dir / "docs" / name).write_bytes(b"x")
            part = cases.image_part(self.dir / "docs" / name)
            self.assertTrue(part["image_url"]["url"].startswith(f"data:{mime};base64,"), name)
        (self.dir / "docs" / "f.gif").write_bytes(b"x")
        with self.assertRaises(ValueError):
            cases.image_part(self.dir / "docs" / "f.gif")
        with self.assertRaisesRegex(ValueError, "d2"):
            self.write({**self.CASE, "id": "d2", "image": "docs/f.gif"})

    def test_request_hash_changes_with_the_image_bytes(self):
        before = cases.request_hash(self.write()[0])
        self.assertEqual(before, cases.request_hash(self.write()[0]))
        (self.dir / "docs" / "a.png").write_bytes(b"\x89PNG other image")
        self.assertNotEqual(before, cases.request_hash(self.write()[0]))

    def test_battery_hash_changes_when_one_png_changes(self):
        self.write()
        (self.dir / "docs" / "b.png").write_bytes(b"unused image")
        before = cases.battery_hash("docs", folder=self.dir)
        (self.dir / "docs" / "b.png").write_bytes(b"unused image, one byte more")
        changed = cases.battery_hash("docs", folder=self.dir)
        self.assertNotEqual(before, changed)
        (self.dir / "docs" / "b.png").rename(self.dir / "docs" / "c.png")
        self.assertNotEqual(changed, cases.battery_hash("docs", folder=self.dir))

    def test_docs_is_not_a_default_use_case(self):
        self.assertIn("docs", cases.USE_CASES)
        self.assertNotIn("docs", cases.DEFAULT_USE_CASES)
        self.assertEqual({c["use_case"] for c in cases.load()}, set(cases.DEFAULT_USE_CASES))

    def test_docs_has_seven_cases_per_tier(self):
        self.assertEqual(len(DOCS), 21)
        for tier in cases.TIERS:
            self.assertEqual(sum(c["tier"] == tier for c in DOCS), 7, tier)

    def test_no_document_serves_two_docs_cases(self):
        # one document per case: a model that misreads one document loses one case, not several
        images = [c["image"] for c in DOCS]
        self.assertEqual(sorted({i for i in images if images.count(i) > 1}), [])

    def test_docs_cases_ask_for_four_fields_at_most(self):
        for c in DOCS:
            self.assertLessEqual(len(c["expected"]), 4, c["id"])
            self.assertEqual(c["kind"], "json_schema", c["id"])

    def test_docs_prompts_are_portuguese(self):
        for c in DOCS:
            self.assertTrue(text.is_portuguese(c["prompt"]), c["id"])


class TestEnglishOnly(unittest.TestCase):
    """Everything is English except the content of the Portuguese chat battery."""
    MARKERS = ("ção", "ções", "você", "não ", "também", " para o ", " uma ", "rodada", "modelo ", "episódio",
               "arquivo", "máquina", "preço", "resultado")

    def test_no_portuguese_outside_chat_pt(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        # the two episode 07 scripts keep the Portuguese prompts they measured (the language of chat_pt)
        allowed = {"cases/chat_pt.jsonl", "cases/docs.jsonl", "tests/test_cases.py", "episodes/07-llama-cpp-v1/scripts/moe_bench.py",
                   "episodes/07-llama-cpp-v1/scripts/longprompt_test.py",
                   "episodes/11-qwen4-low-bit/scripts/qwen4_ladder.py",
                   # the docs battery: Brazilian documents, like chat_pt (METHODOLOGY.md 1)
                   "scripts/make_docs_images.py"}
        found = []
        for p in root.rglob("*"):
            rel = p.relative_to(root).as_posix()
            # runs/ and the merged results/executions.csv hold the models' answers and the checkers' reasons, which
            # quote the chat_pt patterns (e.g. "forbidden: ... em uma ...")
            # .superpowers/ is local, git-ignored scratch (execution notes), never published
            if not p.is_file() or rel in allowed or ".git/" in rel or "__pycache__" in rel or "/runs/" in rel \
                    or rel.startswith(".superpowers/") \
                    or p.suffix in (".png", ".ttf") \
                    or rel.endswith("/results/executions.csv"):
                continue
            body = p.read_text(encoding="utf-8", errors="ignore").lower()
            if rel == "aibench/text.py":  # the Portuguese stop-word list the language check needs
                body = body.split("pt_words", 1)[0]
            hits = [m for m in self.MARKERS if m in body]
            if hits:
                found.append(f"{rel}: {hits}")
        self.assertEqual(found, [])

    def test_chat_pt_prompts_are_portuguese(self):
        for c in cases.load({"chat_pt"}):
            self.assertTrue(text.is_portuguese(c["prompt"]), c["id"])
        json.dumps(ALL)  # the loaded cases are plain JSON


if __name__ == "__main__":
    unittest.main()


class TestBatteryVersions(unittest.TestCase):
    """Every battery keeps its hash and also gets a human version (v1, v2, v3...) in cases/versions.csv, so results
    and videos can say which version ran."""

    def test_the_current_batteries_have_a_version(self):
        for uc in cases.USE_CASES:
            self.assertTrue(cases.battery_version(uc, cases.battery_hash(uc)), uc)

    def test_every_published_run_has_a_version(self):
        import json
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        missing = set()
        for p in list(root.glob("calibration/runs/*/meta.json")) + list(root.glob("episodes/*/results/runs/*/meta.json")):
            if "smoke" in p.parent.name:
                continue
            for uc, h in (json.loads(p.read_text(encoding="utf-8")).get("battery") or {}).items():
                if not cases.battery_version(uc, h):
                    missing.add((uc, h, p.parent.name))
        self.assertEqual(missing, set())

    def test_versions_are_known_and_unknown_hashes_are_empty(self):
        self.assertEqual(cases.battery_version("chat_pt", "c44d435a4459"), "v3")
        self.assertEqual(cases.battery_version("rag", "6acc3a5c1feb"), "v2 24k")
        self.assertEqual(cases.battery_version("chat_pt", "000000000000"), "")
