#!/usr/bin/env bash
# e1_check.sh - install the E1 case extension of common/hq_model.hpp, rebuild build/hq_cpu, and check that
# (1) the four registered cases give the same moments as the old binary, (2) a case read from the file with P1's
# parameters gives P1's moments exactly, (3) the AVX-512 code equals the scalar model on an E1 case (--verify).
# Run from the project folder (10_Heston_Accuracy). Changes: common/hq_model.hpp (old copy kept as .pre_e1) and
# build/hq_cpu (old copy kept as build/hq_cpu.pre_e1). Nothing else.
set -eu
ORIG=f2724824beb84884; NEW=e9ded4f8d869b95e
cur=$(sha256sum common/hq_model.hpp | cut -c1-16)
if [ "$cur" = "$ORIG" ]; then
  cp -n common/hq_model.hpp common/hq_model.hpp.pre_e1
  cp -n build/hq_cpu build/hq_cpu.pre_e1
  cp common/hq_model.hpp.e1 common/hq_model.hpp
  echo "installed the E1 header"
elif [ "$cur" = "$NEW" ]; then
  echo "the E1 header is already installed"
else
  echo "STOP: common/hq_model.hpp is neither the registered version ($ORIG) nor the E1 version ($NEW): $cur"; exit 1
fi
[ "$(sha256sum common/hq_model.hpp | cut -c1-16)" = "$NEW" ] || { echo "STOP: header hash"; exit 1; }
make cpu > /dev/null
[ -x build/hq_cpu.pre_e1 ] || { echo "STOP: build/hq_cpu.pre_e1 (the old binary) missing"; exit 1; }
mom() { "$1" --case "$2" --scheme "$3" --impl scalar --steps 16 --seed 301 --a0 0 --a1 65536 --threads 8 | grep RESULT_JSON | python3 -c "import sys,json; r=json.loads(sys.stdin.read()[12:]); print(r['s1_0'], r['s1_1'], r['s1_2'], r['sp_1'])"; }
fail=0
for c in I II III P1; do for s in ft qe; do
  a=$(mom build/hq_cpu.pre_e1 $c $s); b=$(mom build/hq_cpu $c $s)
  if [ "$a" = "$b" ]; then echo "  $c $s: same moments as before"; else echo "  $c $s: DIFFERENT"; fail=1; fi
done; done
T=$(mktemp); printf "name,T,v0,kappa,theta,eps,rho,r,ref0,ref1,ref2,puts\nVP1,1,0.04,1.5,0.04,0.3,-0.6,0.01,31.260968,8.095646,0.141170,1\n" > $T
for s in ft qe; do
  a=$(mom build/hq_cpu P1 $s); b=$(HQ_CASES=$T mom build/hq_cpu VP1 $s)
  if [ "$a" = "$b" ]; then echo "  file case = P1 ($s): yes"; else echo "  file case = P1 ($s): NO"; fail=1; fi
done
rm -f $T
for s in ft qe; do
  v=$(HQ_CASES=results/e1/candidates_e1.csv build/hq_cpu --case D4 --scheme $s --impl avx512 --steps 48 --seed 1 --a0 0 --a1 4096 --verify --threads 8 | grep -c '"ok":1' || true)
  [ "$v" -ge 1 ] && echo "  AVX-512 = scalar on case D4 ($s): yes" || { echo "  AVX-512 = scalar on case D4 ($s): NO"; fail=1; }
done
[ $fail = 0 ] && echo "E1 CHECK OK" || { echo "E1 CHECK FAILED"; exit 1; }
