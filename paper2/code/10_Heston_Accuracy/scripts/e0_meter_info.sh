#!/usr/bin/env bash
# e0_meter_info.sh - record what the wall readings are (experiment E0): the BMC and its firmware, the power supplies,
# their input voltage and the DCMI reading, before and after a session. Run with sudo on frodo and on the Supermicro:
#   sudo bash scripts/e0_meter_info.sh frodo before      (and "after" at the end)
# Output: results/e0/meter_info_<machine>_<when>.txt. Reads only; changes nothing.
set -u
M="${1:?machine name (frodo or smc)}"; W="${2:-before}"
OUT="results/e0/meter_info_${M}_${W}.txt"; mkdir -p results/e0
{
  echo "machine: $M   when: $W   utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "== system";            dmidecode -s system-manufacturer 2>/dev/null; dmidecode -s system-product-name 2>/dev/null
  echo "== BMC (ipmitool mc info)"; ipmitool mc info 2>&1
  echo "== DCMI power reading";     ipmitool dcmi power reading 2>&1
  echo "== DCMI power limit";       ipmitool dcmi power get_limit 2>&1
  echo "== power supplies (dmidecode type 39)"; dmidecode -t 39 2>&1
  echo "== sensors: power supplies, input voltage and power"
  ipmitool sdr elist full 2>/dev/null | grep -i -E "ps[ _-]?[0-9]|psu|pwr|power|vin|volt|watt|input|ac " || echo "(no matching sensors)"
  echo "== sensor list: voltage and watts lines"
  ipmitool sensor 2>/dev/null | grep -i -E "ps|psu|vin|input|watt|power" | head -60
} > "$OUT" 2>&1
echo "wrote $OUT"
