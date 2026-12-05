# Spike 06 — Assets, Animation and Licensing

*Research date: 5 December 2026. Prices and terms change often. Check each listing and license before you buy. **This is not legal advice.** Trademark and licensing questions in this report are summarised from public sources for planning only. Ask an IP lawyer before release.*

Legend: **[V]** = checked against a current source during this spike. **[E]** = estimate or experience-based figure that was not checked against a live listing (Fab listing pages often show no price to scrapers).

---

## 1. Summary & recommendation

**Recommendation: Unreal Engine 5 + Fab as the main ecosystem.** Late 2026 is a very good time for a solo developer making a photoreal game in UE5:

- **Megascans is completely free again** (23k+ scanned surfaces, 3D assets and Megaplants), and Epic now also allows its use for AI training [V]. This covers almost all terrain materials, rocks, debris and foliage at no cost.
- **MetaHuman is free under $1M/yr revenue** and can now be used in any engine [V]. It suits close-zoom hero or cinematic faces, but it is the wrong tool for RTS-distance infantry (see §3).
- **The Game Animation Sample (GASP)** gives you 500+ free motion-matched locomotion animations. They are unarmed and general-purpose, so they are a base layer and not a military set [V].
- **Paid military content** comes from three kinds of source. Vehicles: multi-vehicle packs on Fab (Abrams, T-90, MRAP, Ural trucks and similar). Soldiers: modular soldier kits on Fab or CGTrader. Animation: rifle mocap packs from MoCap Online and Kubold. Each of these costs about $40–$300 [V/E].
- **Mixamo** still exists and is free, but it is unreliable and unmaintained (outages in 2025, broken accounts and auto-rigging). Treat it as a fallback and not a pipeline dependency [V].
- **AI 3D generation** (Rodin/Hyper3D, Tripo, Meshy, Hunyuan3D, TRELLIS) works for props and clutter. It is not yet good enough for hero vehicles or rigged soldiers. Check each tool's license: Meshy's free tier is CC-BY, and Hunyuan3D excludes the EU, UK and South Korea [V]. Steam requires you to disclose AI-generated content that ships in the game [V].
- **Legal:** in the US, courts have so far protected realistic depictions of real military hardware in games (*AM General v. Activision*, 2020). Since *Jack Daniel's v. VIP* (2023), however, that protection is narrower if you use a mark *as branding*. For an indie, the lowest-risk approach is the one most wargames use: use generic or military designations such as "M1A2", "UH-60", "T-90" and "BMP-2". Do not use manufacturer logos or trade names ("Sikorsky", "Lockheed Martin", "Black Hawk" as branding). Keep real names out of the game title, the store capsule art and marketing. Avoid any implied endorsement.

**Plan for consistency, not for asset count.** The main visual risk is a mismatched look (packs with different texel density, roughness response, wear levels and scale). Pick one vehicle vendor, one soldier vendor and one animation skeleton family. Then enforce a short style guide (§7) and a shared post-process and material master.

**Budget (rough):** vertical slice **$1.5k–$4k** in assets and tools. Full game **$8k–$25k** for assets, animation and sound, *excluding* contracted custom art. A realistic full game also needs **$10k–$40k** of freelance work for gaps such as custom vehicles, LODs, skinning fixes and sound polish (§8).

---

## 2. Marketplaces & key packs

### 2.1 Marketplace landscape (late 2026)

| Marketplace | Status / licensing notes | Fit for this project |
|---|---|---|
| **Fab (Epic)** | Unified store since Oct 2024 (replaced UE Marketplace, Sketchfab store, ArtStation Marketplace, Quixel). Two licenses: **CC-BY** (free) and **Standard**. Standard has **Personal** (≤$100k gross revenue in the last 12 months) and **Professional** (>$100k) price tiers [V]. Listings show an "Allows usage with AI" flag, and a NoAI tag is possible [V]. Some legacy content (e.g. City Sample, Paragon) is still labelled **"UE-Only"** [V]. Whether ordinary Standard-licensed content can be used in other engines is not clearly documented. Check each listing if you might pick Unity. | **Primary.** Largest UE-ready military catalogue. Buy at the Personal tier while you are under $100k. Upgrade when revenue crosses the line. |
| **Quixel Megascans (on Fab)** | **Free for everyone again** from Nov 2026, "for good". AI training is now allowed. People who bought Megascans after 1 Jan 2025 were refunded in Epic credit [V]. | **Primary** for terrain materials, rocks, debris, foliage (Megaplants) and building surfaces. |
| **Unity Asset Store** | Standard EULA: non-extension assets can be installed on unlimited machines of the licensee. Editor-extension and scripting assets are per seat (max 2 machines). AI training on assets is **prohibited** without consent. The EULA does not explicitly restrict use to Unity [V], but some publishers add their own terms. | Secondary. Some unique military content (older Kubold sets, helicopter sound systems). Often FBX is easy to move to UE. Check the publisher's terms first. |
| **CGTrader / TurboSquid** | Royalty-free licenses per model. Large catalogue of accurate real military hardware (Abrams, Bradley, UH-60 and so on), from $20 up to $500+ per hero model [E]. Quality and game-readiness vary a lot: many are render models with no LODs, too many polygons, no rig and no damage states. TurboSquid has an "editorial use only" flag on some branded items. | Gap-filler for specific vehicles. Budget time for optimisation. |
| **Sketchfab** | The store migrated to Fab in 2025. Still useful for **CC-BY/CC0 downloads** and for previewing scanned props. | Cheap filler. Track attribution for CC-BY. |
| **ArtStation Marketplace** | Merged into Fab. ArtStation is now mostly portfolio and tutorials. | Use it to find artists to hire. |

### 2.2 Known useful packs (examples)

These are examples to evaluate, not endorsements. Prices are approximate. Fab often discounts packs by 30–50% in seasonal sales.

**Vehicles**
- **EVOLVE Studio "Military Vehicles Modern Pack" (Fab):** M1A2 Abrams, T-90A, MaxxPro MRAP and Ural 63095 truck. Drivable in UE5. EVOLVE also sells individual vehicles [V]. Price not visible to the scraper. Typically about $100–$250 for a pack this size [E].
- **Rng3r "US Military Vehicle Pack 1" (Fab, Oct 2026):** US Army trucks and utility vehicles. Detailed interiors, rig-ready chassis, real-world cm scale, **no real brand logos** [V]. That last point helps with the legal guidance in §5.
- Other common UE listings include "Modern Tanks 4-pack (advanced tank blueprint)", "Battle Tanks Collection" and "LAV IFV". Expect $30–$80 per vehicle in packs, or $80–$200 per vehicle standalone, for good game-ready quality [E].
- **Helicopters:** several UH-60-type models exist on Fab, Unity Asset Store, CGTrader and TurboSquid, from about $30 to $300. Quality ranges from basic animated rotors to full rigs [V for existence, E for prices]. A Unity-store **UH-60 sound system and flight model** also exists [V].

**Soldiers / characters**
- **Modular Soldier Pack** (UE Marketplace, now on Fab) and **"Modular AAA US Soldier" / "Soldier AAA Pack" (CGTrader):** modular body, gear, helmets and camo variants on the UE skeleton [V for existence]. About $50–$200 [E].
- Fab also has several modern-soldier listings with US, Russian and insurgent factions. Prefer packs that state **UE5 Manny/Quinn skeleton compatibility** and include LODs.

**Weapons**
- Fab has many modern weapon packs (M4/AK/M249/sniper families, about $20–$100) [E]. At RTS camera distance the weapon is only a few pixels, so one consistent pack beats variety.

**Environments**
- **"MIDDLE EAST CITY" megapack** (Meshingun Studio + Dekogon, May 2026): 1,400+ assets, modular buildings with interiors, Nanite and Lumen ready. **$199** ($139 at launch) [V].
- Dekogon, Meshingun, Leartes and similar vendors sell European-town, Eastern-European and industrial kits for about $50–$250 each [E].
- **City Sample** (free, but **UE-only**) for a modern-city kit and the AnimToTexture crowd tech [V].

**Sound**
- **Sonniss GDC 2026 Game Audio Bundle:** about 7.5 GB, free, royalty-free and commercially usable [V]. Earlier yearly bundles are also still available.
- For weapons and vehicles: specialist libraries (Boom Library, Soundsnap, itch.io "Ultimate Weapon Sounds" bundles, Fab audio packs), about $50–$400 [E].

### 2.3 Quality and consistency concerns when mixing packs
- **Texel density** differs between packs (e.g. 512 vs 2048 px/m). You notice it when a tank sits next to a building.
- **Material response:** packs authored for different lighting setups (baked vs Lumen, ACES vs a different tonemapper) read differently. Damage and wear levels clash: a factory-new tank next to a dusty Megascans village looks wrong.
- **Scale and pivots:** some CGTrader and Unity models are in metres or inches, with odd pivot points and the wrong forward axis.
- **Skeletons:** soldier packs on UE4 Mannequin vs UE5 Manny vs a custom rig. Retargeting works, but finger, weapon-socket and IK-bone mismatches create work.
- **Technical readiness:** LODs, collision, Nanite suitability (skinned meshes have limited Nanite support), damage and destroyed variants, and turret/track rigs differ widely between packs.
- **Faction coverage gaps:** you will often find a US tank but no matching Russian IFV in the same art style. Map out the roster before you buy.

---

## 3. Characters

### 3.1 MetaHuman
- Since UE 5.6 (June 2025), MetaHuman licensing follows the UE EULA. It is **free for anyone under $1M/yr revenue**. Characters can be **used in other engines** (Unity, Godot) and sold on marketplaces. **They may not be used to train AI models**. Studios over $1M need UE seat licenses [V].
- **Fit for RTS:** MetaHumans are expensive. Grooms, a 9+ LOD face rig and high-resolution textures are built for close-ups. At RTS zoom a soldier is about 30–150 px tall, so the face is close to invisible.
- Use MetaHumans only for **briefing portraits, cutscenes, the commander or hero units, and an optional "zoom to soldier" camera**. Bake them down (no groom, lowest LODs, merged meshes) if they appear in the game world at all.

### 3.2 Modular soldier kits
Buy one modular kit per faction or "look family", with matching gear pieces. Combine pieces into a few dozen variants and **merge the skeletal meshes** (UE Mutable/Customizable Object, or Skeletal Mesh Merge) so each soldier costs one draw call.

### 3.3 How many characters, at what LOD
Rough guidance from RTS genre practice [E]:

| Need | Count | Budget |
|---|---|---|
| Distinct infantry archetypes per faction (rifleman, MG, AT, sniper, crew, officer, medic) | 6–10 | |
| Visual variants per faction (head, gear, camo) | 10–30 combinations | made from about 15–40 modular parts |
| Factions for a vertical slice / full game | 2 / 3–4 | |
| On-screen soldiers | 100–600 typical, 1,000+ in big battles | |
| LOD0 (close zoom) | | 20–40k tris, 2k textures |
| LOD1–2 (default RTS camera) | | 3–8k tris |
| LOD3+ / far | | 500–1.5k tris, or a **VAT static mesh / impostor** |

Vehicles: LOD0 about 50–150k tris (Nanite for static parts). Prepare separate destroyed meshes.

---

## 4. Animation

### 4.1 What the game needs
- **Squad level at RTS camera (most of the time):** idle (standing, crouched, prone), walk/run/sprint, transitions between stances, fire, reload, throw grenade, deaths and hit reactions, cover poses, mount/dismount vehicles. You can't see foot sliding or small IK errors at this distance, but **silhouette and timing are visible**.
- **Close zoom / cinematic camera:** motion-matched locomotion, vaulting, stealth takedowns, sniper aim and breath sway, cover peeks. Polish these only for a small set of "hero" actions.
- **Vehicles:** mostly procedural (turret aim, recoil, suspension, track UV scroll, rotor spin). Few authored animations are needed.

### 4.2 Sources

| Source | Status / price | Notes |
|---|---|---|
| **UE Game Animation Sample (GASP)** | Free on Fab. 500+ animations. UE 5.7 update added 400 new locomotion animations, Mover-plugin character, slide, smart objects [V] | Unarmed and civilian-style locomotion. Use it as the motion-matching framework and the base dataset, then layer rifle upper-body poses on top or add rifle locomotion data. |
| **MoCap Online — Military Rifle** | Pro: 390 animations, $149.99 (seen at $74.87 on sale). Basic: 88 animations, $44.99. Starter: $16.99. Formats: FBX/UE/Unity/Blender [V] | Standard license is royalty-free up to **1M end users or $1M revenue**. Larger projects need another license. **AI use needs a separate permit** [V]. Does not list prone or cover, so you need other packs for those. |
| **Kubold (Rifle Animset Pro, Cover Rifle Animset Pro, Rifle Crouch & Prone Pro)** | Fab and Unity Asset Store. Cover pack: 62 cover animations + 43 aim-offset poses [V]. About $40–$120 each [E] | A long-standing go-to for crouch, prone and cover. Check the target skeleton. |
| **Mixamo (Adobe)** | Still free with an Adobe ID. Royalty-free in commercial projects [V]. But: major outage June 2025, broken accounts page, reports of failing auto-rigging through Aug–Sept 2025 [V] | Do not depend on it. Download anything useful now and archive it. |
| **Rokoko Vision / Studio** | Studio Starter free (30 s/month of video mocap). Basic $10–12/mo (600 s). Plus $20–28/mo. Pro $50–70/mo [V]. Smartsuit Pro II about $2.5–3k [V] | Good for one-off custom moves (takedowns, vaulting) recorded with a webcam or phone. |
| **Move.ai** | Move One (single iPhone) about $15/mo. Pro pricing per minute or project [V, secondary source] | Better quality multi-camera markerless capture. Struggles with occlusion. |
| **Plask / DeepMotion** | Free tiers (about 60 s). Plask Pro about $30/mo [V] | Video-to-motion. Expect cleanup. |
| **Cascadeur** | Free for indies. Pro about $17/mo [V, secondary] | Physics-assisted keyframing. Very good for a non-animator polishing deaths, dives and vaults. |
| **AccuRIG / ActorCore (Reallusion)** | AccuRIG is a free auto-rigger. ActorCore motions have their own license [V] | A Mixamo-replacement rigging step for AI-generated or purchased static characters. |
| **Studio mocap** | Mid-tier studios about $1.5k–$3k per day, cleanup $75–150/h [V] | One day of a session with a military-trained performer could cover all custom needs (a later-phase option). |

### 4.3 Retargeting
- Standardise on the **UE5 Manny/Quinn skeleton**. Use **IK Rig + IK Retargeter** (with batch retarget in 5.4+) to bring MoCap Online, Kubold, Mixamo and GASP data onto it.
- Set up weapon-hold IK (left-hand IK to a weapon socket) once, and reuse it everywhere. This removes most mismatches between packs.

### 4.4 Animation LOD and crowds
- **Full skeletal + Anim BP with motion matching:** close zoom, selected units only (about 10–30).
- **Skeletal with simplified Anim BP, Update Rate Optimisation (URO), animation budget allocator, no IK:** default RTS view (about 100–400).
- **Vertex Animation Textures (VAT) on instanced static meshes:** far LODs and large battles (1,000+). UE ships the **AnimToTexture** plugin (from City Sample, UE 5.1+). Use 16-bit textures to avoid choppy motion. You lose sockets, so attach weapons via vertex/bone-texture or bake them in [V]. Several Fab products extend this (GPU crowd renderers, vertex animation toolkits).
- **Mass Entity (UE)** pairs naturally with VAT crowds. Switch representation by distance: Mass ISM/VAT far, skeletal actor near.

---

## 5. AI-generated 3D assets

**Current state (late 2026):**
- **Rodin/Hyper3D:** generally rated the most production-usable. Quad topology options and full PBR maps. Auto-rigging was still "coming soon" in reviews.
- **Tripo:** quad topology and auto-rigging, from about $12/mo.
- **Meshy:** fastest iteration and has an animation library. Topology often needs cleanup. Pro about $20/mo.
- **Hunyuan3D 2.x / 3.x and TRELLIS 2:** open weights, self-hostable [V, partly vendor-sourced comparisons].
- **Quality verdict:** good for **organic clutter and props** (sandbags, crates, rubble, furniture, market goods, debris, statues). Often fine at RTS distance.
- **Weak at hard-surface hero assets.** Tanks and helicopters need correct symmetry, clean bevels, separable turret, tracks, rotors and wheels, and destruction states. **Rigged soldiers** with gear need clean deformation. Expect to rebuild topology, re-UV or kit-bash by hand.
- **Licensing to check per tool:**
  - **Meshy:** paid plans give private ownership. **Free-plan outputs are CC BY 4.0 and require attribution** [V].
  - **Hunyuan3D:** the community license **excludes the EU, UK and South Korea** (use there is unlicensed) and needs a separate license above 1M MAU [V]. That rules it out for a game sold worldwide unless Tencent grants a commercial license.
  - **Fab and Unity terms:** Unity Asset Store bans using assets as AI inputs or for training without consent. Fab assets carry per-listing AI flags. MoCap Online needs an AI permit. **MetaHuman bans AI training.** Megascans now allows it [V]. *Do not feed purchased assets into AI tools (e.g. image-to-3D using a bought model's renders as input) unless the license allows it.*
  - **Copyright:** in the US, purely AI-generated output may have weak or no copyright protection. Human editing and arrangement help. Not legal advice.
- **Steam disclosure (rewritten Jan 2026):** you must disclose AI-generated content that ships in the game or appears on the store page or in marketing, plus any content generated live during play. AI *tools* used behind the scenes (code assistants and similar) do not need disclosure [V]. A disclosure label may reduce goodwill with some players of the military-sim audience.

**Recommendation:** limit AI generation to background props and texture/decal ideation, and disclose it on Steam. Do not use it for units.

---

## 6. Legal & naming (not legal advice)

**Case law and practice:**
- **AM General v. Activision (S.D.N.Y. 2020):** Call of Duty's Humvees were protected under the *Rogers* test. Realism was artistically relevant, and there was no explicitly misleading statement. Survey evidence of some confusion was not enough [V]. ***Saber v. Oovee* (2022)** reached a similar result for a real tractor in a game [V].
- **Textron (Bell) v. EA (Battlefield 3, 2012–13):** EA sued pre-emptively on First Amendment grounds. The court refused to dismiss Textron's claims early, and the case **settled confidentially** [V]. In 2013 EA stopped paying gun-maker licenses but kept depicting real guns [V]. Expect big manufacturers to send letters even if the law may favour the game.
- ***Jack Daniel's v. VIP Products* (US Supreme Court 2023):** *Rogers* protection does **not** apply when a mark is used as a source identifier (as your own branding). Lower courts have since narrowed *Rogers* further [V]. If "Black Hawk" or "Abrams" sits in your title, logo, store capsule or merch, you probably fall outside *Rogers*.
- **Trademarks are real and broad.** Sikorsky's "BLACK HAWK" registration covers toys, handheld video game units, model kits and more [V]. Lockheed Martin says it owns aircraft and vehicle names *and weapon-system designators* for its products. It runs a licensing programme through Equity Management Inc. [V]. Other defence firms (General Dynamics, BAE, Boeing, Textron) have similar programmes [E].
- **Outside the US** (EU/UK), there is no *Rogers* test. Trademark defences (descriptive or referential use, due cause) apply but are less predictable [E].

**What comparable games do [E, general industry knowledge]:**
- **Eugen's WARNO/Wargame and Broken Arrow:** use real designations (M1A1, T-80U, UH-60A), no manufacturer logos, no licensing banners. These are niche titles that have not been publicly sued.
- **Arma (Bohemia):** has used fictionalised names and invented variants for some hardware, partly for licensing reasons.
- **AAA (CoD, Battlefield):** a mix of licensing, renaming (guns with fictional names in modern CoD) and First Amendment defence.

**Recommended policy for this project:**
1. Use **military designations and NATO reporting style** (e.g. "M1A2 SEP", "T-90M", "BMP-3", "UH-60M"). Avoid company names and trade names like "Black Hawk" and "Abrams" in UI. If you want flavour, use in-world nicknames or fictional unit callsigns.
2. **No manufacturer logos, badges or brand markings** on models. Remove them from purchased models (the Rng3r pack already ships without logos) [V].
3. Keep **real names out of the game title, logo, capsule art, trailers' thumbnails and merchandise.** Add a standard disclaimer: no affiliation or endorsement; names used for descriptive purposes.
4. **Fallback plan:** keep unit names in a data table. You can then switch to "fictional analogue" names (e.g. "M-series MBT", "UH-6 Hawkeye") in one patch if a cease-and-desist arrives.
5. **Weapons:** use generic designations (M4 → "M4-pattern carbine" or just "Carbine"). Avoid brand names like Colt, Magpul, Glock and Barrett.
6. **Real locations:** real geography and city names are generally fine in fiction. Avoid trademarked landmarks used as branding, recognisable private buildings with distinctive protected designs, and real living people. Be careful with depictions of ongoing real-world conflicts. That is a platform and ratings sensitivity (and in some countries a legal issue), not trademark. Fictional or composite countries (WARNO-style "what-if" scenarios) reduce risk.
7. **Military insignia:** some national insignia and unit emblems are protected (for example, US DoD marks require permission for commercial use) [E]. Use generic or fictional unit patches.

---

## 7. Art consistency approach for a solo dev

1. **Pick ecosystems first, assets second.** One vehicle vendor (e.g. EVOLVE or a single CGTrader artist who covers several factions). One soldier kit family. One rifle-animation family (MoCap Online *or* Kubold) on the Manny skeleton. Megascans for everything natural. One building-kit vendor per biome.
2. **Write a one-page style guide** covering:
   - target era and theatre
   - colour palette per faction
   - camo set
   - wear and dirt level ("campaign-worn, dusty")
   - texel density target (e.g. 512 px/m for vehicles and buildings at RTS view, 1024 px/m for close-up props)
   - roughness range
   - no logos
3. **Fixed scale and conventions:** UE units in cm, 1 unit = 1 cm. Real-world scale for everything. +X forward, Z up. Consistent pivots (vehicle at ground centre, building at a ground-floor corner on a 50 cm grid). Prefer *true* scale even though some RTS games exaggerate infantry scale (about 1.2–1.5×) for readability; decide this early and apply it globally.
4. **Unify materials:** run all purchased content through your own **master materials**. These hold faction tint, camo masks, dirt/dust overlays (shared Megascans dirt), wetness and a burn/destruction layer. That one step hides most of the mismatch between packs.
5. **Unified lighting and post:** one Lumen setup, one exposure and tonemapper, a shared colour-grading LUT, and atmospheric haze. Readability at RTS height counts for more than detail.
6. **Readability rules:** faction outline/decal colours, a consistent unit silhouette per class, and UI-driven identification (WARNO relies heavily on icons and labels).
7. **Evaluate before buying:** request or inspect wireframes and texture sets. Test one asset per vendor in a "lineup scene" (tank, soldier, building, tree side by side under the game's lighting) before committing.
8. **Track licenses:** a simple spreadsheet listing asset, source, license, tier (Personal/Pro), AI flag, attribution needed, and engine restrictions. As a data engineer you can keep this as a table in the repo.

---

## 8. Budget estimates (USD, rough)

**Vertical slice** (2 factions, 1 map, about 10 unit types):

| Item | Low | High |
|---|---|---|
| Megascans, GASP, MetaHuman, City Sample, Sonniss | 0 | 0 |
| Vehicle packs (tank, IFV, truck, helo ×2 factions) | 300 | 1,000 |
| Soldier kits (2 factions) + weapons | 150 | 500 |
| Rifle / cover / prone animation packs | 150 | 400 |
| Environment kit (1 biome) | 100 | 300 |
| SFX packs (weapons, vehicles, ambience) | 100 | 400 |
| Tools (Rokoko or Move subscription for 2–3 months, Cascadeur, an AI-prop tool) | 100 | 400 |
| Small freelance fixes (rig/LOD/retarget) | 500 | 1,500 |
| **Total** | **~1,400** | **~4,500** |

**Full game** (3–4 factions, 40–80 unit types, 3–4 biomes):

| Item | Low | High |
|---|---|---|
| Vehicles and aircraft (purchased) | 2,000 | 6,000 |
| Infantry kits and weapons | 600 | 2,000 |
| Animation packs + capture tools | 600 | 2,500 |
| Environment kits | 600 | 2,500 |
| Audio (SFX libraries; music licensing or a composer is extra) | 500 | 3,000 |
| Optional studio mocap day plus cleanup | 0 | 5,000 |
| Freelance custom vehicles (to fill missing factions/units), about $500–$2,500 each | 5,000 | 30,000 |
| Freelance tech art (LODs, destruction, VAT, master materials) | 2,000 | 10,000 |
| Legal review (trademark/naming clearance before launch) | 1,000 | 5,000 |
| **Total** | **~12,000** | **~66,000** |

Notes:
- Fab Professional-tier pricing applies once revenue exceeds $100k/yr. Budget for upgrading key licenses.
- UE royalty is 5% of gross revenue above $1M. It is 3.5% if the game also launches on the Epic Games Store on day one [V].

---

## 9. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Visual inconsistency from mixed packs | High | High | §7: fewer vendors, master materials, lineup tests |
| Faction/unit gaps (no matching IFV in the same style) | High | Medium | Plan the roster from what is available; freelance budget |
| Mixamo or any free service vanishing | Medium | Low–Medium | Archive downloads; standardise on Manny with paid packs |
| Infantry animation coverage (prone/cover/vault/takedowns) | Medium | Medium | Kubold + MoCap Online + Rokoko/Move for custom moves; Cascadeur for polish |
| RTS performance with hundreds of skinned soldiers | Medium | High | Anim LOD/URO, VAT + Mass for far units; prototype early |
| Trademark letter from a defence contractor | Low–Medium | Medium | Designations only, no logos or branding; data-table renaming fallback; disclaimer |
| License breach (UE-only content in Unity, AI use of restricted assets, Personal tier past $100k, CC-BY attribution missed) | Medium | Medium | License register; keep engine choice stable |
| AI-asset backlash or uncertain copyright | Medium | Low–Medium | Props only; Steam disclosure; human edits |
| Sensitive real-world conflict depiction | Low–Medium | Medium | Fictional or what-if scenarios |
| Vendor abandons pack / no UE version updates | Medium | Low | Prefer active vendors; you own the files once bought |

---

## 10. Sources

**Marketplaces & licensing**
- Fab licenses and pricing (Epic docs): https://dev.epicgames.com/documentation/fab/licenses-and-pricing-in-fab
- Fab AI info page: https://www.fab.com/o/ai-info
- CG Channel – Megascans free again (Nov 2026): https://cgchannel.com/2026/11/epic-has-made-megascans-free-again-for-good-this-time
- Digital Production – Megascans free again: https://digitalproduction.com/2026/11/13/quixel-megascans-free-again
- Forum – UE-Only content licensing on Fab: https://forums.unrealengine.com/t/fab-ue-only-content-licensing/2082870
- Unity Asset Store Terms/EULA: https://unity.com/legal/as-terms
- Epic royalty / Launch Everywhere (PocketGamer.biz): https://www.pocketgamer.biz/unreal-engine-royalty-fee-reducing-to-35-for-games-landing-on-epic-games-store-on-launch-day
- UE license: https://www.unrealengine.com/license

**Packs**
- EVOLVE Military Vehicles Modern Pack: https://www.fab.com/listings/cf8f774b-303e-4440-af65-f6d09bcdb09e
- Rng3r US Military Vehicle Pack 1: https://forums.unrealengine.com/t/rng3r-us-military-vehicle-pack-1/2840763
- Modular Soldier Pack: https://docs.unrealengine.com/marketplace/en-US/product/modular-soldier-pack
- Modular AAA US Soldier (CGTrader): https://www.cgtrader.com/3d-models/military/military-character/modular-aaa-soldier-pack
- UH-60 examples: https://www.cgtrader.com/3d-models/aircraft/helicopter/helicopter-uh-60-blackhawk ; https://marketplace.unity.com/packages/audio/sound-fx/uh-60-black-hawk-helicopter-sound-system-flight-model-283781
- Meshingun/Dekogon Middle East City: https://forums.unrealengine.com/t/meshingun-studio-middle-east/2724691
- Kubold Cover Animset Pro (Fab): https://www.fab.com/listings/f9e9fbcb-0f07-49a0-8c06-80b18eba0e90
- Sonniss GDC 2026 bundle: https://bedroomproducersblog.com/2026/03/16/sonniss-gdc-2026-bundle/

**Characters & animation**
- MetaHuman licensing changes (CG Channel, June 2025): https://www.cgchannel.com/2025/06/you-can-now-sell-metahumans-or-use-them-in-unity-or-godot/
- MetaHuman license: https://www.metahuman.com/license
- GASP 5.7 update: https://www.unrealengine.com/en-US/tech-blog/explore-the-updates-to-the-game-animation-sample-project-in-ue-5-7
- GASP original (500+ animations): https://www.unrealengine.com/en-US/blog/game-animation-sample
- MoCap Online Rifle pack: https://mocaponline.com/products/rifle
- MoCap Online – cost of mocap 2026: https://mocaponline.com/blogs/mocap-news/motion-capture-cost-guide
- Mixamo outage thread (Adobe community): https://community.adobe.com/questions-696/mixamo-is-not-end-of-life-it-s-broken-and-fixable-589870
- Mixamo and alternatives 2026 (Cinevva): https://app.cinevva.com/guides/free-character-animations-rigging
- Rokoko pricing: https://rokoko.com/pricing/
- AI mocap tools 2026 overview: https://www.youngju.dev/blog/culture/2026-05-16-ai-motion-capture-animation-2026-move-ai-cascadeur-deepmotion-wonder-studio-rokoko-plask-animatediff-runway-deep-dive.en
- AnimToTexture VAT tutorial: https://forums.unrealengine.com/t/community-tutorial-animtotexture-plugin-how-to-use-it-to-make-vertex-animation-textures-for-crowds/746648

**AI generation**
- AI 3D generator comparison 2026 (Indie Hackers, promotional): https://www.indiehackers.com/post/best-ai-3d-model-generator-in-2026-i-tested-9-of-the-best-and-here-is-what-i-found-70ecab1a0a
- Meshy plans: https://help.meshy.ai/en/articles/12062933-meshy-pricing-plans-free-pro-studio-enterprise
- Meshy ownership (free = CC BY 4.0): https://help.meshy.ai/en/articles/10137554-what-is-the-ownership-of-the-generated-models
- Hunyuan3D license terms: https://deepwiki.com/Tencent/Hunyuan3D-2/9-license-and-terms ; https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE
- Steam AI disclosure rewrite (VGC, Jan 2026): https://www.videogameschronicle.com/news/valve-has-significantly-rewritten-steams-rules-for-how-developers-much-disclose-ai-use

**Legal**
- Osgoode IP – games and real vehicles (AM General, Saber v Oovee): https://www.yorku.ca/osgoode/iposgoode/?p=40269
- PC Gamer – Humvee ruling: https://www.pcgamer.com/judge-rules-that-call-of-duty-can-have-humvees-in-it-because-games-are-art
- Kotaku – EA/Textron settlement: https://kotaku.com/ea-ends-first-amendment-claim-to-use-real-world-helicop-1159651214
- Engadget – EA drops gun licensing (2013): https://www.engadget.com/2013/05/08/ea-kills-licensing-deals-with-gun-makers-keeps-those-guns-in-ga/
- Dorsey – Rogers after Jack Daniel's: https://www.dorsey.com/intellectual-property/blog-the-tmca/is-the-art-of-parody-dead-implications-of-scotus-jack-daniels-opinion-a-year-later
- Lockheed Martin licensing info: https://www.lockheedmartin.com/en-us/contact/licensing-information.html
- BLACK HAWK trademark (Sikorsky) record: https://markinton.com/trademark/black-hawk-78221812
- Broken Arrow (Steam): https://store.steampowered.com/app/1604270/Broken_Arrow
