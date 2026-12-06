# In This Town

Make an original vertical Roblox-style film from a premise with Codex, Blender, local Kokoro narration and FFmpeg. The story room pitches endings. The production CLI uses saved story decisions, versioned character collections and an actual voice performance to time the film.

## Start on Windows

Target workstation: **Ryzen 9 5950X and GeForce RTX 3070 Ti**. Narration runs on CPU. The final preset uses Cycles with OptiX. The same commands support CPU rendering. The pilot and smoke fixtures are original productions.

Install Git, Python 3.12 (64-bit), Blender with Cycles and FFmpeg with ffprobe, libx264, AAC and libass/subtitles. Install an NVIDIA driver compatible with your Blender release. Blender 4.3.2 and 5.3.0 were exercised on Linux. The clock episode completed on 5.3.0 with Cycles; a separate EEVEE render exercised its renamed engine. From PowerShell:

~~~powershell
git clone --branch codex/in-this-town --recurse-submodules https://github.com/rpkl122/kc3init.git
cd kc3init
.\setup.ps1
$p = ".\.venv\Scripts\python.exe"
& $p -m town preview ribbon
& $p -m town benchmark ribbon --shots s04 s06 s12 --engines cycles eevee --device optix
& $p -m town produce ribbon
~~~

The installer resolves tools on PATH and detects a conventional Blender installation. Supply explicit executable paths with setup.ps1 -Blender / -FFmpeg / -FFprobe or set TOWN_BLENDER, TOWN_FFMPEG and TOWN_FFPROBE in your shell. Windows setup uses a wheel-only dependency lock resolved for 64-bit Python 3.12. Setup downloads the two locked voice files once, then runs a real three-shot render and produces three narrator auditions. Subsequent episodes can run offline. Work on an SSD with room for full PNG sequences and editable shot scenes. Run the three-frame benchmark before committing GPU time to the whole film. Peak memory reported by nvidia-smi is total GPU memory in use across the device.

## Start in Codex

Open the checkout and ask:

> Use $story-room. In this town, breaking a promise leaves a red ribbon on your wrist. Give me eight different endings with an opening frame, planted clue, exact payoff and a script prompt. Keep the rule fixed.

> Use $in-this-town. Turn card R01 in episodes/ribbon into a voiced animatic using the locked cast and narrator. Review the opening and final hand contact at phone size. Save the package when the cut passes.

The idea request stops at the pitch sheet. An unattended production request can choose the highest-ranked idea and finish the episode. Look in [the pilot folder](episodes/ribbon) for a saved eight-card pitch sheet, selected script prompt, directing prompt, manifest and Blender-specific direction. [The clock episode](episodes/clock) shows a second premise using the same cast. [Reference films and public prompts](docs/reference-films.md) distinguish creator evidence from our own production choices.

## Commands

| Command after python -m town | Output |
| --- | --- |
| doctor / setup-models / audition | Tool versions, disk and asset checks / checksum-verified local models / three audition WAVs |
| validate EP | Check the episode schema, cast bytes, voice lock, cue words and shot attachments before render |
| preview EP | Stepped 360 × 640 voiced storyboard at 30 fps, about four sampled poses per second |
| preview EP --profile motion | Full-motion 270 × 480 edit, every animation frame at 30 fps, for timing and performance review |
| preview EP --profile test | Small integration test, 144 × 256, one Cycles sample |
| benchmark EP --shots s04 s06 s12 | Same delivery-sized frames with Cycles and EEVEE, device report, wall time, optional GPU memory |
| render EP | Every frame, 1080 × 1920 at 30 fps. Defaults to Cycles, 48 samples and OptiX |
| verify EP --profile preview | Decode both masters and verify geometry, codec, duration, captions and mix |
| package EP / produce EP | Zip the current verified delivery / render, verify and zip |
| produce EP --engine eevee / render EP --device cpu | EEVEE render / explicit Cycles CPU render |

Each run prints the result directory. Find the active build in out/EP/PROFILE/latest.json. The ZIP includes clean and captioned H.264/AAC masters, word timings in samples, timed SRT, cover, contact sheet, isolated narration/music/effects, mixed WAV, credits, metadata, directions and QA. sources.json points at the local editable shot.blend files and the cast/voice identities. Keep the checkout and .town/shots with the package for continued editing. Complete frame sequences stay in .town; Git ignores generated media.

## Direct a new episode

Copy an episode into a new directory, change its id, write one shot per cut, and keep each narration line short enough for Kokoro's context. Each shot sets an id, line_id, text, pause in seconds, set, light, actors, camera, purpose and incoming/outgoing continuity state. xy and move use Blender units. Front is negative Y. Camera start and end use [horizontal center, aim height, vertical span]. The three house sets are street, fair and doorstep. Actors support watch, look, walk, reach, pull and hold, a hand, yaw, travel and optional speaks. Bind the ribbon to two named wrists and set drop to a fractional shot time to release it. SFX cues reference a zero-based spoken word, sound name and gain.

For unique choreography, props and sets place director.py beside episode.json. Its direct(scene, shot, actors, job) function runs inside Blender after basic staging. The job carries per-word first/last frame numbers. Add episode-specific JSON fields to coordinate the hook. The clock example stages its own clock and reads spoken-word timing. Review captions after changing the camera.

Episode cast pins must match the registry and actual .blend bytes. Blender links the same library and copies only animatable objects into the shot, retaining linked mesh and material data. The three original masters include the complete transform rig, face, costume, hair and materials. An intentional redesign gets a new version from blender/publish_cast.py; old episode locks keep pointing to the older collection. Publish to a new version with blender -b --factory-startup --python-exit-code 1 -P blender/publish_cast.py -- v2. Review the new art before updating any episode.

The default local narrator is am_michael. The other setup auditions use am_fenrir and am_puck. For a new house voice, copy assets/voice.lock.json to a versioned path, choose a voice, calculate its SHA-256 and pin new episodes to it. Preserve the original lock. Pronunciation keys map exact whitespace tokens to spoken replacements. For a supplied performance, attach recording with wav and words paths relative to the episode. Use mono 24 kHz WAV plus an array of {word,start,end} in sample offsets matching the script. For synthetic takes, we expose Kokoro's own token durations during inference, so alignment follows the generated take offline. Human recordings need their own timed transcript.

For a spelling fix, give the shot a caption with the same token count as text. Alternatively use caption_groups with zero-based inclusive first/last spoken word indices and replacement text. Caption edits reuse all images. Camera or pose edits invalidate the affected shot. Per-frame validation and atomic PNG writes allow restart after interruption. New deliveries become current only after a successful full decode. Keep topic drafts and unreleased media outside Git.

The package command also emits an **editable ZIP** with each animated .blend, the cast libraries rebased to portable relative paths, the episode, voice lock, timing data, stems and credits. Unzip the folder before opening shots. Run python -m town portraits to compare the front, three-quarter and side views of each cast version against its checked-in neutral-light reference. For a newly authored version, inspect the art and use the --publish-new flag to create its reference.
