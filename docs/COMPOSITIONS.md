# Writing HTML compositions

For any agent that can write a file and run a command. A composition is a folder with one
`index.html`; `videoforge render` turns it into a video, frame by frame, through
[HyperFrames](https://github.com/heygen-com/hyperframes) (an optional provider,
`npm install -g hyperframes`, Node 22.19 or newer). No plugin, skill, account or editor is needed.

## The loop

```text
videoforge compose DIR --size 1080x1920 --title "..." --json     a starter that passes check
   edit DIR/index.html
videoforge check DIR --json                                      exit 5 on FAIL; fix, repeat
videoforge snapshot DIR STILLS --at 0,1.5,4 --json               look at the frames before rendering
videoforge render DIR OUT.mp4 --quality draft --json             then --quality high for the final
videoforge inspect OUT.mp4 --sheet SHEET.png --json              what really moves, freezes, sounds
```

`check` lists each problem with its element, its second and usually a fix: missing files, text cut off
or outside what TikTok, Reels and Shorts keep clear, low contrast, dead stretches, lines shown too
briefly to read. `--strict` fails on warnings too. Then loudness and platform shape are `videoforge export`.

## The page

```html
<div id="root" data-composition-id="main" data-start="0" data-duration="6"
     data-width="1080" data-height="1920" data-fps="30" data-no-timeline>
  <video id="footage" class="clip" src="assets/clip.mp4" data-start="0" data-duration="6"
         data-track-index="0" data-has-audio="true" playsinline></video>
  <h1 id="title" class="clip" data-start="0.5" data-duration="4" data-track-index="1">Title</h1>
</div>
```

- Times are seconds. A clip shows from `data-start` for `data-duration`. Raise the root's
  `data-duration` when something ends later.
- Every timed element is a direct child of the root, with an `id` and `class="clip"`. A background or
  progress bar that is always there needs neither.
- `data-track-index` is only the row in an editor; what paints on top is CSS (`z-index`, then order).
- Footage: `data-has-audio="true"` keeps its sound, `muted` drops it; one of the two is required. Keep the
  files inside the project folder and use relative paths. `data-media-start` skips into the clip.
- Music or voice: `<audio id="music" src="assets/m.mp3" data-start="0" data-volume="0.5">`.
- Fonts such as Inter, Montserrat, Oswald, Roboto and Playfair Display work by name; any other needs an
  `@font-face` with a file in the project.

## Motion

Each frame is reached by seeking, never by playing. Motion must depend on the time alone:

- **CSS `@keyframes`** need no library. A clip's animation starts at its `data-start`; use
  `animation-fill-mode: both`. Keep `data-no-timeline` on the root, or every render waits 45 s for a
  script timeline.
- **GSAP** for longer sequences: load it with a `<script>`, build one `gsap.timeline({ paused: true })`,
  register it as `window.__timelines["main"]` (the key is the `data-composition-id`), never call
  `play()`, and leave `data-no-timeline` out. A CDN script needs the network at render time; a copy in
  the project does not.
- No `setTimeout`, `Date.now()`, unseeded `Math.random()` or hover states.
- Have the title or key picture on screen at 0 s: social players use the first frame as the thumbnail.
- Hold the last line for at least 2 s.

## Templates

Declare values on `<html>`, bind them with `data-var-text`, and give new ones per render:

```html
<html data-composition-variables='[{"id":"title","type":"string","label":"Title","default":"Hello"}]'>
...
<h1 data-var-text="title">Hello</h1>
```

```text
videoforge render DIR a.mp4 --variables row1.json --json
```

An undeclared name or a wrong type fails the render instead of being ignored.

## Transparent overlays

Make the page background `transparent` and render to `.mov` (ProRes 4444, for editors) or `.webm` (VP9,
for browsers). To put graphics on footage in one step, place the footage in the page as above.

## What to know

- A file that does not load fails `render`. HyperFrames alone finishes with exit 0 and a hole in the
  picture; `--allow-missing` gives that behaviour back.
- HyperFrames runs one render at a time and queues the others. `--start` / `--end` render a part.
- The film is encoded after the last frame is captured, so a busy computer cannot starve the encoder. For
  HyperFrames' own way (encoding during the capture, at low priority) set `PRODUCER_ENABLE_STREAMING_ENCODE=true`
  and `PRODUCER_ENABLE_CHUNKED_ENCODE=false`.
- `check`, `snapshot` and `render` leave a `.hyperframes` folder in the project: working files, safe to delete.
- Never run `hyperframes init` without `--skip-skills`: it installs agent skills for every project on the
  machine. `compose` replaces it.
- HyperFrames' other commands work directly on the same folder (`hyperframes <command> --help`).
  `compare`, `keyframes`, `timeline` and `measure` are local. `cloud`, `share`, `publish` and `auth`
  send work to HeyGen: only when the user asks for that.
