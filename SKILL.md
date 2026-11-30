---
name: hike-film-kit
description: Make a shareable 3D hike film from a GPX, elevation data, satellite imagery, Blender landmarks and photo or video highlights. Use for a route replay with a stable camera, capture-time placement and an editable HyperFrames composition.
---

Work in a writable project directory. Locate this skill's scripts relative to this file. The commands in [README.md](README.md) run from a writable copy of the kit. The [field guide](references/field-to-film.md) follows a real edit from source selection to delivery.

1. Inventory the GPX segments, timestamps and distances. Catalog original stills and clips with `scripts/catalog_media.py`. Review the contact sheets before selecting highlights. Use capture timestamps with explicit UTC offsets. Use GPS to disambiguate nearby trail passages, and record uncertain placements separately.
2. Build the terrain for the entire route plus the visible margins. The builder downloads GLO-30 and Sentinel-2 visual imagery, or accepts local georeferenced rasters. Inspect the resulting texture for cloud, seam and seasonal mismatch. Read `sources.json` to identify the imagery dates and contributors.
3. Make a recognisable, lightweight 3D landmark in Blender using the person's reference pictures. Start with `scripts/blender_poi.py` or use Blender MCP for interactive work. Keep the base at local Z=0 and geometry close to the origin. Export an editable scene, GLB and the film mesh. Anchor it with lat/lon, clockwise heading and a legibility scale in the POI manifest.
4. Assemble the film with `scripts/build.py`. The bright route advances by distance; the clock pauses while a highlight plays. Keep crossing segments separate. Use GPX elevations when present and sample the terrain where missing. Preserve any separately supplied activity metrics under their own names.
5. When music is requested, use the [ACE-Step and mastering recipe](references/music.md), then pass the finished score to `--music`. Run HyperFrames check, inspect the start, summit, highlights and finish, and render an MP4. Verify duration, image detail, legibility and audio with the rendered file.

A render project contains local assets and can be edited or rendered again without calling imagery services. Package the requested source or film separately from the person's original library.
