SHELL := /bin/bash
.DELETE_ON_ERROR:
BLENDER ?= /Applications/Blender.app/Contents/MacOS/Blender
PIGMENT_SRC ?= pigments.png
CXX := xcrun clang++
MSL := xcrun --sdk macosx metal
SOURCES := src/valley.py src/karst.py src/mesh.py src/timber.py src/trees.py
.PHONY: all scene preview hero proof film observe social
export SCORE
all: build/peaks build/peaks.metallib build/valley.bin build/pigments.bin
scene: build/valley.bin

build:
	mkdir -p $@

build/optics.tsv: src/optics.cpp src/shot.hpp src/shared.h | build
	$(CXX) -std=c++20 -O2 $< -o build/optics
	build/optics > $@

build/valley.bin: $(SOURCES) build/optics.tsv | build
	"$(BLENDER)" --background --factory-startup --disable-autoexec --python-exit-code 1 --python src/valley.py

build/quilt: src/quilt.cpp | build
	$(CXX) -O3 -Wall -Wextra -std=c++20 $< -o $@

build/pigments.bin: $(PIGMENT_SRC) build/quilt
	set -o pipefail; ffmpeg -v error -nostdin -i $< -frames:v 1 -f rawvideo -pix_fmt rgb24 - | build/quilt $@.part && mv $@.part $@

build/peaks.air: src/paint.metal src/shared.h | build
	$(MSL) -O3 -std=metal3.2 -c $< -o $@

build/peaks.metallib: build/peaks.air
	xcrun --sdk macosx metallib $< -o $@

build/peaks: src/render.mm src/brush.hpp src/shared.h src/shot.hpp | build
	$(CXX) -O3 -std=c++20 -Wall -Wextra -fobjc-arc -framework Foundation -framework Metal $< -o $@

preview: all
	uv run --no-project src/film.py still --preview --frame 754 --out work/preview.png

hero: all
	uv run --no-project src/film.py hero

proof film: all
	uv run --no-project src/film.py $@ $(if $(strip $(SCORE)),--score "$$SCORE")

observe: scene
	@test -s work/first-light-f0672-0755.mp4 || { echo "Run make proof first." >&2; exit 1; }
	"$(BLENDER)" --background --disable-autoexec build/valley.blend --python-exit-code 1 --python src/observe.py

build/titles: titles/social.mm titles/plate.h | build
	$(CXX) -fobjc-arc -std=c++20 -O3 -ffast-math -framework CoreText -framework CoreGraphics -framework Foundation $< -o $@

social: build/titles
	bash titles/encode.sh
