#!/system/bin/sh
# Raven A17 Thermal + GBMS Balanced Assist
# Single-node, SOC-aware charging assist for Pixel 6 Pro's Google charging stack.

LOG_FILE=/data/local/tmp/raven_thermal_charge_a17.log
CC_NODE=/sys/class/power_supply/battery/constant_charge_current_max
TEMP_NODE=/sys/class/power_supply/battery/temp
VOLT_NODE=/sys/class/power_supply/battery/voltage_now
CUR_NODE=/sys/class/power_supply/battery/current_now
CAP_NODE=/sys/class/power_supply/battery/capacity
STATUS_NODE=/sys/class/power_supply/battery/status

TAPER_START_TEMP=450
TAPER_END_TEMP=500
HARD_STOP_TEMP=550
RESTORE_TEMP=520
POWER_LOW_SOC_UW=16500000000000
POWER_MID_SOC_UW=16000000000000
POWER_NORMAL_SOC_UW=15000000000000
POWER_HIGH_SOC_UW=12000000000000
POWER_NEAR_FULL_UW=6000000000000
DEFAULT_VOLTAGE_UV=4000000
MIN_TRICKLE_CURRENT=1000000
LOOP_DELAY=5
VERIFY_DELAY=1
REVERT_TOLERANCE_UA=150000
MAX_LOG_SIZE=262144

mkdir -p /data/local/tmp 2>/dev/null
if [ -f "$LOG_FILE" ]; then
  LOG_SIZE=$(wc -c < "$LOG_FILE" 2>/dev/null)
  case "$LOG_SIZE" in ''|*[!0-9]*) LOG_SIZE=0;; esac
  [ "$LOG_SIZE" -gt "$MAX_LOG_SIZE" ] && : > "$LOG_FILE"
fi

log() {
  printf '%s - %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >> "$LOG_FILE"
}

read_node() {
  [ -r "$1" ] && cat "$1" 2>/dev/null
}

valid_number() {
  case "$1" in
    ''|*[!0-9]*) return 1 ;;
    *) return 0 ;;
  esac
}

write_current() {
  valid_number "$1" || return 1
  [ -w "$CC_NODE" ] || return 1
  printf '%s\n' "$1" > "$CC_NODE" 2>/dev/null
}

sleep 15
log "=== GBMS balanced assist 1.2.0 starting ==="

if [ ! -e "$CC_NODE" ]; then
  log "DISABLED: battery constant_charge_current_max node is absent"
  exit 0
fi
if [ ! -w "$CC_NODE" ]; then
  log "DISABLED: battery constant_charge_current_max node is not writable"
  exit 0
fi

STOPPED=0
LAST_STOP_LOG=0
LAST_TIER=

while true; do
  STATUS=$(read_node "$STATUS_NODE")
  [ "$STATUS" = "Charging" ] || {
    sleep "$LOOP_DELAY"
    continue
  }

  TEMP=$(read_node "$TEMP_NODE")
  valid_number "$TEMP" || TEMP=550
  VOLT=$(read_node "$VOLT_NODE")
  valid_number "$VOLT" || VOLT=$DEFAULT_VOLTAGE_UV
  [ "$VOLT" -gt 0 ] 2>/dev/null || VOLT=$DEFAULT_VOLTAGE_UV
  CAP=$(read_node "$CAP_NODE")
  valid_number "$CAP" || CAP=100

  TEMP_C=$((TEMP / 10))
  TEMP_TENTH=$((TEMP % 10))

  if [ "$STOPPED" -eq 1 ]; then
    if [ "$TEMP" -lt "$RESTORE_TEMP" ]; then
      STOPPED=0
      log "Temp ${TEMP_C}.${TEMP_TENTH}C < 52.0C, resuming GBMS assist"
    else
      write_current 0
      sleep "$LOOP_DELAY"
      continue
    fi
  fi

  if [ "$TEMP" -ge "$HARD_STOP_TEMP" ]; then
    STOPPED=1
    write_current 0
    [ "$LAST_STOP_LOG" -eq 0 ] && log "HARD STOP: ${TEMP_C}.${TEMP_TENTH}C >= 55.0C, requested current 0"
    LAST_STOP_LOG=1
    sleep "$LOOP_DELAY"
    continue
  fi
  LAST_STOP_LOG=0

  if [ "$CAP" -lt 60 ]; then
    BASE_POWER_UW=$POWER_LOW_SOC_UW
    SOC_TIER=SOC_0_60
  elif [ "$CAP" -lt 75 ]; then
    BASE_POWER_UW=$POWER_MID_SOC_UW
    SOC_TIER=SOC_60_75
  elif [ "$CAP" -lt 85 ]; then
    BASE_POWER_UW=$POWER_NORMAL_SOC_UW
    SOC_TIER=SOC_75_85
  elif [ "$CAP" -lt 90 ]; then
    BASE_POWER_UW=$POWER_HIGH_SOC_UW
    SOC_TIER=SOC_85_90
  else
    BASE_POWER_UW=$POWER_NEAR_FULL_UW
    SOC_TIER=SOC_90_PLUS
  fi

  FULL_CURRENT=$((BASE_POWER_UW / VOLT))
  if [ "$TEMP" -lt "$TAPER_START_TEMP" ]; then
    TARGET=$FULL_CURRENT
    TEMP_TIER=COOL
  elif [ "$TEMP" -lt "$TAPER_END_TEMP" ]; then
    SPAN=$((TAPER_END_TEMP - TAPER_START_TEMP))
    INTO=$((TEMP - TAPER_START_TEMP))
    TARGET=$((FULL_CURRENT - ((FULL_CURRENT - MIN_TRICKLE_CURRENT) * INTO / SPAN)))
    [ "$TARGET" -lt "$MIN_TRICKLE_CURRENT" ] && TARGET=$MIN_TRICKLE_CURRENT
    TEMP_TIER=TAPER_45_50
  else
    TARGET=$MIN_TRICKLE_CURRENT
    TEMP_TIER=HOT_TRICKLE
  fi
  TIER=${SOC_TIER}_${TEMP_TIER}

  write_current "$TARGET"
  sleep "$VERIFY_DELAY"
  READBACK=$(read_node "$CC_NODE")
  ACTUAL=$(read_node "$CUR_NODE")
  case "$ACTUAL" in -* ) ACTUAL=${ACTUAL#-};; esac
  valid_number "$ACTUAL" || ACTUAL=0
  MEASURED_POWER_UW=$((VOLT * ACTUAL / 1000000))

  if [ "$TIER" != "$LAST_TIER" ]; then
    log "TIER: ${TIER} Temp:${TEMP_C}.${TEMP_TENTH}C Batt:${CAP}% Request:${TARGET}uA Measured:${ACTUAL}uA Power:${MEASURED_POWER_UW}uW"
    LAST_TIER=$TIER
  fi

  if valid_number "$READBACK"; then
    DIFF=$((READBACK - TARGET))
    [ "$DIFF" -lt 0 ] && DIFF=$((-DIFF))
    if [ "$DIFF" -gt "$REVERT_TOLERANCE_UA" ]; then
      log "REVERTED: Temp:${TEMP_C}.${TEMP_TENTH}C Batt:${CAP}% Tier:${TIER} Target:${TARGET}uA Readback:${READBACK}uA Measured:${ACTUAL}uA Power:${MEASURED_POWER_UW}uW"
    fi
  else
    log "NO_READBACK: Temp:${TEMP_C}.${TEMP_TENTH}C Batt:${CAP}% Tier:${TIER} Target:${TARGET}uA Measured:${ACTUAL}uA Power:${MEASURED_POWER_UW}uW"
  fi

  sleep "$LOOP_DELAY"
done
