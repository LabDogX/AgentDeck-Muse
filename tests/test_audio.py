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


class AudioTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "needs g++")
    def test_waveforms(self):
        src = (ROOT/"firmware/muse_sound.h").read_text(encoding="utf-8")
        render = src[src.index("static bool note("):src.index("static void worker(")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"pcm.cpp"
            path.write_text(PRELUDE+render+CHECK, encoding="utf-8")
            exe = Path(tmp)/"pcm-test"
            subprocess.run(["g++","-std=c++17","-O2",str(path),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)


if __name__ == "__main__":
    unittest.main()
