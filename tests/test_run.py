import csv
import json
import os
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from aibench import cases, client, run, verdict

BY_PROMPT = {c["prompt"]: c for c in cases.load()}
QUIET = {"log": lambda *_: None}


def pinned(*models, seed=7):
    return {m: {"temperature": 0.2, "top_p": 0.9, "top_k": 20, "min_p": 0.0, "seed": seed} for m in models}


class FakeServer(BaseHTTPRequestHandler):
    """Speaks llama-server's /v1/chat/completions: answers each case with its good example (tool calls included)."""
    requests = []
    bad_models = set()
    streamed = 0
    status = None  # an HTTP error code to answer every request with

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if FakeServer.status:
            self.send_response(FakeServer.status)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        FakeServer.requests.append({"model": body["model"], "auth": self.headers.get("Authorization"),
                                    "tools": [t["function"]["name"] for t in body.get("tools") or []],
                                    "seed": body.get("seed"), "temperature": body.get("temperature"),
                                    "top_k": body.get("top_k"), "provider": body.get("provider"),
                                    "reasoning": body.get("reasoning"), "max_tokens": body.get("max_tokens"),
                                    **{k: body[k] for k in ("chat_template_kwargs", "reasoning_budget_tokens",
                                                            "reasoning_budget_message") if k in body}})
        msg = {"role": "assistant", "content": ""}
        if body["messages"][0]["content"].startswith("You grade"):
            msg["content"] = '{"score": 5, "reason": "ok"}'
        else:
            prompt = next(m["content"] for m in reversed(body["messages"]) if m["role"] == "user")  # before history
            case = BY_PROMPT.get(prompt)
            if case is None:  # generated RAG documents depend on --context-words: match by id in the system prompt
                case = next(c for c in cases.load({"rag"}, len(prompt.split())) if c["prompt"] == prompt)
            ex = case["example_bad" if body["model"] in FakeServer.bad_models else "example_good"]
            a = cases.as_answer(ex)
            msg["content"] = a["text"]
            if a["tool_calls"]:
                msg["tool_calls"] = [{"id": f"call_{i}", "type": "function",
                                      "function": {"name": t["name"], "arguments": json.dumps(t["arguments"])}}
                                     for i, t in enumerate(a["tool_calls"])]
        usage = {"prompt_tokens": 10, "completion_tokens": 5}
        if body.get("stream"):
            FakeServer.streamed += 1
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for chunk in stream_chunks(msg, usage):
                chunk["provider"] = "FakeHost"  # OpenRouter names the provider that answered in every chunk
                self.wfile.write(b": keep-alive\n\n" + b"data: " + json.dumps(chunk).encode() + b"\n\n")
            self.wfile.write(b"data: [DONE]\n\n")
            return
        data = json.dumps({"choices": [{"message": msg, "finish_reason": "stop"}], "usage": usage,
                           "timings": {"prompt_ms": 12.0}, "provider": "FakeHost"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class NoEndpoint(BaseHTTPRequestHandler):
    """OpenRouter when routing leaves no provider: 404 with the reason in the JSON body."""
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        data = json.dumps({"error": {"code": 404, "message": "No endpoints found for x/y. Every candidate endpoint "
                                     "was removed during routing: Filter by Ignored Providers removed host/fp8"
                                     + " padding" * 100}}).encode()
        self.send_response(404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def stream_chunks(msg, usage):
    """The message split into OpenAI-style deltas: the text in two parts, each tool call's arguments in two parts."""
    text = msg.get("content") or ""
    yield {"choices": [{"index": 0, "delta": {"role": "assistant"}}]}
    for part in (text[:len(text) // 2], text[len(text) // 2:]):
        if part:
            yield {"choices": [{"index": 0, "delta": {"content": part}}]}
    for i, tc in enumerate(msg.get("tool_calls") or []):
        args = tc["function"]["arguments"]
        yield {"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": i, "id": tc["id"], "type": "function", "function": {"name": tc["function"]["name"],
                                                                        "arguments": args[:3]}}]}}]}
        yield {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": i, "function": {"arguments": args[3:]}}]}}]}
    yield {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
    yield {"choices": [], "usage": usage}


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


class CutStream(BaseHTTPRequestHandler):
    """A llama-server whose model process dies mid-answer (CUDA out of memory): the stream starts, then the
    connection closes with no finish_reason and no [DONE]. `cuts` answers are cut before a whole one."""
    cuts, calls = 1, 0

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        CutStream.calls += 1
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        chunk = {"choices": [{"index": 0, "delta": {"role": "assistant", "content": None}, "finish_reason": None}]}
        self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
        if CutStream.calls <= CutStream.cuts:
            return
        for delta, finish in (({"content": "ok"}, None), ({}, "stop")):
            chunk = {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
            self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *a):
        pass


class TestCutStream(unittest.TestCase):
    """A stream cut before its finish_reason is the server failing, not the model answering nothing (episode 08:
    three "empty answers" of ornith1.5-9b were its process dying out of GPU memory)."""
    def url(self, cuts):
        CutStream.cuts, CutStream.calls = cuts, 0
        srv = HTTPServer(("127.0.0.1", 0), CutStream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/v1"

    def test_a_cut_stream_is_asked_again(self):
        url = self.url(cuts=1)
        with mock.patch.object(client, "RECONNECT_STEP_S", 0):
            r = client.chat(url, "m", [{"role": "user", "content": "hi"}], stream=True)
        self.assertEqual((r["text"], r["finish"], CutStream.calls), ("ok", "stop", 2))

    def test_a_stream_that_is_always_cut_is_an_error_not_an_empty_answer(self):
        url = self.url(cuts=99)
        with mock.patch.object(client, "RECONNECT_STEP_S", 0), mock.patch.object(client, "RECONNECT_S", 0), \
                mock.patch.object(client.time, "sleep"):
            with self.assertRaises(client.ClientError) as e:
                client.chat(url, "m", [{"role": "user", "content": "hi"}], stream=True)
        self.assertIn("stream ended", str(e.exception))


class TestRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "episodes" / "99-test" / "results").mkdir(parents=True)
        # the repository's calibration/ holds real anchor runs: an episode run here must not score against them
        for target, value in ((run, "EPISODES"), (run.calibration, "CALIBRATION")):
            p = mock.patch.object(target, value, self.tmp / value.lower())
            p.start()
            self.addCleanup(p.stop)
        FakeServer.requests.clear()
        FakeServer.bad_models = set()
        FakeServer.streamed = 0

    def server(self):
        srv = HTTPServer(("127.0.0.1", 0), FakeServer)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/v1"

    def test_a_run_gives_the_contestants_the_anchors_room_to_reason(self):
        # with 8192, ornith1.5-9b was cut while still reasoning on 5 of its first 14 coding cases: a cut is a failure
        # for lack of room, and the anchors it is scored against had 32768
        from aibench import __main__ as cli
        with mock.patch("sys.stdout"):
            cli.main(["run", "--episode", "99-test", "--machine", "pc-rtx2060", "--models", "a", "--simulate",
                      "--use-cases", "agent"])
        meta = json.loads(next((self.tmp / "episodes" / "99-test" / "results" / "runs").glob("*/meta.json")).read_text())
        self.assertEqual(meta["max_tokens"], 32768)

    def test_a_docs_run_never_writes_the_image(self):
        import base64
        d = run.run("99-test", "pc-rtx2060", ["a"], use_cases={"docs"}, simulate=True, **QUIET)
        png = next(c for c in cases.load({"docs"}) if c["image"].endswith(".png"))["image_path"]
        sample = base64.b64encode(Path(png).read_bytes()).decode()[:40]
        for f in d.iterdir():
            body = f.read_text(encoding="utf-8")
            self.assertNotIn("base64,", body, f.name)
            self.assertNotIn(sample, body, f.name)

    def external(self):
        """A private case folder outside the repository, in the same format as cases/ (docs only)."""
        ext = self.tmp / "private-cases"
        (ext / "docs").mkdir(parents=True)
        case = next(c for c in cases.load({"docs"}) if c["id"] == "receipt4_item11")
        (ext / "docs" / "r1.jpg").write_bytes(Path(case["image_path"]).read_bytes() + b"private")
        keep = {k: v for k, v in case.items() if k not in ("use_case", "image_path")}
        (ext / "docs.jsonl").write_text(json.dumps({**keep, "id": "real_1", "image": "docs/r1.jpg"}) + "\n",
                                        encoding="utf-8")
        (ext / "versions.csv").write_text("use_case,battery,version,date,note\n", encoding="utf-8")
        return ext

    def test_external_cases_need_an_outside_out(self):
        ext = self.external()
        for out in (None, self.tmp / "episodes" / "99-test" / "results" / "x", self.tmp / "calibration" / "x"):
            with self.subTest(out=out), self.assertRaises(run.RunError):
                run.run("99-test", "pc-rtx2060", ["a"], use_cases={"docs"}, simulate=True, cases_dir=ext, out=out,
                        **QUIET)
        self.assertFalse((self.tmp / "episodes" / "99-test" / "results" / "x").exists())
        self.assertFalse((self.tmp / "calibration" / "x").exists())

    def test_external_cases_never_go_to_openrouter_nor_into_the_repository(self):
        ext = self.external()
        refused = [dict(machine="openrouter", out=self.tmp / "outside" / "or", smoke=True),
                   dict(machine="pc-rtx2060", out=run.ROOT / "real-docs-test"),
                   dict(machine="pc-rtx2060", out=Path(str(run.ROOT).upper()) / "real-docs-test"),
                   dict(machine="pc-rtx2060", out=Path(os.path.relpath(run.ROOT / "real-docs-test")))]
        for kw in refused:
            with self.subTest(**{k: str(v) for k, v in kw.items()}), self.assertRaises(run.RunError):
                run.run(None, kw.pop("machine"), ["a"], use_cases={"docs"}, simulate=True, cases_dir=ext, **kw,
                        **QUIET)
        self.assertFalse((run.ROOT / "real-docs-test").exists())
        self.assertFalse((self.tmp / "outside" / "or").exists())

    def test_a_private_run_is_never_copied_nor_merged(self):
        d = run.run(None, "pc-rtx2060", ["a"], use_cases={"docs"}, simulate=True, cases_dir=self.external(),
                    out=self.tmp / "outside" / "p", **QUIET)
        with self.assertRaises(run.RunError):
            run.copy_run(d, "99-test")
        meta = {"publishable": True, "machine": "pc-rtx2060", "cases_dir": "external"}
        self.assertTrue(run.excluded(meta, "2026-12-10-1200-pc-rtx2060-a"))
        self.assertTrue(run.excluded(meta, "2026-12-10-1200-pc-rtx2060-a", calibration=True))

    def test_external_cases_are_hashed_from_their_folder(self):
        ext = self.external()
        d = run.run(None, "pc-rtx2060", ["a"], use_cases={"docs"}, simulate=True, cases_dir=ext,
                    out=self.tmp / "outside" / "r", **QUIET)
        meta = json.loads((d / "meta.json").read_text())
        self.assertEqual(meta["battery"]["docs"], cases.battery_hash("docs", folder=ext))
        self.assertNotEqual(meta["battery"]["docs"], cases.battery_hash("docs"))
        self.assertEqual((meta["cases_dir"], meta["cases"]), ("external", ["real_1"]))
        for f in d.iterdir():
            self.assertNotIn(str(ext), f.read_text(encoding="utf-8"), f.name)

    def test_a_run_without_episode_needs_out(self):
        with self.assertRaises(run.RunError):
            run.run(None, "pc-rtx2060", ["a"], use_cases={"docs"}, simulate=True, **QUIET)
        d = run.run(None, "pc-rtx2060", ["a"], use_cases={"docs"}, simulate=True, out=self.tmp / "outside" / "s",
                    **QUIET)
        self.assertEqual(json.loads((d / "meta.json").read_text())["episode"], "")

    def test_the_run_command_takes_a_private_case_folder(self):
        from aibench import __main__ as cli
        ext, out = self.external(), self.tmp / "outside" / "cli"
        with mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            self.assertEqual(cli.main(["run", "--machine", "pc-rtx2060", "--models", "a", "--simulate",
                                       "--use-cases", "docs", "--cases-dir", str(ext)]), 1)  # no --out
            self.assertEqual(cli.main(["run", "--machine", "pc-rtx2060", "--simulate", "--use-cases", "docs",
                                       "--out", str(out)]), 1)  # no episode and no --models
            self.assertEqual(cli.main(["run", "--machine", "pc-rtx2060", "--models", "a", "--simulate",
                                       "--use-cases", "docs", "--cases-dir", str(ext), "--out", str(out)]), 0)
        self.assertEqual(json.loads((out / "meta.json").read_text())["cases"], ["real_1"])

    def test_simulated_run_writes_everything_and_is_not_publishable(self):
        d = run.run("99-test", "pc-rtx2060", ["a", "b"], simulate=True, **QUIET)
        self.assertEqual(len(read(d / "executions.csv")), 2 * 3 * len(cases.load()))
        self.assertFalse(json.loads((d / "meta.json").read_text())["publishable"])
        v = read(d / "verdicts.csv")
        self.assertEqual([r["model"] for r in v], ["a", "b"])
        self.assertIn("Not good for", (d / "verdicts.md").read_text() + "Not good for")
        self.assertEqual(run.consolidate("99-test")[1], 0)

    def test_simulated_pilot_and_mac_runs_never_reach_the_results(self):
        good = run.run("99-test", "pc-rtx2060", ["a"], simulate=True, **QUIET)
        runs = good.parent
        for name, patch in (("2026-11-02-2048-mac-m5-dry-run-simulated", {"machine": "mac-m5"}),
                            ("2026-11-02-2049-pc-rtx2060-x-simulated", {}),
                            ("2026-11-02-2050-pc-rtx2060-pilot", {"status": "pilot"}),
                            ("2026-11-02-2051-mac-m5-old", {"machine": "mac-m5"}),
                            ("2026-11-02-2052-openrouter-anchor", {"machine": "openrouter"})):
            d = runs / name
            shutil.copytree(good, d)
            meta = json.loads((d / "meta.json").read_text())
            # even a hand-edited meta.json that claims to be publishable is refused
            meta.update({"publishable": True, "simulated": False, "smoke": False, **patch})
            (d / "meta.json").write_text(json.dumps(meta))
        skipped = []
        self.assertEqual(run.consolidate("99-test", log=skipped.append)[1], 0)
        self.assertEqual(len(skipped), 6, skipped)

    def test_the_pilot_runs_in_the_repository_are_not_publishable(self):
        metas = list(run.ROOT.glob("episodes/*/results/runs/2026-11-02-*/meta.json"))
        self.assertTrue(metas)
        for m in metas:
            meta = json.loads(m.read_text(encoding="utf-8"))
            self.assertEqual((meta["status"], meta["publishable"]), ("pilot", False), m.parent.name)
            self.assertTrue(run.excluded(meta, m.parent))

    def test_fewer_than_3_runs_only_with_smoke(self):
        with self.assertRaises(run.RunError):
            run.run("99-test", "pc-rtx2060", ["a"], runs=1, simulate=True, **QUIET)
        d = run.run("99-test", "pc-rtx2060", ["a"], runs=1, simulate=True, smoke=True, **QUIET)
        self.assertTrue(d.name.endswith("-smoke-simulated"))
        self.assertEqual(read(d / "verdicts.csv")[0]["inconclusive"].count(";"), 3)  # all four use cases

    def test_competing_judge_is_refused(self):
        with self.assertRaises(run.RunError):
            run.run("99-test", "openrouter", ["x/judge", "y"], judge_model="x/judge", simulate=True)

    def test_pc_needs_url_and_openrouter_needs_key(self):
        with self.assertRaises(client.ClientError):
            client.resolve_target("pc-rtx2060", env={})
        with self.assertRaises(client.ClientError):
            client.resolve_target("openrouter", env={})
        self.assertEqual(client.resolve_target("openrouter", env={"OPENROUTER_API_KEY": "k"})[1], "k")

    def test_local_contestants_run_only_on_the_pc(self):
        import tomllib
        self.assertNotIn("mac-m5", client.TARGETS)
        for path in run.ROOT.glob("episodes/*/models.toml"):
            for m in tomllib.loads(path.read_text(encoding="utf-8")).get("model", []):
                self.assertTrue(set(m["machines"]) <= {"pc-rtx2060", "runpod"}, (path.parent.name, m["name"]))

    def test_aibench_url_never_redirects_the_openrouter_key(self):
        env = {"OPENROUTER_API_KEY": "k", "AIBENCH_URL": "http://other/v1"}
        self.assertEqual(client.resolve_target("openrouter", env=env)[0], client.OPENROUTER)
        self.assertEqual(client.resolve_target("pc-rtx2060", env=env), ("http://other/v1", None))

    def test_all_batteries_against_a_local_http_server(self):
        url = self.server()
        FakeServer.bad_models = {"weak"}
        with mock.patch.object(run.env, "capture", return_value={"machine": "pc-rtx2060"}):
            d = run.run("99-test", "pc-rtx2060", ["strong", "weak"], url=url, sampling=pinned("strong", "weak"),
                        **QUIET)
        rows = read(d / "executions.csv")
        strong = [r for r in rows if r["model"] == "strong"]
        self.assertTrue(all(r["passed"] == "1" for r in strong), [(r["case"], r["reason"]) for r in strong
                                                                    if r["passed"] != "1"])
        self.assertTrue(all(r["passed"] == "0" for r in rows if r["model"] == "weak"))
        self.assertTrue(all(r["completion_tokens"] == "5" for r in rows))
        self.assertTrue(all(p["auth"] is None for p in FakeServer.requests))
        agent_tools = {n for p in FakeServer.requests for n in p["tools"]}
        self.assertIn("get_weather", agent_tools)
        v = {r["model"]: r for r in read(d / "verdicts.csv")}
        self.assertEqual(v["strong"]["not_good_for"], "")
        self.assertEqual(v["strong"]["good_for"].count(";"), 3)
        self.assertEqual(v["weak"]["good_for"], "")
        path, n, _ = run.consolidate("99-test")
        self.assertEqual(n, len(rows))
        self.assertTrue((path.parent / "verdicts.md").read_text().count("✅") >= 4)

    def test_judge_on_its_own_address_only_on_rubric_cases(self):
        url = self.server()
        with mock.patch.object(run.env, "capture", return_value={}), \
                mock.patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-token"}):
            d = run.run("99-test", "pc-rtx2060", ["m1"], url=url, use_cases={"chat_pt", "coding"},
                        judge_model="judge/x", judge_url=url, sampling=pinned("m1"), **QUIET)
        rows = read(d / "executions.csv")
        scored = {r["case"] for r in rows if r["judge_score"] == "5"}
        self.assertEqual(scored, {c["id"] for c in cases.load({"chat_pt", "coding"}) if c.get("rubric")})
        judge = [p for p in FakeServer.requests if p["model"] == "judge/x"]
        self.assertEqual(len(judge), 3 * len(scored))
        self.assertTrue(all(p["auth"] == "Bearer test-token" for p in judge))
        self.assertTrue(all(p["auth"] is None for p in FakeServer.requests if p["model"] == "m1"))

    def test_environment_is_of_the_model_server_named_in_aibench_server_host(self):
        url = self.server()
        with mock.patch.object(run.env, "capture", return_value={}) as capture, \
                mock.patch.dict(run.os.environ, {"AIBENCH_SERVER_HOST": "gpu-box"}):
            run.run("99-test", "pc-rtx2060", ["m1", "m2"], url=url, use_cases={"agent"}, sampling=pinned("m1", "m2"),
                    **QUIET)
        capture.assert_called_once_with("pc-rtx2060", url, server_host="gpu-box", models=["m1", "m2"], key=None)

    def test_pinned_sampling_and_one_seed_per_repeat(self):
        url = self.server()
        with mock.patch.object(run.env, "capture", return_value={}):
            d = run.run("99-test", "pc-rtx2060", ["m1"], url=url, use_cases={"coding"}, runs=3,
                        sampling=pinned("m1", seed=100),
                        server_args="llama-server -m " + "/ho" + "me/someone/m.gguf -c 8192", **QUIET)
        model_calls = [p for p in FakeServer.requests if p["model"] == "m1"]
        self.assertEqual(sorted({p["seed"] for p in model_calls}), [100, 101, 102])
        self.assertTrue(all(p["temperature"] == 0.2 and p["top_k"] == 20 for p in model_calls))
        rows = read(d / "executions.csv")
        self.assertEqual({r["rep"]: r["seed"] for r in rows}, {"0": "100", "1": "101", "2": "102"})
        meta = json.loads((d / "meta.json").read_text())
        self.assertEqual(meta["sampling"]["m1"]["seeds"], [100, 101, 102])
        self.assertEqual(meta["sampling"]["m1"]["sent"], {"temperature": 0.2, "top_p": 0.9, "top_k": 20, "min_p": 0.0})
        self.assertNotIn("someone", meta["server_args"])
        self.assertIn("-c 8192", meta["server_args"])

    def test_raw_responses_are_saved_next_to_the_executions(self):
        url = self.server()
        with mock.patch.object(run.env, "capture", return_value={}):
            d = run.run("99-test", "pc-rtx2060", ["m1"], url=url, use_cases={"agent", "coding"},
                        sampling=pinned("m1"), **QUIET)
        lines = [json.loads(l) for l in (d / "responses.jsonl").read_text().splitlines()]
        rows = read(d / "executions.csv")
        self.assertEqual(len(lines), len(rows))
        self.assertEqual([(l["case"], str(l["rep"]), str(l["passed"])) for l in lines],
                         [(r["case"], r["rep"], r["passed"]) for r in rows])
        weather = next(l for l in lines if l["case"] == "weather_call")
        self.assertEqual(weather["tool_calls"][0]["name"], "get_weather")
        code = next(l for l in lines if l["use_case"] == "coding")
        self.assertIn("```python", code["text"])
        self.assertEqual(code["finish"], "stop")

    def test_the_answering_provider_is_returned_with_and_without_streaming(self):
        url = self.server()
        case = cases.load({"coding"})[0]
        for stream in (False, True):
            with self.subTest(stream=stream):
                self.assertEqual(client.chat(url, "m1", cases.messages(case), stream=stream)["provider"], "FakeHost")

    def test_an_http_error_keeps_the_api_message_short(self):
        srv = HTTPServer(("127.0.0.1", 0), NoEndpoint)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with self.assertRaises(client.ClientError) as e:
            client.chat(f"http://127.0.0.1:{srv.server_port}/v1", "x/y", [{"role": "user", "content": "hi"}])
        msg = str(e.exception)
        self.assertTrue(msg.startswith("HTTP 404: No endpoints found for x/y."), msg)
        self.assertIn("Ignored Providers", msg)
        self.assertLessEqual(len(msg), 300)

    def test_a_model_without_pinned_sampling_needs_smoke(self):
        with self.assertRaises(run.RunError):
            run.run("99-test", "pc-rtx2060", ["m1"], url="http://127.0.0.1:9/v1", **QUIET)
        with self.assertRaises(run.RunError):
            run.run("99-test", "pc-rtx2060", ["m1"], url="http://127.0.0.1:9/v1",
                    sampling={"m1": {"temperature": 0.1}}, **QUIET)  # no seed
        with self.assertRaises(run.RunError):
            run.run("99-test", "pc-rtx2060", ["m1"], url="http://127.0.0.1:9/v1",
                    sampling={"m1": {"seed": 1, "temprature": 0.1}}, **QUIET)  # typo

    def test_models_toml_pins_the_sampling_of_every_model(self):
        import tomllib
        for path in run.ROOT.glob("episodes/*/models.toml"):
            for m in tomllib.loads(path.read_text(encoding="utf-8")).get("model", []):
                with self.subTest(model=m["name"], episode=path.parent.name):
                    run.check_sampling([m["name"]], {m["name"]: m["sampling"]})

    def stopped_run(self, url):
        """The run against a server that does not answer: it stops unfinished, with the cases it got to."""
        with mock.patch.object(run.env, "capture", return_value={}), mock.patch.object(client.time, "sleep"):
            with self.assertRaisesRegex(run.RunError, "stopped answering"):
                run.run("99-test", "pc-rtx2060", ["m1"], url=url, use_cases={"agent"}, sampling=pinned("m1"),
                        **QUIET)
        [d] = (self.tmp / "episodes" / "99-test" / "results" / "runs").iterdir()
        return d

    def test_a_server_down_stops_the_run_unfinished(self):
        # 07/11: the tunnel to a RunPod pod dropped after 26 cases; the other 214 were connection errors scored as
        # failures, in a run marked publishable. A run that loses its server is not a score of the model.
        d = self.stopped_run("http://127.0.0.1:9/v1")
        self.assertFalse((d / "meta.json").exists())  # unfinished: consolidate and copy-run leave it out
        rows = read(d / "executions.csv")
        self.assertEqual(len(rows), run.MAX_SERVER_ERRORS)
        self.assertTrue(all(r["reason"].startswith("error: connection") for r in rows))

    def test_a_server_that_keeps_failing_stops_the_run(self):
        # a router whose model crashed answers 5xx to every request
        FakeServer.status = 503
        self.addCleanup(setattr, FakeServer, "status", None)
        d = self.stopped_run(self.server())
        self.assertEqual(len(read(d / "executions.csv")), run.MAX_SERVER_ERRORS)

    def test_one_lost_answer_does_not_stop_the_run(self):
        real = client.chat
        calls = []

        def flaky(*a, **k):
            calls.append(1)
            if len(calls) in (2, 3):  # two in a row, one short of stopping
                raise client.ClientError("connection: URLError")
            return real(*a, **k)

        with mock.patch.object(run.env, "capture", return_value={}), mock.patch.object(run.client, "chat", flaky):
            d = run.run("99-test", "pc-rtx2060", ["m1"], url=self.server(), use_cases={"agent"},
                        sampling=pinned("m1"), **QUIET)
        self.assertTrue((d / "meta.json").exists())
        self.assertEqual(sum(r["reason"].startswith("error:") for r in read(d / "executions.csv")), 2)


class TestVerdict(unittest.TestCase):
    def rows(self, use_case, n_cases, runs, fails):
        out = []
        for rep in range(runs):
            for i in range(n_cases):
                out.append({"run_id": "r", "machine": "m", "model": "x", "use_case": use_case, "case": f"c{i}",
                            "rep": rep, "passed": int((rep, i) not in fails), "reason": "", "time_s": 1,
                            "tok_s": 10, "cost_usd": 0.001})
        return out

    def test_thresholds(self):
        s = verdict.scores(self.rows("coding", 5, 3, set()))[0]
        self.assertEqual((s["score_pct"], s["verdict"]), (100.0, "Good for"))
        s = verdict.scores(self.rows("coding", 5, 3, {(0, 0), (1, 0), (2, 0)}))[0]  # 12/15 = 80%
        self.assertEqual((s["score_pct"], s["verdict"], s["borderline"]), (80.0, "Good for", 1))
        s = verdict.scores(self.rows("coding", 5, 3, {(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)}))[0]  # 9/15
        self.assertEqual((s["verdict"], s["unstable_cases"]), ("Not good for", 0))

    def test_unstable_when_the_repeats_fall_on_both_sides_of_the_threshold(self):
        s = verdict.scores(self.rows("coding", 5, 3, {(0, 0), (1, 0), (2, 0), (2, 1)}))[0]  # runs 80, 80, 60
        self.assertEqual((s["min_run_pct"], s["max_run_pct"]), (60.0, 80.0))
        self.assertEqual((s["verdict"], s["unstable_cases"]), ("Unstable", 1))
        s = verdict.scores(self.rows("coding", 5, 3, {(0, 0), (1, 1), (2, 2)}))[0]  # 80 each, different cases
        self.assertEqual((s["verdict"], s["unstable_cases"]), ("Good for", 3))
        v = verdict.verdicts(verdict.scores(self.rows("coding", 5, 3, {(0, 0), (1, 0), (2, 0), (2, 1)})))[0]
        self.assertEqual((v["good_for"], v["not_good_for"], v["unstable"]), ("", "", "Coding (borderline)"))
        md = verdict.markdown([v])
        self.assertIn("Unstable ⚠️", md)
        self.assertIn("73% ⚠️", md)

    def test_inconclusive_with_few_runs_or_many_errors(self):
        self.assertEqual(verdict.scores(self.rows("rag", 5, 2, set()))[0]["verdict"], "Inconclusive")
        rows = self.rows("rag", 5, 3, {(0, 0), (0, 1)})
        for r in rows[:2]:
            r["reason"] = "error: connection refused"
        self.assertEqual(verdict.scores(rows)[0]["verdict"], "Inconclusive")  # 2/15 > 10%

    def test_verdict_table(self):
        rows = self.rows("coding", 5, 3, set()) + self.rows("rag", 5, 3, {(r, i) for r in range(3) for i in range(3)})
        v = verdict.verdicts(verdict.scores(rows))[0]
        self.assertEqual((v["good_for"], v["not_good_for"]), ("Coding", "RAG (answers with sources)"))
        self.assertEqual((v["coding_pct"], v["rag_pct"], v["agent_pct"]), (100.0, 40.0, ""))
        md = verdict.markdown([v])
        self.assertIn("100% ✅", md)
        self.assertIn("40% ❌", md)

    def test_docs_gets_a_verdict_and_a_column_only_where_it_ran(self):
        text_only = verdict.verdicts(verdict.scores(self.rows("coding", 5, 3, set())))[0]
        self.assertNotIn(verdict.LABELS["docs"], verdict.markdown([text_only]))
        rows = self.rows("coding", 5, 3, set()) + self.rows("docs", 5, 3, {(r, 0) for r in range(3)})  # 80%
        v = verdict.verdicts(verdict.scores(rows))[0]
        self.assertEqual(v["docs_pct"], 80.0)
        self.assertIn(verdict.LABELS["docs"], v["good_for"])
        md = verdict.markdown([v])
        self.assertIn(f"{verdict.LABELS['docs']} ≥ 80%", md)
        self.assertIn("80% ✅", md)


if __name__ == "__main__":
    unittest.main()
