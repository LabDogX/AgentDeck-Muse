"""Compile the firmware's actual PCM renderer with a capturing I2S sink."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

PRELUDE = r"""
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cmath>
#include <cstdint>
#include <atomic>
#include <vector>
enum class Cue : uint8_t { Success, Failure, Tick, Cancel, TestOk, TestError };
std::vector<int16_t> output;
std::atomic<bool> muted{false};
std::atomic<uint8_t> volume{5};
std::atomic<uint32_t> frames{0};
uint32_t rate=16000;
constexpr unsigned museClipCount=0;
int16_t museClip[]={0};
int queue=0;
int uxQueueMessagesWaiting(int q){return q;}
void probe() {}
bool sendSamples(const int16_t* data, size_t count) {
    output.insert(output.end(),data,data+2*count);
    return true;
}
"""

CHECK = r"""
void check(uint32_t hz,Cue cue,int freqA,int freqB) {
    rate=hz; frames=0; output.clear();
    assert(sound(cue));
    assert(output.size()==2*hz*103/100);
    assert(frames==hz*93/100);
    for(size_t i=0;i<output.size();i+=2) assert(output[i]==output[i+1]);
    auto countCycles=[](size_t start,size_t end) {
        int n=0;
        for(size_t i=start+1;i<end;++i)
            n+=output[2*i-2]<=0 && output[2*i]>0;
        return n;
    };
    int peak=*std::max_element(output.begin(),output.end());
    assert(peak>=3700 && peak<=3750);
    assert(std::abs(countCycles(0,hz*38/100)-freqA*0.38)<2);
    assert(std::abs(countCycles(hz*48/100,hz*103/100)-freqB*0.55)<2);
    for(size_t i=hz*38/100;i<hz*48/100;++i) assert(output[2*i]==0);
    printf("%u Hz: %d -> %d Hz, %u tone frames, peak %d\n", hz, freqA, freqB, frames.load(),peak);
}
int main() {
    for(uint32_t hz : {16000u,48000u}) {
        check(hz,Cue::TestOk,660,990);
        check(hz,Cue::TestError,880,440);
    }
    output.clear(); muted=true;
    assert(!sound(Cue::TestOk) && output.empty());
    muted=false; queue=1;
    assert(!sound(Cue::TestError) && output.empty());
}
"""


DRIVER = r"""#include <initializer_list>

// Simulate resource exhaustion at the IDF API boundary. No hardware timing claims.
#include <cassert>
#include <cstdint>
#include <atomic>
#include <cstring>
#include <cstdio>
using esp_err_t=int;
using i2s_chan_handle_t=void*;
#define IRAM_ATTR
struct i2s_event_data_t {};
struct i2s_event_callbacks_t { bool (*on_send_q_ovf)(void*,i2s_event_data_t*,void*); };
i2s_event_callbacks_t registered;
int i2s_channel_register_event_callback(void*,const i2s_event_callbacks_t* cb,void*) {
    registered=*cb;
    return 0;
}
constexpr int ESP_OK=0, ESP_ERR_NO_MEM=0x101;
constexpr int MALLOC_CAP_DMA=1, MALLOC_CAP_INTERNAL=2, MALLOC_CAP_8BIT=4;
constexpr int I2S_SLOT_BIT_WIDTH_32BIT=32,I2S_GPIO_UNUSED=-1;
constexpr int bclk=42,ws=2,dout=41;
struct i2s_chan_config_t {bool auto_clear; int dma_desc_num,dma_frame_num;};
struct i2s_std_clk_config_t {uint32_t hz;};
struct i2s_std_slot_config_t {int slot_bit_width,ws_width;};
struct i2s_std_config_t {
    i2s_std_clk_config_t clk_cfg;
    i2s_std_slot_config_t slot_cfg;
    struct {int mclk,bclk,ws,dout,din;} gpio_cfg;
};
#define I2S_CHANNEL_DEFAULT_CONFIG(...) {}
#define I2S_STD_CLK_DEFAULT_CONFIG(hz) {hz}
#define I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(...) {}
struct {void printf(const char*,...) {}} Serial;
const char* esp_err_to_name(int) {return "ESP_ERR_NO_MEM";}
unsigned heap_caps_get_largest_free_block(unsigned caps) {assert(caps==7); return 128;}
unsigned heap_caps_get_free_size(unsigned) {return 360;}
int gpio_input_enable(int) {return ESP_OK;}
int allocated=0,freed=0,reconfigs=0;
bool running=false,lowMemory=false;
int ringFrames=0;
enum FailAt {None,New,Init,Start,Clock} inject;
int i2s_new_channel(i2s_chan_config_t* c,void** out,void*) {
    assert(allocated==freed);
    ringFrames=c->dma_desc_num*c->dma_frame_num;
    assert(ringFrames==768 || ringFrames==256);
    if(inject==New) return ESP_ERR_NO_MEM;
    *out=&allocated;
    ++allocated;
    return ESP_OK;
}
int i2s_channel_init_std_mode(void*,i2s_std_config_t*) {
    return inject==Init || (lowMemory && ringFrames>256) ? ESP_ERR_NO_MEM : ESP_OK;
}
int i2s_channel_enable(void*) {
    assert(!running);
    if(inject==Start) return ESP_ERR_NO_MEM;
    running=true;
    return ESP_OK;
}
int i2s_channel_disable(void*) {assert(running); running=false; return ESP_OK;}
int i2s_del_channel(void*) {assert(!running && allocated>freed); ++freed; return ESP_OK;}
int i2s_channel_reconfig_std_clock(void*,i2s_std_clk_config_t* clk) {
    assert(!running && clk->hz==48000);
    ++reconfigs;
    return inject==Clock ? ESP_ERR_NO_MEM : ESP_OK;
}
"""

RECOVERY = r"""
int main() {
    for(auto step : {New,Init,Start,Clock}) {
        inject=step;
        if(step==Clock) assert(openTx(16000));
        assert(!openTx(step==Clock ? 48000 : 16000));
        const char* label[]={"","New","Init","Start","Clock"};
        assert(stage.load()==Stage::Error && lastError.load()==0x101);
        assert(!strcmp(label[step],lastStep.load()) && largestDma.load()==128);
        assert(!tx && !running && !enabled && !rate && allocated==freed);
        inject=None;
        assert(prepareTx(16000) && !running);
        assert(ringFrames==768 && !compact.load());
        int before=allocated, changes=reconfigs;
        assert(openTx(16000) && running);
        assert(openTx(48000) && running && rate==48000);
        assert(openTx(48000) && reconfigs==changes+1 && allocated==before);
        auto start=overflows.load();
        assert(!registered.on_send_q_ovf(tx,nullptr,nullptr));
        assert(overflows.load()-start==1);
        releaseTx();
        assert(freed==allocated && !running);
        printf("%s 0x101 cleanup, retry and clock reuse OK\n",label[step]);
    }
    lowMemory=true;
    assert(openTx(48000) && running && compact.load() && ringFrames==256);
    releaseTx();
    assert(allocated==freed && !running);
    printf("48 kHz compact DMA fallback OK\n");
}
"""


class AudioTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "needs g++")
    def test_waveforms(self):
        src = (ROOT/"firmware/muse_sound.h").read_text(encoding="utf-8")
        render = src[src.index("static bool note("):src.index("static void worker(")]
        self.run_cpp(PRELUDE+render+CHECK)

    @unittest.skipUnless(shutil.which("g++"), "needs g++")
    def test_i2s_recovery(self):
        src = (ROOT/"firmware/muse_sound.h").read_text(encoding="utf-8")
        enums = src[src.index("enum class Stage"):src.index("struct Request")]
        diag = src[src.index("static std::atomic<Stage>"):src.index("static constexpr gpio_num_t")]
        state = src[src.index("static i2s_chan_handle_t"):src.index("static void changed(")]
        driver = src[src.index("static void releaseTx("):src.index("static void probe(")]
        self.run_cpp(DRIVER+enums+diag+state+driver+RECOVERY)

    def run_cpp(self, code):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"pcm.cpp"
            path.write_text(code, encoding="utf-8")
            exe = Path(tmp)/"pcm-test"
            subprocess.run(["g++","-std=c++17","-O2",str(path),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)


if __name__ == "__main__":
    unittest.main()
