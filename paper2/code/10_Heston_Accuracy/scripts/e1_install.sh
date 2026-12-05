#!/usr/bin/env bash
# e1_install.sh - addendum v0.12, E1: install the case table that also reads results/e1/cases_e1.csv, build the separate
# E1 binaries (e1.mk; the registered binaries are not rebuilt), record their sha256 in build/e1_binaries.sha256, and
# check them. Run from the project folder (10_Heston_Accuracy) after the v0.12 registration.
#   frodo:      bash scripts/e1_install.sh frodo
#   Supermicro: bash scripts/e1_install.sh smc
#   RTX:        bash scripts/e1_install.sh rtx
set -eu
MACHINE="${1:?frodo, smc or rtx}"
export HQ_CASES="$PWD/results/e1/cases_e1.csv"
[ -f "$HQ_CASES" ] || { echo "STOP: results/e1/cases_e1.csv missing"; exit 1; }
inst() {  # file original_sha new_sha
  local cur; cur=$(sha256sum "$1" | cut -c1-16)
  if [ "$cur" = "$2" ]; then cp -n "$1" "$1.pre_e1"; cp "$1.e1" "$1"; echo "installed the E1 version of $1"
  elif [ "$cur" = "$3" ]; then echo "$1: E1 version already installed"
  else echo "STOP: $1 is neither the registered ($2) nor the E1 ($3) version: $cur"; exit 1; fi
}
fail=0
if [ "$MACHINE" = frodo ]; then
  inst common/hq_model.hpp f2724824beb84884 e9ded4f8d869b95e
  make -f e1.mk frodo > build/e1_build.log 2>&1 || { tail -20 build/e1_build.log; exit 1; }
  (cd build && sha256sum hq_fpga_e1 hq_native_e1) > build/e1_binaries.sha256
  # 1. the registered cases: the E1 binaries give the registered binaries' results
  for s in ft qe; do
    st=$([ $s = ft ] && echo 64 || echo 8)
    a=$(build/hq_native --case P1 --scheme $s --steps $st --seed 7 --a0 0 --a1 262144 --threads 48 | grep -o '"price[012]":[-0-9.e]*' | tr '\n' ' ')
    b=$(build/hq_native_e1 --case P1 --scheme $s --steps $st --seed 7 --a0 0 --a1 262144 --threads 48 | grep -o '"price[012]":[-0-9.e]*' | tr '\n' ' ')
    [ "$a" = "$b" ] && echo "  CPU-native P1 $s: same prices as the registered binary" || { echo "  CPU-native P1 $s: DIFFERENT"; fail=1; }
    a=$(build/hq_fpga --xclbin build/$s/hq_$s.xclbin --case P1 --scheme $s --steps $st --seed 7 --a0 0 --a1 262144 --runs 1 --wait xrt | grep "^RESULT mom_hash")
    b=$(build/hq_fpga_e1 --xclbin build/$s/hq_$s.xclbin --case P1 --scheme $s --steps $st --seed 7 --a0 0 --a1 262144 --runs 1 --wait xrt | grep "^RESULT mom_hash")
    [ -n "$a" ] && [ "$a" = "$b" ] && echo "  card P1 $s: same moments as the registered host ($a)" || { echo "  card P1 $s: DIFFERENT ($a / $b)"; fail=1; }
  done
  # 2. every E1 kernel: the card's moments equal the CPU float model's (bit for bit, as in Part B)
  python3 - <<'PY' || fail=1
import json, subprocess, re, sys
p = json.load(open("results/predictions_v12/predictions_e1_v12.json"))
bad = 0
for m in sorted(p["measurement"], key=lambda m: m["scheme"]):
    a = ["--case", m["case"], "--scheme", m["scheme"], "--steps", str(m["steps"]), "--seed", "7", "--a0", "0", "--a1", "65536"]
    c = subprocess.run(["build/hq_fpga_e1", "--xclbin", f"build/{m['scheme']}/hq_{m['scheme']}.xclbin"] + a + ["--runs", "1", "--wait", "xrt"], capture_output=True, text=True).stdout
    q = subprocess.run(["build/hq_cpu", "--impl", "avx512", "--threads", "48"] + a, capture_output=True, text=True).stdout
    hc = re.search(r"^RESULT mom_hash=(\S+)", c, re.M); hq = re.search(r"^RESULT mom_hash=(\S+)", q, re.M)
    ok = bool(hc and hq and hc.group(1) == hq.group(1))
    bad += not ok
    print(f"  card = CPU float model, {m['case']} {m['target']} {m['scheme']} {m['steps']} steps: {'yes' if ok else 'NO'}")
sys.exit(1 if bad else 0)
PY
elif [ "$MACHINE" = smc ] || [ "$MACHINE" = rtx ]; then
  ARCH=$([ "$MACHINE" = smc ] && echo sm_70 || echo sm_89)
  inst gpu/hs_gpu_host.hpp 7e030babdab443a7 447f2e597b7a0958
  make -f e1.mk gpu ARCH=$ARCH > build/e1_build.log 2>&1 || { tail -20 build/e1_build.log; exit 1; }
  (cd build && sha256sum hs_gpu_e1) > build/e1_binaries.sha256
  python3 - <<'PY' || fail=1
import subprocess, re, sys
bad = 0
for s, st in (("ft", 64), ("qe", 8)):
    pr = []
    for b in ("build/hs_gpu", "build/hs_gpu_e1"):
        o = subprocess.run([b, "--case", "P1", "--scheme", s, "--steps", str(st), "--a0", "0", "--a1", "1048576", "--seed", "7", "--sync", "block",
                            "--timed", "--runs", "1", "--warmup-s", "0", "--window-s", "0"], capture_output=True, text=True).stdout
        pr.append([float(x) for x in re.findall(r"^RESULT price\d=(\S+)", o, re.M)])
    ok = len(pr[0]) == 3 and all(abs(a - b) <= 1e-9 * max(1.0, abs(a)) for a, b in zip(*pr))
    bad += not ok
    print(f"  GPU P1 {s}: {'same prices as the registered binary' if ok else 'DIFFERENT'} {pr[0]} {pr[1] if not ok else ''}")
sys.exit(1 if bad else 0)
PY
  python3 - <<'PY' || fail=1
import json, subprocess, re, sys
p = json.load(open("results/predictions_v12/predictions_e1_v12.json"))
bad = 0
for m in p["measurement"]:
    o = subprocess.run(["build/hs_gpu_e1", "--case", m["case"], "--scheme", m["scheme"], "--steps", str(m["steps"]), "--a0", "0",
                        "--a1", str(m["pairs_setting"]), "--seed", "7", "--sync", "block", "--timed", "--runs", "1", "--warmup-s", "0",
                        "--window-s", "0"], capture_output=True, text=True).stdout
    ok = re.search(r"^RESULT ok=1", o, re.M) is not None
    bad += not ok
    pr = " ".join(re.findall(r"^RESULT price\d=(\S+)", o, re.M))
    print(f"  GPU {m['case']} {m['target']} {m['scheme']} {m['steps']} steps, setting pairs: ok {int(ok)}, prices {pr}")
sys.exit(1 if bad else 0)
PY
else
  echo "machine: frodo, smc or rtx"; exit 1
fi
echo "E1 binaries:"; cat build/e1_binaries.sha256
[ $fail = 0 ] && echo "E1 INSTALL OK" || { echo "E1 INSTALL FAILED"; exit 1; }
