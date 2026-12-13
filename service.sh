#!/system/bin/sh
# GBMS owns PD/PPS, current, JEITA and CV. This service only reads telemetry.
LOG=/data/local/tmp/raven_thermal_charge_a17.log
PS=/sys/class/power_supply
CDEV=/dev/thermal/cdev-by-name
TZ=/dev/thermal/tz-by-name

read_value() {
    local value
    if [ -r "$1" ] && IFS= read -r value < "$1" && [ -n "$value" ]; then
        printf '%s' "$value"
    else
        printf 'unavailable'
    fi
}

log_sample() {
    local size
    size=$({ wc -c < "$LOG"; } 2>/dev/null) || size=0
    if [ "$size" -ge 65536 ]; then
        mv -f "$LOG" "$LOG.1" || return
    fi
    printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >> "$LOG"
}

last=
ticks=12
while :; do
    status=$(read_value "$PS/battery/status")
    temp=$(read_value "$PS/battery/temp")
    soc=$(read_value "$PS/battery/capacity")
    online=$(read_value "$PS/usb/online")
    pps=$(read_value "$PS/gcpm_pps/online")
    phase=$(read_value "$PS/gcpm/charge_type")
    fcc=$(read_value "$CDEV/fcc/cur_state")
    dc=$(read_value "$CDEV/dc_icl/cur_state")
    cpu0=$(read_value "$CDEV/thermal-cpufreq-0/cur_state")
    cpu1=$(read_value "$CDEV/thermal-cpufreq-1/cur_state")
    cpu2=$(read_value "$CDEV/thermal-cpufreq-2/cur_state")
    gpu=$(read_value "$CDEV/thermal-gpufreq-0/cur_state")
    health=native
    number=${temp#-}
    case "$number" in
        ''|*[!0-9]*|?????*) health=sensor_fault ;;
        *)
            if [ "$temp" -lt 0 ]; then health=cold_native_protection_required
            elif [ "$temp" -ge 550 ]; then health=hot_native_protection_required; fi ;;
    esac
    state="$status/$online/$pps/$phase/$fcc/$dc/$cpu0/$cpu1/$cpu2/$gpu/$health"
    if [ "$1" = --once ] || [ "$state" != "$last" ] || [ "$ticks" -ge 12 ]; then
        sample="v1.2.3 monitor_only status=$status usb_online=$online pps_online=$pps phase=$phase temp_dC=$temp soc=$soc health=$health"
        sample="$sample battery_uV=$(read_value "$PS/battery/voltage_now") battery_uA_signed=$(read_value "$PS/battery/current_now")"
        sample="$sample usb_uV=$(read_value "$PS/usb/voltage_now") usb_uA=$(read_value "$PS/usb/current_now")"
        sample="$sample demand_uA=$(read_value "$PS/gcpm/constant_charge_current_max") contract_uV=$(read_value "$PS/tcpm-source-psy-i2c-max77759tcpc/voltage_max") contract_uA=$(read_value "$PS/tcpm-source-psy-i2c-max77759tcpc/current_max")"
        sample="$sample pd=$(read_value "$PS/tcpm-source-psy-i2c-max77759tcpc/usb_type") role=$(read_value /sys/class/typec/port0/power_role) fcc=$fcc dc_icl=$dc wlc_fcc=$(read_value "$CDEV/wlc_fcc/cur_state") usbc_port=$(read_value "$CDEV/usbc-port/cur_state")"
        sample="$sample disp_mC=$(read_value "$TZ/disp_therm/temp") qi_mC=$(read_value "$TZ/qi_therm/temp") quiet_mC=$(read_value "$TZ/quiet_therm/temp") usb1_mC=$(read_value "$TZ/usb_pwr_therm/temp") usb2_mC=$(read_value "$TZ/usb_pwr_therm2/temp")"
        sample="$sample cpu0_state=$cpu0 cpu1_state=$cpu1 cpu2_state=$cpu2 gpu_state=$gpu"
        if [ "$1" = --once ]; then
            printf '%s\n' "$sample"
            exit 0
        fi
        log_sample "$sample"
        last=$state
        ticks=0
    fi
    sleep 5
    ticks=$((ticks + 1))
done
