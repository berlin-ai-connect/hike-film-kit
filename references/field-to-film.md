# Field notes for making a hike film

Use the [README](../README.md) for commands and [AGENTS.md](../AGENTS.md) for the agent prompt. This is the editorial and technical sequence behind the original film, including the decisions you need to make when using a different hike.

## 1. Collect the originals and the activity

Export the original GPX from the tracker. In Apple Photos, select the hike, then choose **File → Export → Export Unmodified Original**. Keep the export separate from friends’ camera originals, messenger downloads and screenshots of activity statistics. A Live Photo may include a still and a short movie with the same stem. Keep both through review. Phone camera metadata is generally more informative than the time a messenger saved its copy.

Run the inventory from the kit root. Replace the timezone with the hike’s local timezone. Review the numbered sheets and watch video candidates before selecting the exact excerpt.

```sh
uv run scripts/catalog_media.py raw/personal raw/group --timezone Europe/Istanbul --out review
```

The private `review/inventory.json` holds relative paths, GPS and capture times where available. Make a working `review/highlights.json` beside it. Copy chosen rows into that list, add `caption`, `seconds`, and for videos an `offset` in seconds. Keeping the manifest in the same directory preserves its relative paths. Pick one shot per distinct event, with a mix of people, the landscape and recognizable stops. Check contact-sheet errors for missing decoders or damaged files. Find capture offsets and camera clock errors before placing the photos.

## 2. Match stops to the route

Map the GPX track, its separate segments, ascent and return, first and last timestamps, longest recording gap, highest measured point and cumulative distance. Compare with the tracker summary. Record moving time, elapsed time, elevation gain and summit altitude separately. A GPS-derived distance and the tracker’s published distance can differ after smoothing or filtering.

Prefer agreeing capture times and embedded coordinates. On an out-and-back, time distinguishes two visits to the same spot. Some messenger images lose both fields: use a known anchor or a hiker’s recollection and describe it as such in the caption. Resolve off-trail fixes against nearby photos, the route and time. If a photo shows a post-hike gathering, place it in an epilogue or at the known stop with its real time. Preserve the uncertainty. A photo at the summit and a photograph taken later at supper should not advance the tracker beyond its final fix.

## 3. Get the terrain and a cloud-free texture

Give the footprint room for the opening view, camera movement and the full descent. The kit retrieves Copernicus GLO-30 elevation and Sentinel-2 true-colour imagery, reprojects both to the route’s local metric grid and writes the sources to the generated project. Use the date range and local georeferenced raster options described in the README for seasonal matching or higher resolution. Record provider, acquisition date, native resolution, attribution and the coverage of the selected imagery. Inspect a quick image along the trail for cloud, seams and offsets. Increasing texture size alone cannot reveal additional terrain detail.

The original film used Copernicus WorldDEM-30 and a higher-detail Esri World Imagery map export. Source metadata identified Vantor WorldView-2 from 5 August 2020 along the route. The exported map was georeferenced in Web Mercator and reprojected onto the mesh; it was not a raw WorldView scene. Supply a sourced RGB GeoTIFF to reproduce that workflow with your own available imagery. Inspect the imagery against independent visible features such as a ridge and a building, then keep the hard-coded camera bounds and texture geotransform in agreement if adapting an old scene.

## 4. Build Blender landmarks from references

Pick landmarks people recognize in the photos. For the original film these were the summit station, the gözleme café and the tree where the group danced. Use exterior photos or a few extracted video frames to identify silhouette, roof, decks, tree forks and colours. Build each model in a named Blender collection using local metre units and ground-level origins. Keep the editable .blend. Orient the door or deck using the reference and align the anchor to the trail or known site. Sample the terrain under the anchor and check the roof, ground contact and shadows from the actual film camera. Increase display scale where needed for legibility at the opening zoom level.

Run the included Blender example, export the kit mesh and GLB, and use its POI manifest as a working example. For custom landmarks the same export needs evaluated triangles, local coordinates and matching per-vertex colours. Blender’s Python CLI works headlessly. When using Blender MCP, run the same geometry script in the open scene and inspect reference views interactively before export.

## 5. Assemble and render the cut

Start with a route-wide shot. Keep the camera heading stable during a climb, use eased long moves for changes in scale and avoid recentering the camera on every noisy GPS fix. Draw the route against sampled terrain so it stays visible on the slope. Pause the map long enough to read each photo; for action such as dancing or cooking, use a short movie excerpt. Put people and landmarks in the same shot only if neither covers the route. Render a short representative slice before committing to a long export.

The original chronological cut contained 34 cards in a 134-second film. A stable map camera and the same terrain carried the ascent, summit, descent and café sequence. A timed AAC score ran from the opening to the finish. The [music recipe](music.md) includes the original caption, seed, tempo, key, local server setup and mastering script. For a different film, choose the timeline length before generating its music. Supply the mastered score to the builder with `--music`.

## 6. Check and deliver

Run the pinned HyperFrames checks and render commands in the README. Inspect the opening, a steep slope, a landmark, the summit, a full video card, the transition from ascent to descent and the ending. Check that photos appear on the correct visit, the camera stays stable, no card covers a key label, and the route completes. Listen through the final chord. Confirm the file’s video and audio streams and fast-start delivery.

```sh
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate,duration \
  -of json hike.mp4
ffmpeg -v error -xerror -i hike.mp4 -f null -
```

The original deliverable was Full HD (1920 × 1080), 24 fps, H.264 with 48 kHz AAC. Keep the GPX, full-resolution media, editable Blender files, raster source record, highlight manifest, score take and generation parameters together privately for future recuts. The reusable kit can travel separately from that material.
