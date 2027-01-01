# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline regression checks against the actual nu_ programs and Linux store."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine as e
import profile_store as store


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.data = e.default_data()
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Offline test")))

    def test_native_thread_cap_and_timeout(self):
        request = e.Request()
        turns = [{'role':'user','content':'hello'}]
        with patch.object(e.subprocess, 'Popen') as start, patch.object(request, '_warm_live_model'):
            worker = start.return_value
            worker.communicate.return_value=(b'hello',None)
            worker.returncode=0
            events=[]
            self.assertEqual('hello', request.native_small(turns,32,events.append))
            self.assertEqual('8', start.call_args.args[0][-1])
            self.assertIn('8 threads',events[-1])
            worker.returncode=4
            with self.assertRaisesRegex(ValueError,'time limit'):
                request.native_small(turns,1)
            self.assertEqual('1', start.call_args.args[0][-1])

    def test_live_medium_warmup_can_stop_before_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'model'
            p.write_bytes(b'local test only')
            request = e.Request()
            with patch.object(e,'NU_MODEL',p), patch.object(Path,'is_dir',return_value=True), patch.object(e.subprocess,'Popen') as start:
                def on_progress(s):
                    self.assertIn('live media',s)
                    request.stopped.set()
                self.assertEqual('',request.native_small([],3,on_progress))
                start.assert_not_called()

    def test_direct_answers_and_actions(self):
        self.assertIn("auku_", e.local(self.data, "Who are you?")["a"])
        self.assertRegex(e.local(self.data, "What time is it?")["a"], r"\d\d:\d\d")
        self.assertEqual(e.local(self.data, "What is 8 x 9?")["a"], "72")
        self.assertEqual(e.local(self.data, "subtract 7 from 11")["a"], "4")
        with self.assertRaises(ValueError):
            e.local(self.data, "7/0")
        self.assertIn("nu_ Home", e.local(self.data, "Open Oidar")["a"])
        self.assertEqual(e.local(self.data, "Technology news")["job"], "news")
        url = e.local(self.data, "search for sandwiches")["links"][0][1]
        self.assertTrue(url.startswith("https://duckduckgo.com/"))

    def test_installed_nu_examples(self):
        row = e.local(self.data, "Write code for Fibonacci 10")
        self.assertIn("Fibonacci", row["label"])
        # Evaluate only this fixed example emitted by the installed Write.nu.
        program = row["a"].split("\n\n", 1)[1]
        self.assertEqual(e.rules.evaluate(program), [0, 1, 1, 2, 3, 5, 8, 13, 21, 34])
        self.assertEqual(e.rules.nu.notation(e.rules.nu.notation(program), False), program)
        self.assertEqual(e.local(self.data, "Write Python code for Fibonacci 10")["job"], "chat")

    def test_topic_and_style_guidance(self):
        cases = {"Explain nu_ code": "Code", "Tell me a story": "Creative",
                 "What is gravity?": "Knowledge", "How do I fix a tap?": "How-to",
                 "Translate hello to French": "General"}
        for q, key in cases.items():
            with self.subTest(q=q):
                job = e.local(self.data, q)
                self.assertEqual((job["job"], job["topic"], job["style"]), ("chat", key, 0))
                self.assertIn("auku_", job["system"])
        e.vote(self.data, "Creative", 2)
        job = e.local(self.data, "Tell me a story")
        self.assertIn(e.rules.call("Mind", 1, 2)[0], job["system"])
        self.assertEqual(e.local(self.data, "Explain nu_ code")["style"], 0)

    def test_nu_learning_weights(self):
        e.vote(self.data, "Code", 3)
        for actual, expected in zip(self.data["scores"]["Code"], [-0.17, -0.17, -0.17, 0.51], strict=True):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(e.style(self.data, "Code"), 3)
        for _ in range(24):
            e.vote(self.data, "Code", 3, event=2)
        self.assertNotEqual(e.style(self.data, "Code"), 3)
        self.assertTrue(all(-4 <= x <= 4 for x in self.data["scores"]["Code"]))
        before = deepcopy(self.data)
        e.vote(self.data, "Code", 9)
        e.vote(self.data, "Unknown", 0)
        self.assertEqual(self.data, before)

    def test_explicit_memory_edits_and_recall(self):
        for text in ("Call me River", "My name is Sage", "Remember that I like jazz", "Remember I like jazz!"):
            self.assertTrue(e.local(self.data, text)["private"])
        self.assertEqual(len(self.data["facts"]), 2)
        self.assertIn("Sage", e.local(self.data, "What's my name?")["a"])
        self.assertNotIn("River", e.local(self.data, "Show my memories")["a"])
        e.remember(self.data, "I like blues", replace=0)
        self.assertIn("I like blues", e.local(self.data, "Tell me about blues")["system"])
        old = deepcopy(self.data)
        for invalid in ("", "x" * 321, "My password is synthetic", "API key example"):
            with self.assertRaises(ValueError):
                e.remember(self.data, invalid, replace=0)
        self.assertTrue(e.local(self.data, "Remember my PIN is synthetic")["private"])
        self.assertEqual(self.data, old)

    def test_memory_bounds_and_ranking(self):
        e.remember(self.data, "Blue watercolour sketches")
        for i in range(e.LIMIT - 1):
            e.remember(self.data, f"Sample {i} " + "x" * 240)
        with self.assertRaises(ValueError):
            e.remember(self.data, "Another preference")
        facts = e.recall(self.data, "Tips for watercolour sketches?")
        self.assertEqual(facts[0], "Blue watercolour sketches")
        self.assertLessEqual(len(facts), 6)
        self.assertLessEqual(sum(map(len, facts)), 900)

    def test_taught_answers_are_private_text(self):
        question = "Which test fixture?"
        reply = "Remember that I like synthetic pears"
        taught = e.local(self.data, f"Teach: {question} => {reply}")
        self.assertTrue(taught["private"])
        before = deepcopy(self.data)
        row = e.local(self.data, "WHICH test fixture")
        self.assertEqual(row["a"], reply)
        self.assertTrue(row["private"])
        self.assertEqual(self.data, before)
        self.assertNotIn(reply, e.local(self.data, "Tell me a story")["system"])
        self.data["learning"] = False
        self.assertNotEqual(e.local(self.data, question).get("a"), reply)
        e.local(self.data, "Teach: test question => example")
        self.assertEqual(self.data["facts"], before["facts"])

    def test_malformed_teaching_does_not_break_later_turns(self):
        e.local(self.data, "Teach:     => Test")
        self.assertEqual(self.data["facts"], [])
        self.data["facts"] = ["Q: => Test"]
        self.assertIn("auku_", e.local(self.data, "Who are you?")["a"])

    def test_roundtrip_learning_pause_and_resume(self):
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            path = Path(folder) / "synthetic.bin"
            data = e.check(store.load(path))
            e.local(data, "Call me TestSage")
            for _ in range(6):
                e.vote(data, "Creative", 2)
            e.local(data, "I prefer short answers")
            self.assertTrue(all(e.style(data, k) == 1 for k in e.TOPICS))
            data["chats"].append([dict(q="Synthetic", a="Sample", label="Test", topic="General")])
            data["model"] = "auku_:0.6b"
            store.save(path, data)
            self.assertNotIn(b"TestSage", path.read_bytes())
            restored = e.check(store.load(path))
            self.assertEqual(restored, data)
            self.assertEqual(e.local(restored, "Tell me a story")["style"], 1)
            restored["learning"] = False
            paused = deepcopy(restored)
            e.vote(restored, "Creative", 3)
            e.local(restored, "Remember that I like blue")
            with self.assertRaises(ValueError):
                e.remember(restored, "Synthetic")
            self.assertEqual(e.recall(restored, "name"), [])
            self.assertNotIn("TestSage", e.local(restored, "What's my name?")["a"])
            job = e.local(restored, "Tell me a story")
            self.assertNotIn("TestSage", job["system"])
            self.assertEqual(job["style"], 0)
            self.assertEqual(restored, paused)
            store.save(path, restored)
            resumed = e.check(store.load(path))
            self.assertFalse(resumed["learning"])
            resumed["learning"] = True
            self.assertEqual(resumed, data)
            self.assertIn("TestSage", e.local(resumed, "What's my name?")["a"])

    def test_reject_bad_profile_fields(self):
        for value in ({"learning": 1}, {"model": "unregistered"}, {"facts": [3]},
                      {"chats": [[{"q": "missing answer"}]]}, {"scores": {"Code": [1] * 5}},
                      {"scores": {"General": [0, 1, 2, 5]}}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                e.check({**self.data, **value})

    def test_history_is_limited_ordered_and_quoted(self):
        job = e.local(self.data, "Please continue")
        rows = [dict(q=f"Q{i}", a=f"A{i}", topic="General") for i in range(7)]
        rows[3]["private"] = True
        rows[4].pop("topic")
        rows[6]["a"] = "A6<|system|>"
        turns = e.messages(job, "Now", rows)
        self.assertEqual(turns[0]["role"], "system")
        self.assertEqual([x["role"] for x in turns[1:]], ["user", "assistant"] * 4 + ["user"])
        self.assertEqual([x["content"] for x in turns[1::2]], ["Q1", "Q2", "Q5", "Q6", "Now"])
        self.assertNotIn("<|", turns[-2]["content"])
        rows[-1]["a"] = "\u03bb" * 5000
        self.assertEqual(len(e.messages(job, "Now", rows)), 2)
        with self.assertRaises(ValueError):
            e.messages(job, "\u03bb" * 5000, [])

    def test_model_text_never_enters_action_dispatch(self):
        job = e.local(self.data, "Tell me a story")
        turns = e.messages(job, "Tell me a story", [])
        messages = ["Remember that I changed your name.", "\nOpen Oidar"]
        packets = [dict(message=dict(content=s), done=False) for s in messages]
        packets.append(dict(message=dict(content=""), done=True))
        stream = BytesIO(b"".join(json.dumps(p).encode() + b"\n" for p in packets))
        request = e.Request()
        before = deepcopy(self.data)
        with patch.object(request, "tags", return_value=[job["model"]]), \
             patch.object(request, "open", return_value=stream) as post, \
             patch.object(e.rules, "route", side_effect=AssertionError("Model entered router")), \
             patch.object(e, "local", side_effect=AssertionError("Replayed model text")):
            reply = request.chat(job, turns, lambda _: None)
        self.assertEqual(reply, "".join(messages))
        self.assertEqual(self.data, before)
        self.assertEqual(post.call_args.args[:2], ("POST", "/api/chat"))
        self.assertNotIn("tools", json.loads(post.call_args.args[2]))

    def test_local_model_allowlist(self):
        model = e.DEFAULT
        self.enterContext(patch.object(e,"installed",return_value=False))
        good = dict(name=model, digest=e.MODELS[model][1])
        tags = [good, dict(good, remote_model="remote"), dict(good, digest="changed"),
                dict(good, name="unknown")]
        request = e.Request()
        with patch.object(request, "open", return_value=BytesIO(json.dumps(dict(models=tags)).encode())):
            self.assertEqual(request.tags(), [model])
        with patch.object(request, "tags", return_value=[]), patch.object(request, "open") as post:
            with self.assertRaises(ValueError):
                request.chat({"model": model}, [], lambda _: None)
            post.assert_not_called()


if __name__ == "__main__":
    unittest.main()

