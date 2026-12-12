// Supply Blender with the very same lenses and poses sampled by the Metal renderer.
#include "shot.hpp"
#include <cstdio>

int main() {
    for (int frame = 0; frame < 903; ++frame) {
        Frame f = camera((frame+.5)/24., 3760, 1600, 0, 0, 1, 0);
        for (float4 row : {f.eyeTime, f.rightF, f.forwardH, f.upExposure}) {
            for (int j = 0; j < 4; ++j) std::printf("%.9g\t", row[j]);
        }
        std::puts("");
    }
    return std::ferror(stdout) ? 1 : 0;
}
