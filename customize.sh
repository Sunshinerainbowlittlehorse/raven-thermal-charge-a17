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
ui_print "Raven A17 Thermal + Native Adaptive Charging 1.2.2"
ui_print "Native PD/PPS, JEITA and CV; service is read-only. No wattage cap."
chmod 0755 "$MODPATH/service.sh"
