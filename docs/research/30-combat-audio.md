# Research 30: combat audio (for #321)

Status: done 2026-12-08. Feeds `docs/design/combat-audio.md` and `data/audio.json`. Engine side
(MetaSounds, concurrency, submixes, why no Wwise) is spike 04 §7; this note covers the licences, the
acoustics behind the numbers, and what we chose where the facts ran out. Pages were read, no audio was
downloaded. **UNVERIFIED** marks what we could not confirm.

## 1. Licences
### 1.1 Sonniss #GameAudioGDC bundles
Source: https://sonniss.com/gdc-bundle-license/ , https://sonniss.com/gameaudiogdc (read 2026-12-08).
- A proprietary "unlimited user licence" (v2.0, effective 2026-08-27), **not CC0**: the sounds stay under
  copyright, all rights not granted are reserved.
- Commercial use: yes, on unlimited projects, royalty-free, **no attribution** ("appreciated, but never
  required").
- **No redistribution:** the licensee "may not distribute, publish, sub-license or otherwise supply the sound
  effects as sound effects to any other person", alone or in a library or pack, edited versions included.
  Finished projects are fine, and so is sharing inside the licensee's team. Our reading: a public git repo
  is supplying them to anyone, so **Sonniss files live only in Perforce**.
- AI/ML training on the files: prohibited.
- Bundles from every year (2015–2026) link to the same licence page; downloads before 2026-08-27 fall under
  the version current then (archived). Whether the older versions say the same: UNVERIFIED (not read). We
  download now, so v2.0 applies.
- Per-vendor exceptions: none stated. Still read any licence file inside a vendor folder before import.

### 1.2 Freesound
Source: https://freesound.org/help/faq/
- **CC0**: no attribution, any use; do not claim authorship. **Allowed.**
- **CC-BY**: credit required (sound, author, link, licence). Not allowed for now (no credits screen).
- **CC-BY-NC**: no commercial use. Never.
- Every sound page shows its licence (checked on each candidate in `audio_sources.json`).
- Provenance trap: some CC0 uploads are cut from news or military videos (e.g. NATO Channel). The uploader
  may not hold the rights to waive; we reject those.

### 1.3 Candidates found
18 candidates (16 CC0 on Freesound, 2 synthesis) and 3 rejections are in `data/audio_sources.json`. Good real
recordings exist for: a rifle shot close (felix.blume, 48 kHz / 24-bit field recording), distant gunfire
(iainmccurdy, nmscher), a museum tank moving (greatmganga), diesel trucks (kyles), a 70 t mining blast
(felix.blume, for far blast layers), wind over crops and countryside birdsong. **Not found as CC0 field
recordings:** a supersonic crack, bullet impacts on most surfaces, smoke grenade pops, modern MGs and
autocannon. Plan: Sonniss bundles for those, and synthesis for the crack.

## 2. Speed of sound
340.27 m/s in dry air at 15 °C, 343.21 m/s at 20 °C, roughly 331.3 + 0.6·T m/s
(https://en.wikipedia.org/wiki/Speed_of_sound). We use **343 m/s** (spike 04 §7.2): the 1 % difference to
15 °C is below anything a player hears. A shot 700 m away is heard ~2 s late.

## 3. Crack and thump
- A supersonic body drags a shock cone with half-angle α, sin α = 1/M. It is heard when the cone's edge
  crosses the listener, after the body has passed (https://en.wikipedia.org/wiki/Sonic_boom). A suppressor
  does not remove a supersonic bullet's crack (https://en.wikipedia.org/wiki/Gunshot).
- Geometry (our derivation, design §4.4): for a listener at distance r off the path, the shock reaching him
  left the path `r·sqrt(M² − 1)` before his closest point and travelled `r·M`. A downrange listener therefore
  hears the crack **before** the muzzle report: the bullet outruns the report.
- **Crack-thump** as a range cue: the gap grows with range; rules of thumb from a training page: no gap
  within ~300 m, a short clear gap at 300–600 m, about 1 s or more beyond 600 m; unreliable under 100 m and in
  heavy fire (https://maxvelocitytactical.com/crack-thump). FM 23-10's wording: UNVERIFIED (not read). Our
  rifle example (design §4.4): 250 m downrange, 10 m off the line, crack 0.33 s, thump 0.73 s, gap 0.40 s.
- How far from the path a crack is still heard: UNVERIFIED (papers would not load). It is at least tens to
  hundreds of metres; our 20–40 m radius is a game choice (design §13).
- Synthesising a crack: the N-wave (sharp rise, linear fall through zero, sharp return) is the textbook
  shape of a sonic boom (Sonic boom page above); its length for small arms is a fraction of a millisecond.
  Exact durations per calibre: UNVERIFIED; tune by ear.

## 4. Loudness
- A typical muzzle blast: 140 dB or louder (https://en.wikipedia.org/wiki/Gunshot, citing American
  Rifleman). Figures of ~154 dB at the firer's ear for a 5.56 mm rifle and ~166–178 dB at crew positions of
  155 mm howitzers appeared only in search summaries: UNVERIFIED. Shell burst peaks: not found.
- Takeaway: the real range (rifle to heavy shell) is far beyond what speakers or ears take. The game keeps
  an ordering (`level_db` −14…+16 dB, design §3.3, §7.1) and lets layers (sharp close, boomy far) and low end
  carry the size, with a limiter on the master. This is spike 04's "layered by distance" approach.

## 5. Distance loss and air absorption
- Free-field spreading from a point source is 6 dB per doubling of distance (inverse-square law, standard
  acoustics). Air absorption adds a loss that grows with frequency (a few dB per km at mid frequencies,
  much more for high ones), which is why distant gunfire is a low thump. Exact ISO 9613-1 coefficients were
  not looked up: our low-pass curve (design §3.2: 20 kHz at 100 m, ~9 kHz at 300 m, ~3.5 kHz at 1.2 km,
  ~800 Hz at 10 km) is tuned to sound right, not computed from them.
- We use 4.8 dB per doubling (rolloff 0.8) so fighting 1 km away stays audible on a 1 km map (design §13).

## 6. Birds and gunfire
No source on birds and gunfire specifically was verified. Kleist et al. 2023 (Frontiers in Ecology and
Evolution, https://www.frontiersin.org/articles/10.3389/fevo.2023.1149097/full) studied aircraft, vehicle
and voice noise: bird detections rose right after a noise event, then fell below baseline about 2 h later,
with effects lasting over 3 h. That is not "birds fall silent at once". **Our rule (silent within 1 s, back
~50 s after the last shot nearby) is a design choice for readability**, listed as a taste call.

## 7. Many sources
Spike 04 §7.3: never one voice per shot at scale; aggregate per weapon class per area per ~100 ms; Sound
Concurrency per class; a battle bed whose intensity follows combat. n equal incoherent sources sum to
+10·log10 n dB; we boost volleys by only 5·log10 n (max +6 dB) and switch to a "several shots" file, because
a squad volley should read as *more shots*, not as one louder shot.

## 8. Sources
- Sonniss licence: https://sonniss.com/gdc-bundle-license/ ; bundles: https://sonniss.com/gameaudiogdc
- Freesound FAQ: https://freesound.org/help/faq/
- Speed of sound: https://en.wikipedia.org/wiki/Speed_of_sound
- Sonic boom (Mach cone, N-wave): https://en.wikipedia.org/wiki/Sonic_boom
- Gunshot (muzzle blast level, suppressors): https://en.wikipedia.org/wiki/Gunshot
- Crack-thump: https://maxvelocitytactical.com/crack-thump
- Kleist et al. 2023: https://www.frontiersin.org/articles/10.3389/fevo.2023.1149097/full
- Spike 04 (engine, aggregation, Sonniss as a source): `docs/research/04-combat-vfx-weather-audio.md` §7
