#pragma once
// JC3248W535 only. One writer owns I2S. No audio data is accepted from the network.
#include <ESP_I2S.h>
#include <Preferences.h>
#include <atomic>
#include <math.h>
#include "muse_clip.h"

namespace MuseSound {
enum class Cue : uint8_t { Success, Failure, Tick, Cancel };
static QueueHandle_t queue = nullptr;
static std::atomic<uint8_t> volume{2};
static std::atomic<bool> muted{false}, fault{false};
static bool alerts = true;
static uint32_t changedAt = 0;
static bool dirty = false;
static I2SClass speaker;
static constexpr uint32_t rate = 16000;

static void changed() { changedAt = millis(); dirty = true; }

static void persist() {
    if (!dirty || millis() - changedAt < 900) return;
    Preferences p;
    if (p.begin("muse35", false)) {
        p.putUChar("prefs", (uint8_t)(volume.load() | (muted.load()?16:0) | (alerts?32:0)));
        p.end();
    }
    dirty = false;
}

static bool note(float hz, unsigned ms, bool custom=false) {
    const size_t total = custom ? museClipCount : ms * 16u;
    int16_t samples[128*2];
    for (size_t i=0; i<total;) {
        if (muted.load() || uxQueueMessagesWaiting(queue)) return false;
        size_t count = total - i;
        if (count > 128) count=128;
        const float gain = 0.022f * volume.load();
        for (size_t j=0; j<count; j++) {
            const size_t n=i+j;
            const float ramp = fminf(1.f, fminf(n/80.f, (total-n)/240.f));
            float s = custom ? (float)museClip[n] :
                      (hz == 0 ? 0.f : 30000.f * sinf(6.28318531f*hz*n/rate));
            samples[2*j] = samples[2*j+1] = (int16_t)(s*gain*ramp);
        }
        const size_t bytes=count*4;
        if (speaker.write((uint8_t*)samples,bytes) != bytes) {
            fault.store(true);
            return false;
        }
        i+=count;
    }
    return true;
}

static void worker(void*) {
    bool ready=false;
    Cue cue;
    for (;;) {
        if (xQueueReceive(queue,&cue,portMAX_DELAY)!=pdTRUE || muted.load() || cue==Cue::Cancel) continue;
        if (!ready) {
            // BCLK 42, WS 2, amplifier DIN 41. Mirror both slots for mono amps.
            speaker.setPins(42,2,41,-1,-1);
            ready=speaker.begin(I2S_MODE_STD,rate,I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_STEREO);
            fault.store(!ready);
            if (!ready) continue;
            if (!note(0,35)) continue;
        }
        fault.store(false);
        if (cue==Cue::Success && museClipCount) note(0,0,true);
        else if (cue==Cue::Success) {
            if (note(659.25f,94) && note(0,28)) note(987.77f,168);
        } else if (cue==Cue::Failure) {
            if (note(392,148) && note(0,42)) note(261.63f,208);
        } else note(880,48);
        // Leave silence in the DMA buffers after a cue, even on cancellation.
        uint8_t silence[512]={};
        for (int i=0;i<16 && !uxQueueMessagesWaiting(queue);++i)
            if (speaker.write(silence,sizeof(silence))!=sizeof(silence)) { fault.store(true); break; }
    }
}

static void begin() {
    if (queue || fault.load()) return;
    Preferences p;
    if (p.begin("muse35",true)) {
        uint8_t v=p.getUChar("prefs",34);
        p.end();
        if ((v & 15)>=1 && (v & 15)<=10) volume.store(v & 15);
        muted.store((v & 16)!=0);
        alerts=(v & 32)!=0;
    }
    queue=xQueueCreate(1,sizeof(Cue));
    if (!queue || xTaskCreate(worker,"museAudio",4096,nullptr,2,nullptr)!=pdPASS) {
        if (queue) vQueueDelete(queue);
        queue=nullptr;
        fault.store(true);
    }
}

static void play(Cue cue) {
    if (queue && (!muted.load() || cue==Cue::Cancel)) xQueueOverwrite(queue,&cue);
}
static void toggleMute() {
    muted.store(!muted.load());
    changed();
    play(muted.load()?Cue::Cancel:Cue::Tick);
}
static void adjust(int step) {
    int next=(int)volume.load()+step;
    volume.store((uint8_t)(next<1?1:next>10?10:next));
    changed();
    play(Cue::Tick);
}
}

