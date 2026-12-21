"""Apply to an isolated Meta SDK checkout only. No token is needed for this build."""
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent
REV = "dfff3ea5e2b97b493b0b6495cb290dd2221662ed"


def patch(src):
    anchors = [
        ("if (active != s_face && !reading && ui_inactive_ms()",
         "if (active != s_face && active != s_status && !reading && ui_inactive_ms()"),
        ("bool left_pages = s_home;", "bool left_pages = true;"),
        ("if (s_home) {\n            /* Status <-", "{\n            /* Status <-"),
        ("s_tv, s_home ? 1 : 0, 0, s_home ? LV_DIR_HOR : LV_DIR_RIGHT", "s_tv, 1, 0, LV_DIR_HOR"),
        ("s_tv, s_home ? 2 : 1, 0, LV_DIR_LEFT", "s_tv, 2, 0, LV_DIR_LEFT"),
        ("s_ndots = s_tv ? latest + (s_home ? 3 : 2) : 0;", "s_ndots = s_tv ? latest + 3 : 0;"),
        ("lv_obj_set_style_bg_opa(s_status, LV_OPA_COVER, 0);",
         "lv_obj_set_style_bg_opa(s_status, LV_OPA_COVER, 0);\n            deck_build();"),
        ("    update_chrome(now);\n    sync_card();", "    update_chrome(now);\n    deck_tick(mode, now);\n    sync_card();"),
        ("static void on_volume_swipe(lv_event_t *e)\n{", '#include "deck_tile.h"\n\nstatic void on_volume_swipe(lv_event_t *e)\n{'),
    ]
    for old, new in anchors:
        if src.count(old) != 1:
            raise ValueError("Expected a clean pinned Muse UI near " + old)
        src = src.replace(old, new)
    return src


if __name__ == "__main__":
    esp = Path(sys.argv[1]) / "esp32"
    ui = esp / "components/muse/muse_ui.c"
    updated = patch(ui.read_text(encoding="utf8"))
    shutil.copyfile(ROOT / "deck_tile.h", ui.with_name("deck_tile.h"))
    ui.write_text(updated, encoding="utf8")
    with (esp / "devices/sdkconfig.muse-guition-jc3248w535").open("a", encoding="utf8") as file:
        file.write("\nCONFIG_HOMEHUB_TUNNEL=n\nCONFIG_HOMEHUB_ERROR_REPORT=n\n"
                   "CONFIG_HOMEHUB_OTA_ENABLED=n\nCONFIG_GADGET_SDK_TOKEN_CONSOLE=y\n")
