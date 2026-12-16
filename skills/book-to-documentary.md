---
name: book-to-documentary
description: >-
  Adapt a canon-locked technical book into a multi-voice, locally voiced 1080p24 H.264
  documentary with embedded MP4 chapter markers, a 45-second mobile-captioned teaser,
  and a 4:5 portrait PDF carousel — for zero cloud render or TTS API spend. Encodes the
  real traps: 20s TTS silent truncation caps, cross-speaker loudness normalization,
  libopenh264 GOP intervals for LL-HLS broadcast, and 12 GiB laptop GPU VRAM leasing.
---

# book-to-documentary — local multi-voice documentary & broadcast pipeline

Turning a book into a narrated documentary locally fails silently in places where HTTP
still returns 200 and `ffmpeg` still exits 0. Every step below guards against a failure
we paid for in real render time.

## Traps this skill prevents

1. **Silent 20.00-second TTS truncation.** Many local neural TTS servers (including
   Chatterbox-Turbo CUDA lanes) hard-cap single synthesis requests at 20.00 seconds while
   returning HTTP 200 and a valid WAV header. **Fix:** split every speaker turn at
   sentence/clause boundaries to `<= 26` words (`6–14s` spoken) and assert
   `duration < 19.8` on every clip before concatenating.
2. **Volume jumps across multi-agent casts.** Different cloned voices vary by 6–10 dB.
   **Fix:** run every clip through `highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=9` at
   uniform `24000 Hz` mono before concatenation, then mix over a ducked soundtrack bed
   (`volume=0.11` / `-19 dB`, 2s fade-in, 3s fade-out, `alimiter=limit=0.95`).
3. **Missing `libx264` on stock Fedora/Linux builds & stalled LL-HLS.** Stock distro
   `ffmpeg` often lacks `libx264`, and static-slide renders default to wide keyframe
   intervals that stall MediaMTX LL-HLS (`HTTP 404` on `index.m3u8`). **Fix:** encode
   with `-c:v libopenh264 -b:v 3500k -g 24 -profile:v high -pix_fmt yuv420p` (1-second
   GOP at 24 fps) + `-c:a aac -b:a 256k -ar 48000 -movflags +faststart`.
4. **12 GiB laptop VRAM OOMs.** A resident 27B model starves local TTS/video containers.
   **Fix:** acquire a GPU lease in a shell `EXIT` trap before rendering (switching local
   inference to CPU 4B posture) and always release + restore on exit — or route TTS to a
   peer GPU over the mesh.
5. **Burned-in captions colliding with slide cards.** On 1080p slides with a bottom
   ticker (`y=1010..1080`), set ASS subtitle style to `Fontsize=34`, `Outline=8`,
   `MarginV=78` so two-line captions sit strictly inside the lower dark band (`y=918..1002`),
   then visually inspect extracted PNG frames from the muxed MP4.

## Procedure

1. Lock a per-chapter, per-speaker JSON script (`multivoice_script.json`) mapping each
   turn to a distinct enrolled voice ID and canon-verified copy.
2. Render 1920×1080 chapter slides via Typst (`--format png --ppi 144`) reusing the
   book's verified vector SVGs.
3. Synthesize short (`<= 26` words) chunks with a hard duration oracle (`dur < 19.8`),
   cache completed WAVs so any retry resumes cleanly, and emit synced `.srt` +
   `FFMETADATA1` chapter markers.
4. Mux the master documentary MP4 (`-g 24`, `+faststart`, embedded chapters) and cut:
   - a 45–50s mobile-captioned teaser MP4 (burned-in `[Speaker]` ASS captions + 1s fade-out), and
   - a 10-slide 4:5 portrait PDF carousel (`7.5"×9.375"`) for social distribution.

## The check that proves it worked

```bash
# 1. Verify codecs, duration, and all embedded MP4 chapter markers
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate \
  -show_chapters -of compact renders/feature-full.mp4

# 2. Extract and visually inspect rendered frames from the muxed MP4 (not just source slides)
ffmpeg -y -ss 12 -i renders/teaser-captioned.mp4 -frames:v 1 /tmp/verify_12s.png -loglevel error

# 3. Live-probe RTMP -> LL-HLS broadcast ingest (must return HTTP 200 #EXTM3U)
ffmpeg -re -t 10 -i renders/feature-full.mp4 -c copy -f flv rtmp://127.0.0.1:1935/feature -loglevel error &
sleep 3 && curl -sLf http://127.0.0.1:8888/feature/index.m3u8 | head -n 6
```
