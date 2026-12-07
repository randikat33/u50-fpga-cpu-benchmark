#!/usr/bin/env python3
"""e0lib.py - shared helpers of experiment E0 (wall-power check, Paper 2 / JPDC).

E0 measures nothing new at the sensors: it repeats a few steady-state combinations with long windows (>= 120 s) while
the server's BMC (or a plug-in meter) logs wall power once a second, so that every winner can be checked at the plug.
All times are UTC (Unix epoch seconds in the files, ISO 8601 in the run log)."""
import csv, datetime, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
RES = os.path.join(ROOT, "results")
E0 = os.path.join(RES, "e0")
IDLE_S = 600.0            # 10 minutes of idle at the start and the end of each session
SETTLE_S = 30.0           # idle seconds before each job, so the wall reading of one job does not run into the next
REPS = 3
WINDOW_S = 120.0          # steady-state window of every single-device and co-execution job
SCHED_WINDOW_S = 300.0    # window of every two-server plan job (at least 5 minutes)

RUNLOG_KEYS = ["run_id", "machine", "combination", "case", "target", "scheme", "steps", "pairs", "repeat", "kind",
               "start_utc", "end_utc", "t_start_unix", "t_end_unix", "window_s", "pricing_runs", "options_priced",
               "ok", "note"]


def utc(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"


def runlog_path(machine):
    return os.path.join(E0, f"e0_runlog_{machine}.csv")


def runlog(_log_machine, **row):
    """append one row to the machine's run log (UTC start and end of the measured window)"""
    f = runlog_path(_log_machine)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    new = not os.path.exists(f)
    with open(f, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=RUNLOG_KEYS, extrasaction="ignore")
        if new:
            w.writeheader()
        if row.get("t_start_unix") and row.get("t_end_unix"):
            row.setdefault("start_utc", utc(float(row["t_start_unix"])))
            row.setdefault("end_utc", utc(float(row["t_end_unix"])))
            row.setdefault("window_s", round(float(row["t_end_unix"]) - float(row["t_start_unix"]), 3))
        w.writerow(row)


def done_ids(machine):
    f = runlog_path(machine)
    if not os.path.exists(f):
        return set()
    return {r["run_id"] for r in csv.DictReader(open(f)) if r.get("ok") == "1"}


def marks_from_stdout(path):
    """MARK start / MARK end times printed by the programs (epoch seconds for GPU and helper programs)"""
    out = {}
    try:
        for line in open(path, errors="replace"):
            if line.startswith("MARK "):
                p = line.split()
                if len(p) >= 3:
                    try:
                        out[p[1]] = float(p[2])
                    except ValueError:
                        pass
    except FileNotFoundError:
        pass
    return out


def result_values(path):
    out = {}
    try:
        for line in open(path, errors="replace"):
            if line.startswith("RESULT ") and "=" in line:
                k, v = line[7:].strip().split("=", 1)
                out[k] = v
    except FileNotFoundError:
        pass
    return out


def wall_logger_alive(csv_path, max_age_s=10.0):
    """is the wall logger writing? (its last line is younger than max_age_s)"""
    try:
        with open(csv_path, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - 200))
            last = f.read().decode(errors="replace").strip().splitlines()[-1]
        t = float(last.split(",")[0])
        return time.time() - t < max_age_s
    except Exception:
        return False


def check_wall_logger(csv_path, need=True):
    if wall_logger_alive(csv_path):
        return True
    msg = (f"the wall logger is not writing {csv_path}.\nStart it first (it needs sudo):\n"
           f"  sudo nohup python3 scripts/wall_logger.py --out {os.path.relpath(csv_path, ROOT)} --hours 12 "
           f"--stop-file results/e0/STOP_WALL > /dev/null 2>&1 &\n  sleep 5; tail -3 {os.path.relpath(csv_path, ROOT)}")
    if need:
        sys.exit("STOP: " + msg)
    print("WARNING: " + msg)
    return False


IDLE_PROG = ("import time,sys; s=float(sys.argv[1]); print('MARK start %.6f' % time.time(), flush=True); time.sleep(s); "
             "print('MARK end %.6f' % time.time(), flush=True); print('RESULT runs=1'); print('RESULT path_steps=1'); print('RESULT ok=1')")


class Logger:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.f = open(path, "a")

    def __call__(self, s):
        line = f"[{utc(time.time())}] {s}"
        print(line, flush=True)
        self.f.write(line + "\n"); self.f.flush()
