// Included in the pinned Muse SDK's muse_ui.c. LVGL objects stay on its UI task.
#pragma once
#if MUSE_HOME_UI || CONFIG_MUSE_LATEST_REPLY
#error Unexpected page layout on JC3248W535
#endif

static lv_obj_t *deck_jelly, *deck_label, *deck_caption, *deck_bell, *deck_bubbles[4];
static lv_obj_t *deck_shape(lv_obj_t *parent, int x, int y, int w, int h, int radius, uint32_t rgb)
{
    lv_obj_t *obj = lv_obj_create(parent);
    lv_obj_remove_style_all(obj);
    lv_obj_remove_flag(obj, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_size(obj, w, h);
    lv_obj_set_pos(obj, x, y);
    lv_obj_set_style_radius(obj, radius, 0);
    lv_obj_set_style_bg_color(obj, lv_color_hex(rgb), 0);
    lv_obj_set_style_bg_opa(obj, LV_OPA_COVER, 0);
    return obj;
}

static lv_obj_t *deck_text(const char *str, int y, const lv_font_t *font, uint32_t rgb)
{
    lv_obj_t *obj = lv_label_create(s_status);
    lv_obj_set_style_text_font(obj, font, 0);
    lv_obj_set_style_text_color(obj, lv_color_hex(rgb), 0);
    lv_label_set_text(obj, str);
    lv_obj_align(obj, LV_ALIGN_TOP_MID, 0, y);
    return obj;
}

static void deck_build(void)
{
    lv_obj_set_style_pad_all(s_status, 0, 0);
    lv_obj_set_style_bg_color(s_status, lv_color_hex(0x06182b), 0);
    lv_obj_remove_flag(s_status, LV_OBJ_FLAG_SCROLLABLE);
    deck_text("A G E N T D E C K", 47, &lv_font_montserrat_14, 0x8bc2d7);
    deck_text("MUSE   /   DIRECT", 75, &lv_font_montserrat_16, 0xd1f4ff);
    deck_jelly = deck_shape(s_status, 106, 142, 108, 112, 0, 0);
    lv_obj_set_style_bg_opa(deck_jelly, LV_OPA_TRANSP, 0);
    for (int i = 0; i < 5; ++i)
        deck_shape(deck_jelly, 10 + 19*i, 48, 12, 46 + (i%2)*13, 6, 0x489ecd);
    deck_bell = deck_shape(deck_jelly, 0, 0, 108, 77, 38, 0x63e2ce);
    deck_shape(deck_jelly, 14, 16, 22, 9, 5, 0xe0ffff);
    for (int i = 0; i < 2; ++i)
        deck_shape(deck_jelly, 32 + 36*i, 38, 8, 13, 4, 0x08203d);
    deck_shape(deck_jelly, 49, 53, 10, 4, 2, 0x08203d);
    for (int i = 0; i < 4; ++i) {
        int d = 6 + 4*(i%2);
        deck_bubbles[i] = deck_shape(s_status, 0, 0, d, d, d/2, 0x337995);
    }
    deck_label = deck_text("Connecting", 298, &lv_font_montserrat_28, 0x68dfdc);
    deck_caption = deck_text("Waiting for Muse", 343, &lv_font_montserrat_16, 0xb4cddc);
    deck_text("Swipe left for Muse", 406, &lv_font_montserrat_14, 0x80a4bb);
}

// Presence belongs to the associated Muse. It is not a per-task success signal.
static void deck_tick(muse_mode_t mode, float now)
{
    if (!s_status || lv_tileview_get_tile_active(s_tv) != s_status) return;
    static float next_tick;
    if (now < next_tick) return;
    next_tick = now + 0.1f;
    static muse_presence_t presence;
    static uint32_t version;
    char unused[MUSE_PRESENCE_TEXT_MAX];
    muse_state_presence(&presence, unused, sizeof unused, &version);
    const char *label = "Waiting", *caption = "No live status yet";
    uint32_t color = 0x94b8d1;
    if (mode == MUSE_MODE_ERROR) {
        label = "Error"; caption = "Check the Muse screen"; color = 0xff897e;
    } else if (s_idle_name != MODE_NAMES[MUSE_MODE_IDLE]) {
        label = "Offline"; caption = s_idle_name;
    } else if (presence == MUSE_PRESENCE_APPROVAL) {
        label = "Approval"; caption = "Review in the Muse app"; color = 0xffc76b;
    } else if (presence == MUSE_PRESENCE_NO_CREDITS) {
        label = "No credits"; caption = "Check the Muse app"; color = 0xff897e;
    } else if (mode == MUSE_MODE_THINKING || mode == MUSE_MODE_SPEAKING ||
               mode == MUSE_MODE_LISTENING || presence == MUSE_PRESENCE_BUSY) {
        label = mode == MUSE_MODE_THINKING ? "Thinking" :
                mode == MUSE_MODE_SPEAKING ? "Replying" :
                mode == MUSE_MODE_LISTENING ? "Listening" : "Working";
        caption = "Muse is active"; color = 0x96a7ff;
    } else if (presence == MUSE_PRESENCE_IDLE) {
        label = "Ready"; caption = "Muse is idle"; color = 0x63e2ce;
    }
    if (strcmp(lv_label_get_text(deck_label), label)) {
        lv_label_set_text(deck_label, label);
        lv_obj_set_style_text_color(deck_label, lv_color_hex(color), 0);
        lv_obj_set_style_bg_color(deck_bell, lv_color_hex(color), 0);
    }
    if (strcmp(lv_label_get_text(deck_caption), caption))
        lv_label_set_text(deck_caption, caption);
    lv_obj_set_y(deck_jelly, 142 + (int)(8*sinf(now*1.7f)));
    for (int i = 0; i < 4; ++i) {
        int x = (i < 2 ? 48 : 246) + (i%2)*17 + (int)(7*sinf(now+i));
        lv_obj_set_pos(deck_bubbles[i], x, 265 - ((int)(now*26) + i*41)%158);
    }
}
