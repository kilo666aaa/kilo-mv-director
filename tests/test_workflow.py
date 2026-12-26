"""Black-box acceptance tests. All fixtures are disposable, silent and local."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave


CLI = Path(__file__).resolve().parents[1] / "skills" / "kilo-mv-director" / "scripts" / "mv.py"


class Workflow(unittest.TestCase):
    def cmd(self, *args, ok=True):
        r = subprocess.run([sys.executable, "-X", "utf8", str(CLI), *map(str, args)],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="kilo-mv-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.audio = self.base / "无词 sample.wav"
        with wave.open(str(self.audio), "wb") as stream:
            stream.setparams((1, 2, 48000, 0, "NONE", "NONE"))
            stream.writeframes(bytes(96000 * 2))
        self.root = self.base / "素材 A"
        self.cmd("init", self.audio, self.root, "--fps", "24000/1001")
        self.shots = self.root / "shots.csv"
        with self.shots.open(encoding="utf-8-sig", newline="") as f:
            self.header = next(csv.reader(f))
        self.images = self.root / "frames"
        for i, rgb in enumerate([b"\xff\0\0", b"\0\0\xff"]):
            (self.images / f"{i}.ppm").write_bytes(b"P6\n32 32\n255\n" + rgb * 1024)
        self.plan = [["a", "0", "0.701", "one", "one", "0.ppm", ""],
                     ["b", "0.701", "00:02.000", "two", "two", "1.ppm", ""]]
        self.save(self.plan)

    def save(self, rows):
        with self.shots.open("w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows([self.header, *rows])

    def test_render_fractional_rate_and_observe_cut(self):
        out = self.base / "test.mp4"
        self.cmd("animatic", self.root, out, "--size", "32x48", "--pixel")
        self.cmd("verify", self.root, out, "--decode")
        meta = json.loads(subprocess.check_output([
            os.environ.get("FFPROBE") or "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out)]))
        v, a = meta["streams"]
        self.assertEqual((v["width"], v["height"], int(v["nb_frames"])), (32, 48, 48))
        self.assertEqual((v["codec_name"], a["codec_name"]), ("h264", "aac"))
        pixels = subprocess.check_output([os.environ.get("FFMPEG") or "ffmpeg", "-v", "error",
                     "-i", str(out), "-vf", "crop=2:2:16:24", "-pix_fmt", "rgb24",
                     "-f", "rawvideo", "pipe:1"])
        self.assertEqual(len(pixels), 48 * 12)
        self.assertGreater(pixels[16 * 12], 200)
        self.assertGreater(pixels[17 * 12 + 2], 200)
        previous = out.read_bytes()
        self.cmd("animatic", self.root, out, ok=False)
        self.assertEqual(out.read_bytes(), previous)

    def test_repetition_and_subtitle_overlap(self):
        srt = self.base / "主唱.srt"
        srt.write_text("1\n00:00:00,050 --> 00:00:00,800\nA\n\n2\n"
                       "00:00:01,000 --> 00:00:02,000\nA\n", encoding="utf-8")
        self.cmd("check", self.root, "--srt", srt, "--images")
        srt.write_text(srt.read_text(encoding="utf-8").replace("01,000", "00,500"), encoding="utf-8")
        self.cmd("check", self.root, "--srt", srt, ok=False)

    def test_gaps_overlaps_duplicate_ids_and_short_table(self):
        for col, bad in [(0, "a"), (1, "0.702"), (1, "0.700"), (2, "1.87"), (2, "2.1"),
                         (3, ""), (4, " ")]:
            other = list(self.plan[1])
            other[col] = bad
            self.save([self.plan[0], other])
            self.cmd("check", self.root, ok=False)
        self.save([["x", "0", "0.001", "a", "b", "", ""],
                   ["y", "0.001", "0.002", "a", "b", "", ""],
                   ["z", "0.002", "2", "a", "b", "", ""]])
        self.cmd("check", self.root, ok=False)

    def test_private_workspace_and_changed_audio(self):
        self.cmd("init", self.audio, self.root, ok=False)
        shutil.copyfile(self.images / "0.ppm", self.root / "outside.ppm")
        for bad in ["../outside.ppm", "no-file.jpg"]:
            self.plan[0][5] = bad
            self.save(self.plan)
            self.cmd("check", self.root, "--images", ok=False)
        self.save([["1", "0", "2", "x", "y", "0.ppm", ""]])
        self.cmd("check", self.root, "--images")
        self.audio.write_bytes(self.audio.read_bytes() + b"\0")
        self.cmd("check", self.root, ok=False)


if __name__ == "__main__":
    unittest.main()
