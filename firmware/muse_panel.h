#pragma once
#include "muse_sound.h"
#include <cstring>

namespace Muse35 {
using MuseSound::Cue;
struct Panel {
    lv_obj_t *badge, *bell, *arms[3], *shade, *status, *level, *mute, *alerts, *hint, *rateButton;
};
static Panel home{}, startup{};
static char state[24]="Offline";
static bool working=false;
static uint32_t lastUi=0;
static constexpr uint32_t ink=0xECF7FF, teal=0x6AF1DE, violet=0xB1A0FF, red=0xFF8397;
static bool is(const char* name) { return strcmp(state,name)==0; }

static lv_obj_t* box(lv_obj_t* parent,int x,int y,int w,int h,uint32_t color,int rad) {
    auto* obj=lv_obj_create(parent);
    lv_obj_remove_style_all(obj);
    lv_obj_clear_flag(obj,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_clear_flag(obj,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_pos(obj,x,y); lv_obj_set_size(obj,w,h);
    lv_obj_set_style_radius(obj,rad,0);
    lv_obj_set_style_bg_color(obj,lv_color_hex(color),0);
    lv_obj_set_style_bg_opa(obj,LV_OPA_COVER,0);
    return obj;
}

static lv_obj_t* label(lv_obj_t* parent,const char* text,const lv_font_t* font,uint32_t color) {
    auto* l=lv_label_create(parent);
    lv_obj_clear_flag(l,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_text_font(l,font,0);
    lv_obj_set_style_text_color(l,lv_color_hex(color),0);
    lv_label_set_text(l,text);
    lv_obj_center(l);
    return l;
}
static void updateText(lv_obj_t* l,const char* s) {
    if (strcmp(lv_label_get_text(l),s)!=0) lv_label_set_text(l,s);
}
static lv_obj_t* key(lv_obj_t* parent,int x,int y,int w,const char* text,
                     lv_event_cb_t event,uint32_t bg=0x223A55) {
    auto* b=box(parent,x,y,w,46,bg,13);
    lv_obj_add_flag(b,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_bg_color(b,lv_color_hex(0x416492),LV_STATE_PRESSED);
    lv_obj_add_event_cb(b,event,LV_EVENT_SHORT_CLICKED,nullptr);
    return label(b,text,&lv_font_montserrat_16,ink);
}

static void paint(Panel& p) {
    const uint32_t tint = is("Failed")?red:is("Offline")?0x7790AA:working?violet:teal;
    lv_obj_set_style_bg_color(p.bell,lv_color_hex(tint),0);
    const int phase=(millis()/(working?120:370))%4;
    static const int dy[]={0,2,3,1};
    lv_obj_set_y(p.bell,6+dy[phase]);
    for (int n=0; n<3; n++) {
        lv_obj_set_style_bg_color(p.arms[n],lv_color_hex(tint),0);
        lv_obj_set_height(p.arms[n],12+dy[(phase+n)%4]);
    }
    lv_obj_set_style_border_color(p.badge,lv_color_hex(MuseSound::muted.load()?red:tint),0);
    if (lv_obj_has_flag(p.shade,LV_OBJ_FLAG_HIDDEN)) return;
    updateText(p.status,state);
    lv_obj_set_style_text_color(p.status,lv_color_hex(tint),0);
    char v[16];
    snprintf(v,sizeof(v),"%d / 10",(int)MuseSound::volume.load());
    updateText(p.level,v);
    updateText(p.mute,MuseSound::muted.load()?"Unmute":"Mute");
    updateText(p.alerts,MuseSound::alerts?"Alerts: on":"Alerts: off");
    updateText(p.rateButton,MuseSound::highRate?"48 kHz":"16 kHz");
    char detail[48];
    MuseSound::describe(detail,sizeof(detail));
    updateText(p.hint,detail);
}

static void mount(Panel& p,lv_obj_t* screen) {
    MuseSound::begin();
    p.badge=box(screen,0,0,56,56,0x102036,19);
    lv_obj_align(p.badge,LV_ALIGN_RIGHT_MID,-9,0);
    lv_obj_set_style_border_width(p.badge,1,0);
    lv_obj_set_style_bg_opa(p.badge,LV_OPA_90,0);
    lv_obj_add_flag(p.badge,LV_OBJ_FLAG_CLICKABLE);
    for (int i=0;i<3;i++) p.arms[i]=box(p.badge,17+i*8,22,4,14,violet,2);
    p.bell=box(p.badge,12,6,30,21,violet,11);
    box(p.bell,6,10,4,5,0x171B36,2); box(p.bell,20,10,4,5,0x171B36,2);
    box(p.bell,8,4,8,2,ink,1);
    auto* caption=label(p.badge,"MUSE",&lv_font_montserrat_10,ink);
    lv_obj_align(caption,LV_ALIGN_BOTTOM_MID,0,-3);

    p.shade=box(screen,0,0,LV_PCT(100),LV_PCT(100),0x020B19,0);
    lv_obj_set_style_bg_opa(p.shade,LV_OPA_70,0);
    lv_obj_add_flag(p.shade,LV_OBJ_FLAG_HIDDEN);
    lv_obj_add_flag(p.shade,LV_OBJ_FLAG_CLICKABLE);
    auto* card=box(p.shade,0,0,288,276,0x102036,20);
    lv_obj_center(card);
    lv_obj_add_flag(card,LV_OBJ_FLAG_CLICKABLE);
    auto* title=label(card,"MUSE 0.2.1",&lv_font_montserrat_14,0x97B9DA);
    lv_obj_align(title,LV_ALIGN_TOP_LEFT,18,16);
    p.status=label(card,state,&lv_font_montserrat_20,teal);
    lv_obj_align(p.status,LV_ALIGN_TOP_LEFT,18,37);
    p.hint=label(card,"",&lv_font_montserrat_14,0xABC5DA);
    lv_obj_align(p.hint,LV_ALIGN_TOP_MID,0,70);
    p.rateButton=key(card,128,11,86,"16 kHz",[](lv_event_t*){MuseSound::toggleRate();});
    key(card,222,11,52,"X",[](lv_event_t* e){
        auto* b=(lv_obj_t*)lv_event_get_target(e);
        lv_obj_add_flag(lv_obj_get_parent(lv_obj_get_parent(b)),LV_OBJ_FLAG_HIDDEN);
    });
    key(card,14,98,62,"-",[](lv_event_t*){MuseSound::adjust(-1);});
    key(card,212,98,62,"+",[](lv_event_t*){MuseSound::adjust(1);});
    p.level=label(card,"",&lv_font_montserrat_18,ink);
    lv_obj_align(p.level,LV_ALIGN_TOP_MID,0,110);
    p.mute=key(card,14,155,124,"Mute",[](lv_event_t*){MuseSound::toggleMute();});
    p.alerts=key(card,150,155,124,"Alerts",[](lv_event_t*){
        MuseSound::alerts=!MuseSound::alerts; MuseSound::changed();
    });
    key(card,14,212,124,"Test OK",[](lv_event_t*){MuseSound::play(Cue::TestOk);},0x15575B);
    key(card,150,212,124,"Test error",[](lv_event_t*){MuseSound::play(Cue::TestError);},0x613149);
    lv_obj_add_event_cb(p.badge,[](lv_event_t* e){
        auto& panel=*(Panel*)lv_event_get_user_data(e);
        lv_obj_clear_flag(panel.shade,LV_OBJ_FLAG_HIDDEN);
        paint(panel);
    },LV_EVENT_SHORT_CLICKED,&p);
    lv_obj_add_event_cb(p.badge,[](lv_event_t*){MuseSound::toggleMute();},LV_EVENT_LONG_PRESSED,nullptr);
    paint(p);
}

static void tick(bool connected,bool splash,bool aquarium) {
    MuseSound::persist();
    const uint32_t now=millis();
    if (now-lastUi < 110) return;
    lastUi=now;
    char next[sizeof(state)]="Offline";
    bool busy=false,awake=false;
    lockState();
    awake=g_state.hostDisplayOn;
    if (connected) for (int i=0;i<g_state.sessionCount;++i) {
        const auto& s=g_state.sessions[i];
        if (!s.alive || strcmp(s.agentType,"muse") || strcmp(s.id,"observed:muse:main")) continue;
        if (!strncmp(s.projectName,"Muse ",5)) {
            snprintf(next,sizeof(next),"%.23s",s.projectName+5);
            busy=!strcmp(s.state,"processing");
        }
        break;
    }
    unlockState();
    bool transition=strcmp(state,next)!=0;
    bool wasLive=!is("Offline");
    bool wasReplied=is("Replied");
    bool wasWorking=working;
    working=busy;
    snprintf(state,sizeof(state),"%s",next);
    // Do not ring for a stale terminal snapshot on initial connection or a heartbeat.
    if (transition && wasLive && awake && MuseSound::alerts) {
        if (is("Failed")) MuseSound::play(Cue::Failure);
        if ((is("Done") && !wasReplied) || (is("Replied") && wasWorking)) MuseSound::play(Cue::Success);
    }
    if (splash) paint(startup);
    if (aquarium) paint(home);
}
}

