
## World assets agent, 2026-12-22 (Poly Haven and ambientCG, all CC0 1.0, no account, files in assets-src/world_dl, scripts tools/world/fetch_world.py)

### HDRIs, Poly Haven https://polyhaven.com/a/<id>, 2k .hdr  ->  next/game/assets/world/hdri/<theme>.hdr
- plains.hdr = belfast_sunset_puresky (Greg Zaal, Dimitrios Savva, Jarod Guest)
- fortress.hdr = citrus_orchard_puresky (Dimitrios Savva, Jarod Guest); tinted warm in numpy (pack_hdri.py)
- river_night.hdr = kloppenheim_02_puresky (Greg Zaal, Jarod Guest)
- forest_fire.hdr = scythian_tombs_puresky (Jarod Guest, Sergej Majboroda); tinted orange smoke in numpy (pack_hdri.py)
- mountain.hdr = kloofendal_38d_partly_cloudy_puresky (Greg Zaal, Jarod Guest)
- snow.hdr = snow_field_2_puresky (Jarod Guest, Sergej Majboroda)
- castle_town.hdr = kloofendal_48d_partly_cloudy_puresky (Greg Zaal, Jarod Guest)
- marsh.hdr = overcast_soil_puresky (Jarod Guest, Sergej Majboroda)
- canyon.hdr = qwantani_late_afternoon_puresky (Greg Zaal, Jarod Guest); tinted warm dust in numpy (pack_hdri.py)
- autumn_plateau.hdr = table_mountain_1_puresky (Greg Zaal, Jarod Guest)

### Ground layers -> next/game/assets/world/tex/ground_<id>_a.png and _n.png (packed by next/game/assets/world/bake/pack_tex.py)
- grass = ambientCG Grass004  https://ambientcg.com/a/Grass004
- gravel = ambientCG Gravel033  https://ambientcg.com/a/Gravel033
- loess = ambientCG Ground087 (hue and saturation changed)  https://ambientcg.com/a/Ground087
- cobble = ambientCG PavingStones046 (desaturated)  https://ambientcg.com/a/PavingStones046
- snow = ambientCG Snow004  https://ambientcg.com/a/Snow004
- rock = Poly Haven gray_rocks (Dimitrios Savva); desaturated  https://polyhaven.com/a/gray_rocks
- needles = Poly Haven forest_leaves_04 (Rob Tuytel)  https://polyhaven.com/a/forest_leaves_04
- ash = Poly Haven burned_ground_01 (Rob Tuytel); darkened to charcoal  https://polyhaven.com/a/burned_ground_01
- sand = Poly Haven dense_sand (Dimitrios Savva)  https://polyhaven.com/a/dense_sand
- marsh = Poly Haven mud_forest (eye-candy.xyz); roughness lowered for wet mud  https://polyhaven.com/a/mud_forest

### Trims -> next/game/assets/world/trim/<id>_d.jpg _n.jpg _m.jpg (built by tools/world/pack_trims.py: cropped to 1 m, made seamless, recoloured; bronze, gold and the soot, strata and batten layers are made with numpy)
- roof_tile, roof_tile_dark = Poly Haven roof_tiles_14 (Rob Tuytel); recoloured grey and charcoal  https://polyhaven.com/a/roof_tiles_14
- wall_rammed = ambientCG Ground087; rotated, recoloured, procedural rammed-earth lifts added  https://ambientcg.com/a/Ground087
- wall_brick = ambientCG Bricks061; recoloured blue grey  https://ambientcg.com/a/Bricks061
- wall_plaster = ambientCG Plaster003; tinted, procedural soot streaks  https://ambientcg.com/a/Plaster003
- stone = Poly Haven stone_brick_wall_001 (Dimitrios Savva, Rico Cilliers); desaturated grey  https://polyhaven.com/a/stone_brick_wall_001
- stone_dark = Poly Haven rock_wall_08 (Amal Kumar); recoloured  https://polyhaven.com/a/rock_wall_08
- stone_paving = ambientCG PavingStones133; desaturated grey  https://ambientcg.com/a/PavingStones133
- wood_dark = ambientCG Planks023B; rotated, recoloured  https://ambientcg.com/a/Planks023B
- wood_red = ambientCG PaintedWood003; recoloured to red lacquer, grain added  https://ambientcg.com/a/PaintedWood003
- wood_plank = Poly Haven old_planks_02 (Rob Tuytel); recoloured  https://polyhaven.com/a/old_planks_02
- wood_bark = Poly Haven pine_bark (Dimitrios Savva); recoloured  https://polyhaven.com/a/pine_bark
- wood_weathered = Poly Haven wood_planks_grey (Rob Tuytel); recoloured  https://polyhaven.com/a/wood_planks_grey
- cloth_canvas, sail = ambientCG Fabric044; tinted; sail has procedural bamboo battens  https://ambientcg.com/a/Fabric044
- cloth_red, cloth_blue, cloth_black = ambientCG Fabric062; colourised  https://ambientcg.com/a/Fabric062
- iron = ambientCG Metal047B (copy in assets-src/scout/ambientcg); recoloured dark  https://ambientcg.com/a/Metal047B
- rope = ambientCG Rope001 (copy in assets-src/scout/ambientcg); tiled 8x8, recoloured  https://ambientcg.com/a/Rope001
- thatch = Poly Haven thatch_roof_angled (Rob Tuytel, Dimitrios Savva); gradient mapped to straw  https://polyhaven.com/a/thatch_roof_angled
- charred = ambientCG Bark001; gradient mapped to charcoal  https://ambientcg.com/a/Bark001
- leather = ambientCG Leather014 (copy in assets-src/scout/ambientcg); recoloured  https://ambientcg.com/a/Leather014
- hull = Poly Haven dark_planks (Rob Tuytel); recoloured  https://polyhaven.com/a/dark_planks
- bamboo = Poly Haven bamboo_wall (Amal Kumar); recoloured  https://polyhaven.com/a/bamboo_wall
- bronze, gold = made by tools/world/pack_trims.py with numpy noise (original, no third-party content)


## Audio
- Music (assets/audio/music/*.ogg): original compositions by the project (tools/audio/tracks_src), rendered with FluidSynth 2.6 and the soundfont MuseScore_General.sf3 (MuseScore General, S. Christian Collins, MIT license; the rendered audio may be used freely), then mixed and mastered by tools/audio (own code; numpy, scipy, pedalboard, pyloudnorm, mido, soundfile). No melody was taken from another work.
- Sound effects (assets/audio/sfx/*.wav): synthesized by tools/audio/rec_*.py (own code, no recordings, no third-party samples).

## Sound effects (sound agent, 2026-12-23)
- All sound effects in assets/audio/sfx are synthesized: no recordings, no samples, no third-party audio. They are built by tools/audio/build_sfx.py (numpy, scipy, pedalboard; recipes in tools/audio/rec_*.py) from tools/audio/keys.py. License: original work.
- The folder has a .gdignore file on purpose: Godot does not import the files; scripts/audio/sfx.gd reads the .wav files from disk.

## Motion capture and animation (motion lead, 2026-12-23)
Clips in `data/motions/*.json` are retargeted onto our skeleton by `tools/motion/` (retargeting is our own code). Each clip file names its `src`, `license`, `credit`. Sources:
- Open Motion Project by ACCAD / The Ohio State University, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), data from https://accad.osu.edu/research/motion-lab/system-data . Credit text: "Open Motion Project by ACCAD/The Ohio State University". Changes: retargeted to our 22-bone rig, resampled to 30 fps, sped up or mirrored, root motion and foot contacts recomputed.
- The 100STYLE Dataset by Ian Mason, Sebastian Starke, Taku Komura (2022), CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), https://zenodo.org/records/8127870 . Credit text: "The 100STYLE Dataset - Ian Mason". Changes as above.
- Universal Animation Library and Universal Animation Library 2 (Standard) by Quaternius, CC0 1.0 (https://opengameart.org/content/universal-animation-library , https://opengameart.org/content/universal-animation-library-2). Retargeted as above.

## Warhorse mount asset, 2026-12-24 (original procedural geometry)
- `assets/mounts/warhorse.bin` + `.json`: Original procedural rigged Han Dynasty warhorse generated by `tools/blend/horse_factory.py` using existing CC0 textures in `assets/char/tex/`.
