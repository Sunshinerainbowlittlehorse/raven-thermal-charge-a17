SKIPUNZIP=0
ui_print "Raven A17 Thermal + GBMS Balanced Assist"
ui_print "  - SOC-aware 16.5W / 16W / 15W / 12W / 6W requests"
ui_print "  - Thermal and battery safety limits remain active"
[ -f "$MODPATH/service.sh" ] && chmod 0755 "$MODPATH/service.sh"
