#!/usr/bin/env python3
"""One iteration of the GambiarraLauncher loop: build, run, watch, classify, report.

Runs the diagnostics build against the local game, follows its stderr live,
stops as soon as the run has told us something (the world's first frame, a
fatal error, or the time limit), and writes a short report instead of a
megabyte of log. The child tree is owned by a Windows Job Object so that a
timeout or a fatal error leaves no process behind.

    python run-loop.py --label wave32 --build
    python run-loop.py --label dred --dred --timing --timeout 180
    python run-loop.py --label job-check --self-test --timeout 3
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

if sys.platform == "win32":
    import ctypes.wintypes as wintypes

    KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
else:
    wintypes = None
    KERNEL32 = None

# Raiz do repositorio: este script vive em scripts/.
TREE = Path(__file__).resolve().parents[1]
EXE = TREE / "target" / "diag" / "gambiarra-cli.exe"
# O dump e SEU: aponte GAMBIARRA_GAME_DIR para a pasta dele. Nada do jogo entra aqui.
GAME = Path(os.environ.get("GAMBIARRA_GAME_DIR", "")) / "game_scarlett_master.exe"
RUNS = TREE / "target" / "run-loop"
CARGO = TREE

ANSI = re.compile(r"\x1b\[[0-9;]*m")

# (bucket, pattern). First match wins, so the specific rules come first.
RULES = (
    ("frame_saved", re.compile(r"frame saved|frame not saved", re.I)),
    ("gpu_removed", re.compile(r"device removed|foi suspensa|0x887A0005|0x887A0020|0x887A0006|breadcrumb|DRED:", re.I)),
    ("fatal", re.compile(r"unhandled exception|panicked at|host GPU failure|0xc0000005", re.I)),
    ("world_frame", re.compile(r"first frame of \d+ draws or more|the world.s first frame", re.I)),
    ("frame_saved", re.compile(r"frame saved|frame not saved", re.I)),
    ("raytracing", re.compile(r"BVH|image_bvh|raytrac|acceleration structure", re.I)),
    ("shader_no_translate", re.compile(r"shader does not translate", re.I)),
    ("wave32_on_wave64", re.compile(r"wave lane count of 32", re.I)),
    ("mesh_missing", re.compile(r"no mesh shaders|mesh shader tier 0|mesh shaders unavailable|mesh shader support supported=false", re.I)),
    ("sm66_refused", re.compile(r"does not support shader model 6\.6|shader model 6\.6 .{0,40}(refused|unsupported|not supported)|refused shader model 6\.6", re.I)),
    ("pipeline_refused", re.compile(r"pipeline refused|no host pipeline", re.I)),
    ("dispatch_dropped", re.compile(r"without a host pipeline dropped|draws are dropped", re.I)),
    ("texture_refused", re.compile(r"no host texture|texture not placed|castable formats", re.I)),
    ("black_frame", re.compile(r"black frame|levels after the black", re.I)),
    ("not_implemented", re.compile(r"method not implemented|unimplemented", re.I)),
    ("startup_data", re.compile(r"startup archive|appdata0\.rpf", re.I)),
    ("slow", re.compile(r"slow host submission|slow list", re.I)),
    ("debug_layer", re.compile(r"D3D12: ", re.I)),
)

VERBATIM = {"fatal", "gpu_removed", "shader_no_translate", "raytracing", "mesh_missing", "sm66_refused", "world_frame"}

MILESTONES = (
    ("host device", re.compile(r"host D3D12 device ready")),
    ("wave lanes", re.compile(r"host wave lanes")),
    ("title running", re.compile(r"title:", re.I)),
    ("first present", re.compile(r"presenting to a window|present compositor")),
    ("pipelines", re.compile(r"shader translated|pipeline library")),
    ("world frame", re.compile(r"first frame of \d+ draws or more|the world.s first frame", re.I)),
)

SELF_TEST_SOURCE = """import os
import pathlib
import subprocess
import sys
import time

mode = sys.argv[1] if len(sys.argv) > 1 else ""
pid_file = pathlib.Path(sys.argv[-1])
if mode == "--child":
    pid_file.write_text(str(os.getpid()))
    time.sleep(600)
else:
    child = subprocess.Popen([sys.executable, __file__, "--child", str(pid_file)])
    pid_file.write_text(str(os.getpid()) + "\\n" + str(child.pid))
    if mode == "--crash":
        sys.exit(3)
    child.wait()
"""

if sys.platform == "win32":

    class BasicLimit(ctypes.Structure):
        _fields_ = (
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        )

    class IoCounters(ctypes.Structure):
        _fields_ = tuple((name, ctypes.c_ulonglong) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
        ))

    class ExtendedLimit(ctypes.Structure):
        _fields_ = (
            ("BasicLimitInformation", BasicLimit),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        )

    def pid_list_type(count):
        return type("JobPidList{}".format(count), (ctypes.Structure,), {
            "_fields_": (
                ("NumberOfAssignedProcesses", wintypes.DWORD),
                ("NumberOfProcessIdsInList", wintypes.DWORD),
                ("ProcessIdList", ctypes.c_size_t * count),
            ),
        })


class Job:
    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    JOB_OBJECT_BASIC_PROCESS_ID_LIST = 3
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    ERROR_MORE_DATA = 234
    ERROR_ACCESS_DENIED = 5
    STILL_ACTIVE = 259

    def __init__(self):
        self.handle = None
        self.mode = "none"
        self.error = 0
        if KERNEL32 is None:
            self.mode = "fallback"
            return
        KERNEL32.CreateJobObjectW.restype = wintypes.HANDLE
        KERNEL32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        KERNEL32.SetInformationJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
        KERNEL32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        KERNEL32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
        KERNEL32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        KERNEL32.ResumeThread.argtypes = [wintypes.HANDLE]
        KERNEL32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        KERNEL32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        KERNEL32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = KERNEL32.CreateJobObjectW(None, None)
        if not handle:
            self.error = ctypes.get_last_error()
            self.mode = "fallback"
            return
        limits = ExtendedLimit()
        limits.BasicLimitInformation.LimitFlags = self.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not KERNEL32.SetInformationJobObject(
            handle, self.JOB_OBJECT_EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)
        ):
            self.error = ctypes.get_last_error()
            KERNEL32.CloseHandle(handle)
            self.mode = "fallback"
            return
        self.handle = handle
        self.mode = "job"

    def assign(self, proc):
        if self.handle is None:
            self.error = self.ERROR_ACCESS_DENIED
            return False
        handle = getattr(proc, "_handle", None)
        if handle is None:
            return False
        ok = KERNEL32.AssignProcessToJobObject(self.handle, int(handle))
        if not ok:
            self.error = ctypes.get_last_error()
            self.disable()
        return bool(ok)

    def resume(self, proc):
        if KERNEL32 is None:
            return
        handle = getattr(proc, "_handle", None)
        if handle is not None:
            KERNEL32.ResumeThread(int(handle))

    def disable(self):
        if self.handle is not None:
            KERNEL32.CloseHandle(self.handle)
            self.handle = None
        self.mode = "fallback"

    def pids(self):
        if self.handle is None:
            return []
        count = 16
        while count <= 4096:
            buf = pid_list_type(count)()
            ok = KERNEL32.QueryInformationJobObject(
                self.handle, self.JOB_OBJECT_BASIC_PROCESS_ID_LIST, ctypes.byref(buf), ctypes.sizeof(buf), None
            )
            if ok:
                return [int(p) for p in buf.ProcessIdList[:buf.NumberOfProcessIdsInList]]
            error = ctypes.get_last_error()
            if error == self.ERROR_MORE_DATA:
                count *= 2
                continue
            self.error = error
            return []
        return []

    def terminate(self):
        if self.handle is not None and not KERNEL32.TerminateJobObject(self.handle, 1):
            self.error = ctypes.get_last_error()

    def close(self):
        if self.handle is not None:
            KERNEL32.CloseHandle(self.handle)
            self.handle = None

    def alive(self, pid):
        if KERNEL32 is None or pid <= 0:
            return False
        handle = KERNEL32.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() == self.ERROR_ACCESS_DENIED
        code = wintypes.DWORD()
        ok = KERNEL32.GetExitCodeProcess(handle, ctypes.byref(code))
        KERNEL32.CloseHandle(handle)
        return bool(ok) and code.value == self.STILL_ACTIVE

    def wait_gone(self, pids, seconds):
        left = {int(p) for p in pids if int(p) > 0}
        deadline = time.time() + seconds
        while left and time.time() < deadline:
            left = {p for p in left if self.alive(p)}
            if left:
                time.sleep(0.2)
        return sorted(left)


def launch(cmd, env, out, err):
    flags = getattr(subprocess, "CREATE_SUSPENDED", 0) if sys.platform == "win32" else 0
    proc = subprocess.Popen(cmd, cwd=str(TREE), env=env, stdout=out, stderr=err, creationflags=flags)
    job = Job()
    job.assign(proc)
    job.resume(proc)
    return proc, job


def stop(proc, job, extra_pids=()):
    known = {proc.pid}
    known.update(int(p) for p in extra_pids if str(p).isdigit())
    known.update(job.pids())
    mode, error = job.mode, job.error
    job.terminate()
    remaining = job.wait_gone(known, 12)
    if remaining:
        for pid in remaining:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        remaining = job.wait_gone(known, 8)
    if proc.poll() is None:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    job.close()
    return {
        "mode": mode, "job_error": error, "pids": sorted(known),
        "remaining": remaining, "zero_orphans": not remaining,
    }


def signature(line):
    s = re.sub(r"^\S+Z\s+", "", line)
    s = re.sub(r"0x[0-9a-fA-F]+", "0xH", s)
    s = re.sub(r"\b[0-9a-f]{12,16}\b", "HASH", s)
    s = re.sub(r"\b\d{2,}\b", "N", s)
    return s[:200]


def build(log):
    env = dict(os.environ)
    env["CARGO_HOME"] = str(CARGO / "cargo")
    env["RUSTUP_HOME"] = str(CARGO / "rustup")
    env["PATH"] = str(CARGO / "cargo" / "bin") + os.pathsep + env["PATH"]
    cmd = ["cargo", "build", "--profile", "diag", "-p", "gambiarra", "--features", "diagnostics"]
    with log.open("w", encoding="utf-8", errors="replace") as f:
        r = subprocess.run(cmd, cwd=TREE, env=env, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        text = log.read_text("utf-8", "replace")
        errs = [l for l in text.splitlines() if l.startswith("error") or l.strip().startswith("-->")]
        print("BUILD FAILED")
        print("\n".join(errs[:24]) or text[-2000:])
    return r.returncode == 0


def sanitize(value):
    s = str(value)
    for key in ("USERPROFILE", "LOCALAPPDATA", "TEMP", "TMP"):
        root = os.environ.get(key)
        if root:
            s = s.replace(root, "$" + key)
    return s.replace(str(Path.home()), "$HOME")


def file_hash(path):
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_head():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=TREE,
                                       stderr=subprocess.DEVNULL).decode("ascii", "replace").strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def effective_config(env, text, args):
    lines = [ANSI.sub("", l).rstrip() for l in text.splitlines()]
    size_line = next((l for l in lines if "title renders at this size" in l), "(not in log)")
    match = re.search(r"w[=: ]+(\d+).*?h[=: ]+(\d+)", size_line, re.I)
    effective = "w={} h={}".format(match.group(1), match.group(2)) if match else "(not in log)"
    gpu = {
        "luid": next((sanitize(l) for l in lines if re.search(r"\bLUID\b", l, re.I)), "(not in log)"),
        "wave": next((sanitize(l) for l in lines if "host wave lanes" in l), "(not in log)"),
        "adapter": next((sanitize(l) for l in lines if re.search(r"adapter", l, re.I)), "(not in log)"),
    }
    return {
        "commit": git_head(),
        "runner": {"path": sanitize(EXE), "sha256": file_hash(EXE)},
        "title": {"path": sanitize(GAME), "sha256": file_hash(GAME)},
        "gpu": gpu,
        "console": args.console,
        "resolution": {
            "requested": env.get("GAMBIARRA_RENDER_SIZE", "(default)"),
            "effective": effective,
        },
        "preset": {"no_preset_flag": "--no-preset" in sys.argv, "args": sanitize(" ".join(sys.argv[1:]))},
        "cache": {
            "cache_dir": sanitize(env.get("GAMBIARRA_CACHE_DIR", "(default)")),
            "levels_on_demand": env.get("GAMBIARRA_LEVELS_ON_DEMAND", "(default)"),
        },
        "env": {k: sanitize(v) for k, v in sorted(env.items())
                if k.startswith("GAMBIARRA_") or k in ("RUST_LOG", "RUST_BACKTRACE")},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--timeout", type=float, default=300)
    ap.add_argument("--keys", default="40:Enter,55:Enter,70:Enter,90:Enter,110:Enter")
    ap.add_argument("--console", default="series-x")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--dred", action="store_true", help="GAMBIARRA_D3D12_DRED=1")
    ap.add_argument("--timing", action="store_true", help="GAMBIARRA_GPU_TIMING=1")
    ap.add_argument("--no-debug-layer", action="store_true")
    ap.add_argument("--skip-pipelines", default="", help="GAMBIARRA_SKIP_PIPELINES=<hashes>")
    ap.add_argument("--env", action="append", default=[], help="NAME=VALUE, repeatable")
    ap.add_argument("--after-world", type=float, default=12,
                    help="seconds to keep running once the world renders")
    ap.add_argument("--self-test", action="store_true", help="validate timeout and cleanup with a disposable tree")
    ap.add_argument("--self-test-fatal", action="store_true", help="disposable parent exits 3 with a live child")
    ap.add_argument("--discard-frames", action="store_true", help="delete only this run's capture folder")
    args = ap.parse_args()

    run = RUNS / "{:%Y%m%d-%H%M%S}-{}".format(datetime.now(), args.label)
    run.mkdir(parents=True, exist_ok=True)
    frames = run / "frames"

    if args.self_test:
        sleeper = run / "sleeper.py"
        sleeper.write_text(SELF_TEST_SOURCE, encoding="utf-8")
        pid_file = run / "pids.txt"
        cmd = [sys.executable, str(sleeper)]
        if args.self_test_fatal:
            cmd += ["--crash"]
        cmd += [str(pid_file)]
        env = dict(os.environ)
        for pair in args.env:
            name, _, value = pair.partition("=")
            env[name] = value
    else:
        if args.build and not build(run / "build.log"):
            return 2
        if not EXE.exists():
            print("no runner at {}".format(EXE))
            return 2
        frames.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env["GAMBIARRA_CAPTURE"] = str(frames)
        env["GAMBIARRA_CAPTURE_WORLD"] = "0,2,8"
        if args.keys:
            env["GAMBIARRA_KEYS"] = args.keys
        if not args.no_debug_layer:
            env["GAMBIARRA_D3D12_DEBUG"] = "1"
        if args.dred:
            env["GAMBIARRA_D3D12_DRED"] = "1"
        if args.timing:
            env["GAMBIARRA_GPU_TIMING"] = "1"
        if args.skip_pipelines:
            env["GAMBIARRA_SKIP_PIPELINES"] = args.skip_pipelines
        for pair in args.env:
            name, _, value = pair.partition("=")
            env[name] = value
        cmd = [str(EXE), "run", str(GAME), "--execute", "--console", args.console]

    err_path, out_path = run / "stderr.log", run / "stdout.log"
    started = time.time()
    with err_path.open("wb") as err, out_path.open("wb") as out:
        proc, job = launch(cmd, env, out, err)
        counts, kept, sigs, reached = {}, {}, {}, {}
        verdict, cause, world_at = "", "", None
        read = 0
        while True:
            now = time.time() - started
            with err_path.open("r", encoding="utf-8", errors="replace") as f:
                f.seek(read)
                new = f.read()
                read = f.tell()
            for raw in new.splitlines():
                line = ANSI.sub("", raw).rstrip()
                if not line:
                    continue
                for name, pattern in MILESTONES:
                    if name not in reached and pattern.search(line):
                        reached[name] = now
                for bucket, pattern in RULES:
                    if not pattern.search(line):
                        continue
                    counts[bucket] = counts.get(bucket, 0) + 1
                    s = signature(line)
                    sigs.setdefault(bucket, {})
                    sigs[bucket][s] = sigs[bucket].get(s, 0) + 1
                    if bucket in VERBATIM and len(kept.setdefault(bucket, [])) < 6:
                        kept[bucket].append(line[:300])
                    if bucket == "world_frame" and world_at is None:
                        world_at = now
                    elif bucket == "fatal" and not verdict:
                        verdict, cause = "FATAL", line[:300]
                    elif bucket == "gpu_removed" and "device removed" in line.lower() and not verdict:
                        verdict, cause = "GPU_REMOVED", line[:300]
                    break
            if verdict:
                time.sleep(2)
                break
            if world_at is not None and now - world_at > args.after_world:
                verdict = "GAMEPLAY"
                break
            if proc.poll() is not None:
                verdict = verdict or ("GAMEPLAY" if world_at is not None else "EXITED")
                break
            if now > args.timeout:
                verdict = "TIMEOUT"
                break
            time.sleep(0.4)
        extra = []
        if args.self_test and pid_file.is_file():
            extra = [p for p in pid_file.read_text("utf-8", "replace").split() if p.isdigit()]
        cleanup = stop(proc, job, extra)

    took = time.time() - started
    if not cleanup["zero_orphans"]:
        verdict = "ORPHANS" if not args.self_test else "SELFTEST_ORPHANS"
    elif args.self_test and verdict in ("TIMEOUT", "EXITED"):
        verdict = "SELFTEST_OK"

    capture = Path(env.get("GAMBIARRA_CAPTURE", "")) if env.get("GAMBIARRA_CAPTURE") else None
    shots = sorted(p.name for p in capture.glob("*.png")) if capture and capture.is_dir() else []
    text = err_path.read_text("utf-8", "replace")
    config = effective_config(env, text, args)
    summary = {
        "label": args.label, "verdict": verdict, "cause": cause, "seconds": round(took, 1),
        "exit": proc.returncode, "reached": {k: round(v, 1) for k, v in reached.items()},
        "counts": counts, "cleanup": cleanup, "config": config,
        "capture": sanitize(capture) if capture else None,
        "frames": shots, "run": sanitize(run),
    }
    (run / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# {} - {} ({:.0f}s, exit {})".format(args.label, verdict, took, proc.returncode), ""]
    if cause:
        lines += ["## cause", "    " + cause, ""]
    lines.append("## reached: " + (", ".join("{} @{:.0f}s".format(k, v) for k, v in reached.items()) or "nothing"))
    lines += ["", "## cleanup",
              "- mode: {}".format(cleanup["mode"]),
              "- requested_timeout_s: {}".format(args.timeout),
              "- elapsed_s: {:.1f}".format(took),
              "- pids: {}".format(", ".join(str(p) for p in cleanup["pids"]) or "(none)"),
              "- remaining: {}".format(", ".join(str(p) for p in cleanup["remaining"]) or "(none)"),
              "- zero_orphans: {}".format(cleanup["zero_orphans"])]
    lines += ["", "## counts"]
    for bucket, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        lines.append("- {}: {}".format(bucket, n))
    for bucket in ("fatal", "gpu_removed", "shader_no_translate", "raytracing", "mesh_missing", "sm66_refused", "world_frame"):
        if bucket in kept:
            lines += ["", "## {} (first {})".format(bucket, len(kept[bucket]))]
            lines += ["    " + l for l in kept[bucket]]
    for bucket in ("pipeline_refused", "texture_refused", "not_implemented", "debug_layer"):
        top = sorted(sigs.get(bucket, {}).items(), key=lambda kv: -kv[1])[:5]
        if top:
            lines += ["", "## {} - top signatures".format(bucket)]
            lines += ["    {:5d}  {}".format(n, s) for s, n in top]
    lines += ["", "## config"]
    for key in ("commit", "runner", "title", "gpu", "console", "resolution", "preset", "cache"):
        lines.append("- {}: {}".format(key, json.dumps(config[key], ensure_ascii=False)))
    lines += ["", "## effective env"]
    lines += ["- {}={}".format(k, v) for k, v in config["env"].items()]
    lines += ["", "## frames: {} at {}".format(len(shots), sanitize(capture) if capture else "(none)"),
              "", "log: {}".format(sanitize(err_path))]
    report = "\n".join(lines)
    (run / "report.md").write_text(report, encoding="utf-8")

    if args.discard_frames and capture and capture.is_dir():
        try:
            if capture.resolve().is_relative_to(run.resolve()):
                shutil.rmtree(capture)
        except OSError:
            pass

    print(report)
    return 0 if verdict in ("GAMEPLAY", "SELFTEST_OK") else 1


if __name__ == "__main__":
    sys.exit(main())
