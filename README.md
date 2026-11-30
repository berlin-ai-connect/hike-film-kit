# GPX Hike Film Kit

Turn a recorded hike into a 1920 × 1080 film with textured 3D terrain, a route that draws as you travel, Blender landmarks and selected photos and clips. The kit runs locally. The sample track and hut are illustrative.

**With an agent:** unzip the folder, open it as your workspace and paste the prompt in [AGENTS.md](AGENTS.md), replacing the bracketed fields. To install it as a reusable skill, copy the whole `hike-film-kit` folder into `~/.codex/skills/` for Codex or `~/.claude/skills/` for Claude Code. Keep your own project and output in a separate writable folder. The full [field guide](references/field-to-film.md) describes organizing media, matching captures to the route, choosing map sources, modeling, editing and checking a delivery.

**See the result:** the [example film](examples/preview.mp4) uses a fictional walking track, a Blender hut and real alpine imagery. [Source record](examples/preview-sources.json) · [Editable Blender hut](examples/landmark.blend) · [GLB model](examples/landmark.glb).

## Try the pipeline

Install Node.js 22.19 or newer, uv, FFmpeg with ffprobe, and Blender. Put the `blender` command on PATH (on macOS, its executable also lives inside Blender.app). Run these commands in the unpacked kit.

```sh
npm ci
blender --background --factory-startup --python-exit-code 1 --python scripts/blender_poi.py -- models
uv run --script scripts/build.py examples/demo.gpx --demo --pois examples/pois.json --duration 12 --title "Illustrative ridge" --out demo-film
npx hyperframes check demo-film --json
npx hyperframes preview demo-film
```

After reviewing the preview, stop the preview server with Ctrl+C in that terminal and render:

```sh
npx hyperframes render demo-film --output demo.mp4 --fps 24 --quality delivery
ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames:format=duration -of json demo.mp4
```

The first dependency install and HyperFrames browser setup use the network. The `--demo` build uses an explicitly synthetic terrain and surface. For the real satellite example, omit `--demo`, set `--dates '2025-06-01T00:00:00Z/2025-09-30T23:59:59Z'`, and choose a fresh output directory. The builder stages its work and leaves an existing project intact.

## Build your hike

Use your GPX, a clear-image search window for the place, and the manifests you need. Relative media and mesh paths resolve from the corresponding manifest's directory. Omit `--highlights`, `--pois` or `--music` when you have none of that input.

```sh
uv run --script scripts/build.py path/to/walk.gpx --out my-film \
  --title "Above the cloud" --duration 90 \
  --dates '2025-06-01T00:00:00Z/2025-09-30T23:59:59Z' \
  --pois path/to/pois.json --highlights path/to/highlights.json \
  --music path/to/score.m4a
npx hyperframes check my-film --json
npx hyperframes render my-film --output hike.mp4 --fps 24 --quality delivery
```

**Terrain and imagery.** The builder converts the track to a local UTM projection in metres, preserves segment breaks, pads to a square extent and warps both rasters to that extent. By default it retrieves Copernicus GLO-30 DEM tiles and selects the clearest visual assets from the first 100 Sentinel-2 candidates returned for the window. It mosaics coverage at tile edges, stores scene IDs/dates in `sources.json` and draws source credits in the film. Cloud cover is measured over each satellite scene; inspect `assets/surface.jpg` near your actual trail. Choose another date window if a cloud or snow patch covers the route. Default grid and texture dimensions are 180 × 180 and 2048 × 2048. A larger texture cannot restore ground detail missing from the source. [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/) · [Sentinel-2 COGs](https://registry.opendata.aws/sentinel-2-l2a-cogs/) · [Earth Search](https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a)

**Better local data.** Supply one or more `--dem elevation.tif` with `--dem-credit "…"`, or one or more `--rgb orthophoto.tif` with `--rgb-credit "…"`. Inputs must cover the route and its padded camera area, have a CRS and affine transform. RGB inputs must contain display-ready RGB in bands 1–3. Use optical data and an acquisition date appropriate to your scene. Check your provider’s permitted uses for sharing the exported work.

**Photos and videos.** Use the catalog workflow in the [field guide](references/field-to-film.md), then create a JSON array like the following. `captured` matches to the nearest timestamp (default tolerance 180 seconds). With lat/lon, the point must also be within 250 metres. With coordinates alone, the nearest sample is chosen, which can be ambiguous on an out-and-back route. Override `time_tolerance_s` or `gps_tolerance_m` on a specific entry only when justified. Cue position uses cumulative distance. Clips have muted playback and their selected excerpts are re-encoded as H.264. For HDR sources, tone-map a reviewed SDR derivative first.

```json
[
  {"file":"photos/trail.jpg","captured":"2025-07-01T10:23:00+02:00","caption":"The trail above the forest","seconds":3},
  {"file":"clips/lookout.mov","lat":47.014,"lon":10.014,"offset":2,"seconds":4,"caption":"The ridge comes into view"}
]
```

**Blender landmarks.** The demo script creates a hut with glazed windows, chimney, pitched roof and porch. It writes `landmark.blend`, `landmark.glb` and `model.json`. For your own scene, model in metres with the base at Z=0 and edit the material viewport colors used by the lightweight film mesh. Set each landmark's lat/lon, heading, scale and model path as in [examples/pois.json](examples/pois.json). The generator samples the DEM under the anchor. At overview zoom the demo exaggerates model size sixfold. To export your own scene, run:

```sh
blender --background --factory-startup --python-exit-code 1 --python scripts/blender_poi.py -- models/my-hut path/to/my-hut.blend
```

**Soundtrack.** [The ACE-Step recipe](references/music.md) gives the instrument prompt, generation settings and two-pass FFmpeg mastering chain from the original hike film. Pass the mastered track to `--music` when building the composition.

**Outputs.** The generated `index.html`, `assets/` and `sources.json` form the editable, offline HyperFrames project. The renderer uses local GSAP and WebGL, deterministic timeline seeking, textured mesh triangles and a steady, eased camera. Highlights freeze the route at the matched point while they play. [HyperFrames](https://github.com/heygen-com/hyperframes)
