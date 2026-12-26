#!/usr/bin/env python3
"""Local MV shot planning and animatic utility. Kilo (@kilo666aaa)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction as F
from pathlib import Path

COLS = ["镜号", "起点", "终点", "音乐依据", "可见变化", "画面文件", "衔接与待核"]
AUDIO = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".opus", ".ogg",
         ".mp4", ".mkv", ".mov", ".webm", ".aiff", ".aif"}
STILLS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".ppm"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tool(key):
    exe = os.environ.get(key.upper()) or key
    found = shutil.which(exe)
    require(found, f"找不到 {key}，请将 {key.upper()} 设为可执行文件的路径。")
    return found


def ff(*args):
    return [tool("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "error",
            "-xerror", *map(str, args)]


def local(p, types):
    p = Path(p).expanduser().resolve(strict=True)
    require(p.is_file() and p.suffix.lower() in types, f"不支持此本地文件 {p}")
    return p


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for buf in iter(lambda: f.read(1024 * 1024), b""):
            h.update(buf)
    return h.hexdigest()


def duration(audio):
    # Count decoded samples, excluding container padding handled by the decoder.
    cmd = ff("-protocol_whitelist", "file,pipe", "-i", audio, "-map", "0:a:0",
             "-ac", "1", "-ar", "48000", "-f", "s16le", "pipe:1")
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        size = sum(len(b) for b in iter(lambda: p.stdout.read(196608), b""))
        require(p.wait() == 0 and size > 0, "没有可解码的音轨。")
    return F(size, 2 * 48000)


def clock(s):
    s = s.strip().replace(",", ".")
    bits = s.split(":")
    require(1 <= len(bits) <= 3 and re.fullmatch(r"\d+(?:\.\d+)?", bits[-1])
            and all(re.fullmatch(r"\d+", x) for x in bits[:-1]), f"时间格式错误 {s!r}")
    require(all(F(x) < 60 for x in bits[1:]), f"分钟或秒越界 {s}")
    return sum((F(x) * 60 ** i for i, x in enumerate(reversed(bits))), F(0))


def init(args):
    a = local(args.audio, AUDIO)
    fps = F(args.fps)
    require(1 <= fps <= 240, "请输入 1 至 240 的帧率，可用分数。")
    length = duration(a)
    data = {"audio": str(a), "sha256": sha(a), "seconds": str(length), "fps": str(fps)}
    root = args.dir.resolve()
    root.mkdir(parents=True, exist_ok=False)
    (root / "frames").mkdir()
    (root / "source.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    with (root / "shots.csv").open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerow(COLS)
    (root / "制作记录.md").write_text(
        "# MV 制作记录\n\n"
        f"源文件 {a.name}，解码时长 {float(length):.6f} 秒，预览帧率 {fps}。\n\n"
        "## 目标、范围和批准的方向\n\n## 音乐证据与待核对处\n\n"
        "## 测试、样片和实际反馈\n\n## 已确认版本与下一步\n", encoding="utf-8")
    (root / ".gitignore").write_text("*\n", encoding="ascii")
    print(f"本地工作区 {root}\n解码时长 {float(length):.6f} 秒，{fps} fps。未修改音频。")


def read_source(root):
    data = json.loads((root / "source.json").read_text(encoding="utf-8-sig"))
    a = local(data["audio"], AUDIO)
    require(sha(a) == data["sha256"], "音源与建表时不同。请核对版次，在新目录重建时间表。")
    length, fps = F(data["seconds"]), F(data["fps"])
    require(length > 0 and 1 <= fps <= 240, "源时长或帧率无效。")
    return a, length, fps


def timeline(root, length, fps, images):
    rows, used = [], set()
    end = F(0)
    with (root / "shots.csv").open(encoding="utf-8-sig", newline="") as f:
        it = csv.DictReader(f)
        require(it.fieldnames == COLS, "请保留 shots.csv 的列名和列顺序。")
        for n, r in enumerate(it, 2):
            require(None not in r and None not in r.values(), f"第 {n} 行列数不对。")
            ident = r["镜号"].strip()
            require(ident and ident not in used, f"第 {n} 行镜号为空或重复。")
            used.add(ident)
            start, stop = clock(r["起点"]), clock(r["终点"])
            require(start == end, f"镜头 {ident} 前有空隙或重叠，上镜结束在 {float(end):.6f}。")
            require(stop > start and stop <= length + F(1, 1000), f"镜头 {ident} 时长无效或超出音源。")
            require(r["音乐依据"].strip() and r["可见变化"].strip(), f"镜头 {ident} 缺音乐依据或画面意图。")
            file = None
            if images:
                rel = Path(r["画面文件"].strip())
                require(not rel.is_absolute() and not rel.drive, f"镜头 {ident} 请用 frames 内的相对路径。")
                folder = (root / "frames").resolve()
                file = (folder / rel).resolve()
                require(file.is_relative_to(folder), f"镜头 {ident} 文件越出 frames 文件夹。")
                file = local(file, STILLS)
            rows.append((ident, start, stop, file))
            end = stop
    require(rows and abs(end - length) <= F(1, 1000),
            f"主轨须覆盖整段。表尾 {float(end):.6f}，音源 {float(length):.6f}。")
    shots = []
    for i, (ident, start, stop, file) in enumerate(rows):
        last = length if i == len(rows) - 1 else stop
        count = math.ceil(last * fps) - math.ceil(start * fps)
        require(count > 0, f"镜头 {ident} 不足一帧。")
        shots.append((file, count))
    return shots


def check_srt(p, length):
    # One visible cue at a time. Equal texts at different times are preserved.
    content = Path(p).read_text(encoding="utf-8-sig").strip()
    require(content, "空字幕文件。")
    end = F(0)
    cues = re.split(r"\n[ \t]*\n+", content)
    for i, cue in enumerate(cues, 1):
        lns = cue.splitlines()
        require(len(lns) >= 3 and lns[0].strip().isdigit()
                and "-->" in lns[1] and "".join(lns[2:]).strip(), f"字幕 {i} 结构或文本无效。")
        a, b = map(clock, lns[1].split("-->"))
        require(end <= a < b <= length + F(1, 1000), f"字幕 {i} 时间交叠、倒置或越界。")
        end = b
    print(f"字幕共 {len(cues)} 条，已查单轨时序。实唱、缺句与成片可读性需另查。")


def verify(a, length, fps, video, decode):
    path = local(video, {".mp4", ".mov", ".mkv", ".webm"})
    v = json.loads(subprocess.check_output([
        tool("ffprobe"), "-v", "error", "-protocol_whitelist", "file,pipe",
        "-show_entries", "stream=index,codec_name,codec_type,width,height,avg_frame_rate,"
        "nb_frames,start_time,duration,channels:format=duration", "-of", "json", str(path)]))
    print(json.dumps(v, indent=2, ensure_ascii=False))
    vs = [s for s in v["streams"] if s["codec_type"] == "video"]
    aa = [s for s in v["streams"] if s["codec_type"] == "audio"]
    require(vs and aa, "成片缺视频或音轨。")
    main = vs[0]
    frame = 1 / fps
    require(abs(F(v["format"]["duration"]) - length) <= max(2 * frame, F(1, 10)),
            "容器时长与源不符，检查裁切、前后留白及不同版次。")
    require(abs(F(main["avg_frame_rate"]) - fps) <= F(1, 1000),
            "平均帧率与计划不同。")
    if main.get("nb_frames", "").isdigit():
        require(abs(int(main["nb_frames"]) - math.ceil(length * fps)) <= 1, "总帧数与计划不符。")
    for stream in [main, aa[0]]:
        if stream.get("duration", "N/A") != "N/A":
            require(abs(F(stream["duration"]) - length) <= max(2 * frame, F(1, 10)),
                    "视频或首音轨时长与源不符。")
    if "start_time" in main and "start_time" in aa[0]:
        require(abs(F(main["start_time"]) - F(aa[0]["start_time"])) <= max(frame, F(1, 20)),
                "首音轨和画面起始时间不一致。")
    if decode:
        subprocess.run(ff("-protocol_whitelist", "file,pipe", "-i", path, "-map", "0:v:0", "-map",
                          "0:a:0", "-f", "null", "-"), check=True)
        print("首视频轨和首音轨已完整解码。")
    print("时长与帧率在容差内。未判断录音内容、声画同步、画面质量或表演。")


def render(root, a, length, fps, shots, args):
    size = re.fullmatch(r"(\d+)x(\d+)", args.size)
    require(size, "示例尺寸 960x540。")
    w, h = (int(x) for x in size.groups())
    require(all(16 <= x <= 4096 and x % 2 == 0 for x in (w, h)), "宽高须为 16 到 4096 的偶数。")
    out = args.out.absolute()
    require(out.suffix.lower() == ".mp4" and not out.exists() and not out.is_symlink(),
            "请选择尚不存在的 .mp4 文件。")
    out.parent.mkdir(parents=True, exist_ok=True)
    scaler = "neighbor" if args.pixel else "lanczos"
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags={scaler},"
          f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1")
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="animatic-") as tmp:
        temp = Path(tmp) / "preview.mp4"
        cmd = ff("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", args.size, "-framerate", fps,
                 "-i", "pipe:0", "-protocol_whitelist", "file,pipe", "-i", a,
                 "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1",
                 "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-n", temp)
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            try:
                for src, count in shots:
                    buf = subprocess.check_output(ff(
                        "-protocol_whitelist", "file,pipe", "-i", src, "-vf", vf, "-an",
                        "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"))
                    require(len(buf) == w*h*3, f"静帧无法解码 {src}")
                    for _ in range(count):
                        proc.stdin.write(buf)
                proc.stdin.close()
                require(proc.wait() == 0, "动态分镜编码失败，检查 libx264 和 AAC。")
            except BaseException:
                if proc.poll() is None:
                    proc.kill()
                raise
        verify(a, length, fps, temp, False)
        with temp.open("rb") as f, out.open("xb") as dst:
            shutil.copyfileobj(f, dst)
    print(f"已生成硬切静帧动态分镜 {out}。不含字幕、转场或角色动画。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    ini = sub.add_parser("init", help="从本地音频建立全新的私有工作目录")
    ini.add_argument("audio", type=Path)
    ini.add_argument("dir", type=Path)
    ini.add_argument("--fps", default="30")
    check = sub.add_parser("check", help="检查主轨和可选的单轨 SRT")
    check.add_argument("dir", type=Path)
    check.add_argument("--srt", type=Path)
    check.add_argument("--images", action="store_true")
    anim = sub.add_parser("animatic", help="由分镜图和本地音轨做硬切预演")
    anim.add_argument("dir", type=Path)
    anim.add_argument("out", type=Path)
    anim.add_argument("--size", default="960x540")
    anim.add_argument("--pixel", action="store_true", help="静帧采用最近邻")
    test = sub.add_parser("verify", help="比较成片和源文件的媒体规格")
    test.add_argument("dir", type=Path)
    test.add_argument("video", type=Path)
    test.add_argument("--decode", action="store_true")
    args = parser.parse_args()
    if args.action == "init":
        init(args)
        return
    root = args.dir.resolve(strict=True)
    a, length, fps = read_source(root)
    if args.action == "verify":
        verify(a, length, fps, args.video, args.decode)
        return
    shots = timeline(root, length, fps, args.action == "animatic" or args.images)
    print(f"主轨 {len(shots)} 段，共 {sum(c for _, c in shots)} 帧，{fps} fps。")
    if args.action == "check" and args.srt:
        check_srt(args.srt, length)
    if args.action == "animatic":
        render(root, a, length, fps, shots, args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, ZeroDivisionError, csv.Error,
            subprocess.CalledProcessError) as exc:
        print(f"未完成。{exc}", file=sys.stderr)
        sys.exit(1)
