# world_assets (agent: assets), 2026-12-22. Godot was never started. About 122 MB new (hdri 41, ground 55, trim 23)
## Delivered
- HDRI `next/game/assets/world/hdri/<theme>.hdr` + `<theme>.json` for 10 themes. `plains.hdr` = the old belfast file, renamed (one copy; .import renamed, same uid).
  **world.gd line 92 still loads `hdri/belfast_sunset_puresky_2k.hdr`: the lead must change it to `hdri/<sky>.hdr`.**
  | theme | Poly Haven source | note |
  |---|---|---|
  | plains | belfast_sunset_puresky | sunset glow at horizon |
  | fortress | citrus_orchard_puresky | broken thin cloud, sun hidden (el 25); tinted warm |
  | river_night | kloppenheim_02_puresky | moon (el 17) + stars |
  | forest_fire | scythian_tombs_puresky | graded to orange smoke in numpy |
  | mountain | kloofendal_38d_partly_cloudy_puresky | cold blue, scattered clouds |
  | snow | snow_field_2_puresky | bright overcast, no sun |
  | castle_town | kloofendal_48d_partly_cloudy_puresky | blue noon, cumulus |
  | marsh | overcast_soil_puresky | heavy dark grey cloud, no sun |
  | canyon | qwantani_late_afternoon_puresky | graded to dusty warm haze |
  | autumn_plateau | table_mountain_1_puresky | golden low sun, big clouds |
- json keys: sun_dir (HDRI frame, u = atan2(x,-z)/2pi+0.5), sun_color (max channel 1), sun_irradiance (integral L*cos, cone half angle 20 deg), ambient_color, has_sun, plus ambient_luminance, sun_peak_radiance, sun_elev_deg, sun_azim_deg.
  All pureskies have the sun at azimuth ~144 deg in their frame (rotate the sky to match themes.json). Night HDRI is NOT darker in absolute units (ambient_luminance 0.14 vs 0.2-1.4 by day): lower bg_energy/ambient for river_night. Sun elevations are baked: see sun_elev_deg.
- Ground layers `tex/ground_<id>_a.png/_n.png` for grass gravel rock snow loess cobble needles ash sand marsh. **All 1024 px, not 2048**: a 2k pair is 25 MB (10 layers = 250 MB, target was 120). `bake/pack_tex.py` (extended, recolour via "grade"/"remap") makes 2k again by changing one number per layer in SETS.
- Trims `trim/<id>_d/_n/_m.jpg`, 27 ids, 1024 px, seamless, 1 UV = 1 m (sources cropped to 1 m, edge matched; thatch, rope tiled). Grain of wood and bamboo runs along V, hull planks along U. bronze, gold, soot, rammed-earth lifts, sail battens are procedural.
- `scripts/world/world_trims.gd` (WorldTrims.material / ids), lantern_paper and ember emissive. `tools/world/make_import.py` + 117 .import files written. Sources appended to `next/game/assets/CREDITS.md`; SOURCES.md updated.
- Tools: tools/world/{fetch_world,hdri_tools,pack_hdri,pack_trims,make_import}.py, next/game/assets/world/bake/pack_tex.py. Previews: docs/reports/world_assets_previews/{hdri,ground_a,ground_b,trims}.jpg
## Verified by tool
- HDRIs decoded with numpy, tonemapped, sun position drawn on the picture and checked by eye (hdri.jpg); plains.hdr is byte equal to the source (cmp); graded HDRIs were re-read from disk and analysed.
- Ground and trims: viewed as 2x2 tiles with normal/height/rough/AO and lit previews; wrap seam metric printed (1.0 = like a normal neighbour; roof_tile 0.7, wall_rammed 1.4, stone 1.5, cobble 1.6 have straight joints, no visible seam in the 2x2 views). Normal sign convention checked against a real normal map (corr +0.9).
- make_import.py template reproduces 5 existing .import files byte for byte; all 117 new .import files have the right source_file and md5 path, uids unique, first char a-c (63 bit safe).
- WorldTrims property and constant names checked against the 4.8 class reference (tools/check/gdapi.py); every trim id has d, n, m files.
## Only read
- world_trims.gd was read, not parsed: tools/check/gdcheck.py does not exist yet. ORMMaterial3D needs `ao_enabled` to use the R channel: set. Unknown id returns grey StandardMaterial3D.
## Not verified
- Anything inside the engine: that the new .import files are accepted and the textures import, how the materials look in light, that Godot reads the 3 re-written (graded) .hdr files (header and RLE are the standard Radiance form).
- Real tile size of ambientCG ground sets (no size given; estimates in SOURCES.md). Verdigris on bronze may look strong in sun.
