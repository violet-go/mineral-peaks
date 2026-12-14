SHELL := /bin/bash
BLENDER ?= /Applications/Blender.app/Contents/MacOS/Blender
RUN := uv run --no-project
HOME_SET := $(CURDIR)
PEAKS := $(abspath $(CURDIR)/..)
OUT := $(HOME_SET)/renders
NEG := $(RUN) film/negative.py
FILM := shanhe-flight-180s-3760x1600-24p
PASSAGE := shanhe-cascade-70-106s-3760x1600-24p
WATER := $(OUT)/water
DATA := $(WATER)/inlet/cache/data

.PHONY: help inputs stage sound inlet water board passage film copies
help:
	@printf '%s\n' 'stage       build the folded sets, headwater and cameras' 'inlet       bake a fresh FLIP inlet in an empty cache' 'water       reconstruct the free surface and the airborne motion' 'sound       render the stereo edit and its separate stems' 'board       expose and assemble a camera edit' 'passage     master the ascent and cloud reveal' 'film        expose unfinished rolls and assemble the master' 'copies      derive the H.264 screening copy'

stage:
	$(RUN) film/prepare.py
	$(RUN) film/valley.py
	"$(BLENDER)" --background --disable-autoexec "$(PEAKS)/build/valley.blend" --python-exit-code 1 --python film/crest.py -- "$(PEAKS)/src" "$(OUT)/scenes/crest" "$(OUT)/cache/build/path.bin"
	"$(BLENDER)" --background --factory-startup --disable-autoexec --python-exit-code 1 --python film/grove.py
	$(RUN) film/project.py
	"$(BLENDER)" --background --disable-autoexec "$(OUT)/scenes/crest/valley.blend" --python-exit-code 1 --python film/riverbed.py -- "$(WATER)/bed.f32"
	$(RUN) film/reach.py
	"$(BLENDER)" --background --disable-autoexec "$(OUT)/scenes/crest/valley.blend" --python-exit-code 1 --python film/scarp.py -- "$(PEAKS)/src" "$(WATER)/scarp" "$(WATER)/path.bin"
	$(RUN) film/cataract.py

inlet:
	"$(BLENDER)" --background --factory-startup --disable-autoexec -t 10 --python-exit-code 1 --python film/sill.py -- "$(WATER)/inlet" 180 1344

water:
	$(RUN) film/spillway.py "$(DATA)" "$(WATER)/section" 62 1310
	$(RUN) film/skin.py "$(DATA)" "$(WATER)/surface" 1200 966
	xcrun clang++ -std=c++20 -O3 -Wall -Wextra film/current.cpp -o "$(OUT)/cache/current"
	"$(OUT)/cache/current" "$(WATER)/scarp/bed.f32" "$(WATER)/section" "$(WATER)/paths.new" 62 1310 864
	mv "$(WATER)/paths.new" "$(WATER)/paths.bin"

sound:
	$(RUN) film/sound.py

board:
	$(NEG) board
	$(NEG) board --join shanhe-cascade-180s-1128x480-24p

passage:
	$(NEG) master ascent clouds
	$(NEG) master ascent clouds --join $(PASSAGE)

film:
	$(NEG) master
	$(NEG) master --join $(FILM)

copies:
	$(RUN) film/copies.py screen "$(OUT)/master/$(FILM).mp4"
