#pragma once
// JC3248W535. All I2S work runs on one dedicated worker, never on LVGL.
#include <Arduino.h>
#include <Preferences.h>
#include <atomic>
#include <math.h>
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "muse_clip.h"

namespace MuseSound {
enum class Cue : uint8_t { Success, Failure, Tick, Cancel, TestOk, TestError };
enum class Stage : uint8_t { Idle, Queued, Init, Playing, Sent, Error, NoWorker };
struct Request { Cue cue; uint32_t rate; };
static QueueHandle_t queue = nullptr;
static std::atomic<uint8_t> volume{2};
static std::atomic<bool> muted{false};
static bool alerts=true, highRate=false, dirty=false;
static uint32_t changedAt=0;
static std::atomic<Stage> stage{Stage::Idle};
static std::atomic<int> lastError{0};
static std::atomic<uint8_t> edges{0};
static std::atomic<uint32_t> frames{0};
static constexpr gpio_num_t bclk=GPIO_NUM_42, ws=GPIO_NUM_2, dout=GPIO_NUM_41;
static i2s_chan_handle_t tx=nullptr;
static uint32_t rate=0;
static bool canProbe=false;

static void changed() { changedAt=millis(); dirty=true; }
static void persist() {
    if (!dirty || millis()-changedAt<900) return;
    Preferences p;
    if (p.begin("muse35",false)) {
        uint8_t bits=volume.load() | (muted.load()?16:0) | (alerts?32:0) | (highRate?64:0);
        if (p.putUChar("prefs",bits)==1) dirty=false;
        p.end();
    }
    changedAt=millis();
}

static void releaseTx() {
    if (tx) {
        if (rate) i2s_channel_disable(tx);
        i2s_del_channel(tx);
        tx=nullptr;
    }
    rate=0;
}
static bool fail(esp_err_t err) {
    lastError.store(err);
    stage.store(Stage::Error);
    Serial.printf("[MuseAudio] I2S error %s (0x%x)\n",esp_err_to_name(err),(unsigned)err);
    releaseTx();
    return false;
}
static bool openTx(uint32_t requested) {
    if (tx && rate==requested) return true;
    releaseTx();
    stage.store(Stage::Init);
    i2s_chan_config_t chan=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
    chan.auto_clear=true;
    chan.dma_desc_num=6;
    chan.dma_frame_num=128;
    esp_err_t err=i2s_new_channel(&chan,&tx,nullptr);
    if (err!=ESP_OK) return fail(err);
    i2s_std_config_t cfg={};
    i2s_std_clk_config_t clk=I2S_STD_CLK_DEFAULT_CONFIG(requested);
    i2s_std_slot_config_t slot=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_STEREO);
    // 64 BCLK periods per stereo frame, 16 data bits per channel.
    slot.slot_bit_width=I2S_SLOT_BIT_WIDTH_32BIT;
    slot.ws_width=32;
    cfg.clk_cfg=clk;
    cfg.slot_cfg=slot;
    cfg.gpio_cfg.mclk=I2S_GPIO_UNUSED;
    cfg.gpio_cfg.bclk=bclk;
    cfg.gpio_cfg.ws=ws;
    cfg.gpio_cfg.dout=dout;
    cfg.gpio_cfg.din=I2S_GPIO_UNUSED;
    err=i2s_channel_init_std_mode(tx,&cfg);
    if (err!=ESP_OK) return fail(err);
    err=i2s_channel_enable(tx);
    if (err!=ESP_OK) return fail(err);
    rate=requested;
    // Enable input sensing on the same output pads, without reassigning I2S.
    canProbe=gpio_input_enable(bclk)==ESP_OK && gpio_input_enable(ws)==ESP_OK &&
             gpio_input_enable(dout)==ESP_OK;
    return true;
}

// A sampled transition is evidence of pin activity, not proof of audible sound.
static void probe() {
    if (!canProbe || edges.load()==7) return;
    uint8_t high=0, low=0;
    const uint32_t start=micros();
    do {
        uint8_t pins=(gpio_get_level(bclk)<<2)|(gpio_get_level(ws)<<1)|gpio_get_level(dout);
        high|=pins;
        low|=(~pins)&7;
        if ((high & low)==7) break;
    } while ((uint32_t)(micros()-start)<400);
    edges.fetch_or(high & low);
}

static bool sendSamples(const int16_t* data,size_t count) {
    const size_t bytes=count*2*sizeof(int16_t);
    size_t written=0;
    esp_err_t err=i2s_channel_write(tx,data,bytes,&written,300);
    if (err!=ESP_OK || written!=bytes) return fail(err==ESP_OK?ESP_ERR_INVALID_SIZE:err);
    return true;
}

static bool note(float hz,unsigned ms,bool custom=false) {
    int16_t samples[128*2];
    const size_t repeat=rate/16000;
    const size_t total=custom?museClipCount*repeat:ms*rate/1000;
    for (size_t i=0;i<total;) {
        if (muted.load() || uxQueueMessagesWaiting(queue)) return false;
        size_t count=total-i;
        if (count>128) count=128;
        const float gain=0.025f*volume.load();
        for (size_t j=0;j<count;++j) {
            size_t n=i+j;
            float ramp=fminf(1.f,fminf(n/(80.f*repeat),(total-n)/(240.f*repeat)));
            float s=custom?(float)museClip[n/repeat]:
                    (hz==0?0.f:30000.f*sinf(6.28318531f*hz*n/rate));
            samples[j*2]=samples[j*2+1]=(int16_t)(s*gain*ramp);
        }
        if (!sendSamples(samples,count)) return false;
        if (custom || hz>0) {
            frames.fetch_add(count);
            if (i>=rate/16 && i<rate/8) probe();
        }
        i+=count;
    }
    return true;
}
static bool sound(Cue cue) {
    if (cue==Cue::TestOk)
        return note(660,380) && note(0,100) && note(990,550);
    if (cue==Cue::TestError)
        return note(880,380) && note(0,100) && note(440,550);
    if (cue==Cue::Success && museClipCount) return note(0,0,true);
    if (cue==Cue::Success) return note(659.25f,120) && note(0,32) && note(987.77f,220);
    if (cue==Cue::Failure) return note(550,160) && note(0,42) && note(330,250);
    return note(880,88);
}

static void worker(void*) {
    Request request;
    for (;;) {
        if (xQueueReceive(queue,&request,portMAX_DELAY)!=pdTRUE) continue;
        if (muted.load() || request.cue==Cue::Cancel) {stage.store(Stage::Idle); continue;}
        frames.store(0); edges.store(0);
        const bool warmup=!tx || rate!=request.rate;
        if (!openTx(request.rate)) continue;
        const bool test=request.cue==Cue::TestOk || request.cue==Cue::TestError;
        if ((warmup || test) && !note(0,180)) continue;
        stage.store(Stage::Playing);
        if (!sound(request.cue)) continue;
        if (!note(0,80)) continue;
        stage.store(Stage::Sent);
        if (test) Serial.printf("[MuseAudio] rate=%lu frames=%lu edges=%u probe=%u\n",
            (unsigned long)rate,(unsigned long)frames.load(),(unsigned)edges.load(),(unsigned)canProbe);
    }
}

static void begin() {
    if (queue || stage.load()==Stage::NoWorker) return;
    Preferences p;
    if (p.begin("muse35",true)) {
        uint8_t v=p.getUChar("prefs",34);
        p.end();
        if ((v&15)>=1 && (v&15)<=10) volume.store(v&15);
        muted.store((v&16)!=0); alerts=(v&32)!=0; highRate=(v&64)!=0;
    }
    queue=xQueueCreate(1,sizeof(Request));
    if (!queue || xTaskCreate(worker,"museAudio",6144,nullptr,2,nullptr)!=pdPASS) {
        if (queue) vQueueDelete(queue);
        queue=nullptr; stage.store(Stage::NoWorker);
    }
}
static void play(Cue cue) {
    if (!queue || (muted.load() && cue!=Cue::Cancel)) return;
    Request request={cue,highRate?48000u:16000u};
    stage.store(Stage::Queued);
    xQueueOverwrite(queue,&request);
}
static void toggleMute() {
    muted.store(!muted.load()); changed();
    play(muted.load()?Cue::Cancel:Cue::Tick);
}
static void adjust(int step) {
    int next=(int)volume.load()+step;
    volume.store((uint8_t)(next<1?1:next>10?10:next));
    changed(); play(Cue::Tick);
}
static void toggleRate() {
    highRate=!highRate;
    changed(); play(Cue::Cancel);
}
static void describe(char* buf,size_t size) {
    if (muted.load()) {snprintf(buf,size,"Muted - tap Unmute");return;}
    switch (stage.load()) {
        case Stage::NoWorker: snprintf(buf,size,"Audio task failed"); break;
        case Stage::Queued: snprintf(buf,size,"Audio queued"); break;
        case Stage::Init: snprintf(buf,size,"Starting I2S"); break;
        case Stage::Playing: snprintf(buf,size,"Sending %lu frames",(unsigned long)frames.load()); break;
        case Stage::Sent: {
            uint8_t m=edges.load();
            snprintf(buf,size,"TX %lu   B%d W%d D%d",(unsigned long)frames.load(),
                (m>>2)&1,(m>>1)&1,m&1);
            break;
        }
        case Stage::Error: snprintf(buf,size,"I2S error 0x%X",(unsigned)lastError.load()); break;
        default: snprintf(buf,size,"Test speaker below");
    }
}
}

