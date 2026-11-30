# Agent brief for the hike film

The following prompt is ready to paste into a coding agent with access to this directory.

> Use the hike-film-kit skill here to produce a Full HD 3D film of my hike. My GPX is at [path]. Photos and video are in [folder]. The hike timezone is [IANA timezone]. My preferred title, key moments, named locations and optional soundtrack direction are [details]. Review the images, select highlights spanning the complete hike, and align them to GPS and capture times. Retrieve satellite imagery and elevation for the route and visible margins. Model the important landmarks in Blender from the reference photographs and position them on the terrain. Render the film in HyperFrames, then give me the MP4, the editable project, the Blender scene and the source credits.

Read [SKILL.md](SKILL.md) and [README.md](README.md) before executing. For a complete worked production sequence read [the field guide](references/field-to-film.md). For the soundtrack use [the original scoring and mastering workflow](references/music.md).

Keep source GPX and full-resolution media local while working. Handle public posting or sending deliverables only when the user asks. Preserve original metadata during matching. Use lightweight, metadata-stripped copies inside the render project. When the trail passes a location twice, inspect the photo time before choosing ascent or descent. When there is no reliable time or location, ask for a named anchor or leave that highlight unplaced.

For delivery report which DEM and imagery scenes were used, whether any points were inferred, which photos and clips appear, and the actual frame count, dimensions and duration. Include a clear reproduction command for the specific inputs.
