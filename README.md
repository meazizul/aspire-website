# ASPIRE website

Website for **ASPIRE** (Accessible Slide Presentation via Intelligent
Real-time Editing), live at **https://aspirelive.io**.

Plain HTML, CSS and JavaScript. No build step, no framework, no dependencies to
install. Open `site/index.html` in a browser to preview, or run
`python3 -m http.server -d site 8000` and visit http://localhost:8000/.

## Layout

```
site/                 everything that is published
  index.html          the page (one long landing page with anchored sections)
  css/style.css       design tokens + layout; light, dark and high-contrast themes
  js/main.js          theme switcher, mobile nav, mechanism animation, lag meter, charts
  js/demo-timing.js   generated timing data for the audio demo (do not edit by hand)
  audio/              the "with / without ASPIRE" sample clips (AAC .m4a)
  video/              the demonstration video (MP4) and its poster image
  assets/             logo and favicon (SVG)
scripts/
  build_demo_audio.py rebuilds audio/ and js/demo-timing.js from two voice tracks
  demo_presenter.txt  presenter script used for the sample (macOS `say` markup)
  demo_description.txt the slide description spoken in the sample
  demo_video/         the made-up talk, the recording and the renderer for the video
.github/workflows/pages.yml   automatic publish to GitHub Pages on every push to main
```

## Design

The visual system follows bemyeyes.com: Inter, near-black warm background in dark
mode (`#100C08`) and ghost-white (`#F8F8FF`) in light mode, thin blue outlined cards,
amber pill buttons (`#ED9F10`), small eyebrow labels above large medium-weight
headings, and big measured numbers. All colours live as CSS custom properties at the
top of `css/style.css`; change them there and every component follows.

Chart colours were validated for colour-vision deficiency and contrast on both
surfaces. Every chart also has a table view (the Chart / Table toggle).

## Editing content

Everything is in `site/index.html`, in page order: hero, benefits, impact numbers,
demo video, how it works, audio demo, results, research, I-Corps, what we have done so
far, why now, roadmap, team, contact, footer. Search for the section comment (for
example `<!-- ============ TEAM`).

The page is written for anyone we point at it: people who run talks, blind and
low-vision listeners, universities, event organisers and researchers. It says what
ASPIRE is, shows it working, and lists what has been done so far. There is no investor
section.

Things you will probably want to change first:

- **Contact section** (`#contact`): who should write to us and about what.
- **Roadmap**: the three phases follow the order decided in December 2026 (web version,
  then Mac and Windows apps, then phone apps); keep what you commit to.
- **Hero visual**: the phone mock-up can be swapped for a real photo of a live session
  (a `<img>` inside `.hero-visual`, ideally 4:5, at least 1000 px wide).

### What is deliberately *not* on the site

The results of the live field study (twelve blind and low-vision participants at an
international conference, 2026) are **not** published here because that article is not
out yet. The page says only that the study was run. Add its numbers to `#impact`,
`#results` and `#research` once the article is published.

Every published number on the page traces to one of:
- DIS 2026 paper, DOI 10.1145/3800645.3812965 (comprehension 50.0% to 88.9%, n = 12)
- ASSETS 2026 demo, DOI 10.1145/3797867.3841220 (recall 16.7% to 91.7%, n = 4)
- `PERFORMANCE_REPORT.md` in the ASPIRE code repo, July 2026 (latency, dropouts, call counts)

## Deployment

The site is served by GitHub Pages from this repository at **https://aspirelive.io**
(custom domain set in Settings > Pages; DNS is managed at Hostinger, where the domain
is registered). `.github/workflows/pages.yml` publishes the `site/` folder on every
push to `main` and stamps the CSS/JS links with the commit hash. Nothing else to do:
push to `main` and the change is live in a minute or two. To publish by hand:

```bash
gh workflow run pages.yml --repo meazizul/aspire-website
```

DNS records for the domain: four `A` records for `@` pointing to GitHub Pages
(185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153) and a `CNAME`
for `www` pointing to `meazizul.github.io`.

The old address, https://azizulhaque.me/aspire/, is a redirect page in the
`meazizul/meazizul.github.io` repository that sends visitors here.

## Rebuilding the audio sample

The sample uses Kokoro, the same neural voice engine ASPIRE runs live
(presenter `am_michael`, description `af_heart`). Needs Python 3.10 to 3.13 and the
Kokoro model files (`kokoro-v1.0.onnx`, `voices-v1.0.bin`) in
`~/Projects/aspire-main/models/kokoro` or `$KOKORO_MODEL_DIR`.

```bash
python3.12 -m venv .venv && .venv/bin/pip install kokoro-onnx==0.5.0 onnxruntime==1.25.1 soundfile numpy
.venv/bin/python scripts/render_kokoro_voices.py am_michael af_heart 1.0 1.2   # presenter.wav, description.wav
.venv/bin/python scripts/build_demo_audio.py      # writes *.wav and timing.json
afconvert -f m4af -d aac -b 96000 with-aspire.wav    site/audio/with-aspire.m4a
afconvert -f m4af -d aac -b 96000 without-aspire.wav site/audio/without-aspire.m4a
```

Then wrap `timing.json` as `window.ASPIRE_DEMO_TIMING = {...};` in
`site/js/demo-timing.js`. The mixing script uses the production mixer's rules
(0.3 s pause trigger, 2.5 s max hold, 1.0 to 1.5x pitch-preserving catch-up, 20 ms
frames) so the "behind live" meter and the animation match the audio exactly.
The presenter script keeps its `[[slnc ms]]` pause markup; the renderer turns those
into real silences.

## Rebuilding the demonstration video

`site/video/aspire-demo.mp4` is a recording of the real system on a made-up talk. The
talk (four slides drawn with Pillow and a presenter script) is in
`scripts/demo_video/talk.py`; "Riverton" and every figure in it are invented so that no
real lecture or person is recorded.

1. **Voice.** `voice.py` speaks each presenter sentence with Chatterbox (Resemble AI,
   MIT license), an open voice model that runs on this computer, using the model's own
   built-in voice. It makes several takes of each sentence, checks every take with a
   speech recognizer, and keeps a correct one with a calm pace in `voice/` (not
   committed). It needs its own environment because it pins its own torch:
   `python3.13 -m venv .venv-voice && .venv-voice/bin/pip install chatterbox-tts==0.1.7
   faster-whisper "setuptools<81"`. The first run downloads about 3.2 GB.
2. **Record.** The talk is played into a running ASPIRE server exactly as the sharing
   page would send it, and one listener's sound and events are saved. This step needs
   the ASPIRE code and its API key, and lives with that code
   (`tests/record_demo.py talk.py out_dir`). Its output for the published video is kept
   in `scripts/demo_video/recording/`: `heard.flac` (what the listener received) and
   `recording.json` (slide changes, each description with its start and end, and the
   listener's distance behind live twice a second).
3. **Align.** `align.py` runs a speech recognizer over the recording to find when each
   presenter sentence is heard, and writes `captions.json`. It also reports how many of
   the script's words are in the recording (262 of 262 for the published video).
4. **Render.** `render.py` draws the frames and encodes the video with ffmpeg. The sound
   of the main part is the recording, changed only in overall loudness; the opening and
   closing narration (Kokoro, the voice ASPIRE describes slides with) is added.

```bash
cd scripts/demo_video
ffmpeg -i recording/heard.flac recording/heard.wav
python align.py recording                      # needs faster-whisper, scipy
python render.py recording ../../site/video/aspire-demo.mp4 ../../site/video/aspire-demo-poster.jpg
```

`render.py` also writes `recording/video.json` with every caption's time in the finished
video. The transcript and the three "Play from" buttons in `site/index.html` (`#watch`)
use those times, so update them if the video is rebuilt from a new recording.
