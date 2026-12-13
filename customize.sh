SKIPUNZIP=0
[ "$(getprop ro.product.vendor.device)" = raven ] || abort "Pixel 6 Pro (raven) only"
[ "$(getprop ro.build.version.sdk)" = 37 ] || abort "Android 17 (API 37) required"
fingerprint=$(getprop ro.vendor.build.fingerprint)
case "$fingerprint" in
    google/raven/raven:17/CP3A.261005.002.A1/*) ;;
    *) abort "Unverified vendor fingerprint: $fingerprint" ;;
esac
[ -r /vendor/etc/thermal_info_config.json ] || abort "Vendor thermal config missing"
[ -r /vendor/etc/thermal_info_config_charge.json ] || abort "Vendor charging config missing"
ui_print "Raven A17 Performance Release + Native Charging 1.2.3"
ui_print "Routine skin CPU/GPU and wired FCC limits removed; higher heat risk."
ui_print "52C skin emergency, native JEITA/CV, USB and wireless protection retained."
ui_print "Read-only diagnostics. No forced PD/PPS, power ceiling or role writes."
chmod 0755 "$MODPATH/service.sh"
