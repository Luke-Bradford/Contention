# 12. Player orders: what other games and doctrine do (#115)

Background for `docs/design/orders.md`. Sources are player-facing manuals, guides and forum consensus for
the games (no official design notes found), and doctrine terms for fire control. Game facts below are
what those sources describe; treat details (exact speeds, damage numbers) as community consensus, not
official figures.

## 1. Movement modes
| Game | Modes | What they trade |
| --- | --- | --- |
| Combat Mission (Battlefront) | Move, Quick, Fast, Hunt, Slow (crawl), Assault | Speed against fatigue, spotting and firing. Fast is a sprint that puts movement before shooting; Hunt is a cautious advance that **stops when it makes contact** so the squad can engage; Slow is a prone crawl. A player test put Fast at about 200 m a minute and Move at about 80 m on flat ground. |
| Close Combat (Atomic/Microsoft) | Move, Move Fast, Sneak | Same shape: fast but exposed, normal, slow and hidden. |
| Company of Heroes (Relic) | Move; Retreat (a separate order) | No pace choice; tactical choice comes from cover and retreat instead. |

**Taken:** three paces, not six. Normal, **Fast** (sprint, no shooting on the move) and **Careful** (half
speed, harder to see, halts on contact: CM's Hunt). Fatigue is left out of M1 (no stamina model yet), so
Fast's cost is that the squad cannot shoot back while it runs and is easier to spot.

## 2. Fire control
Military fire-control terms (NATO brevity, used by ground units in the same sense):
- **Weapons free:** engage any target not positively identified as friendly.
- **Weapons tight:** engage only targets positively identified as hostile.
- **Weapons hold:** fire only in self-defence or on order.

RTS games turn these into a per-unit stance: fire at will (default), return fire (shoot only at units
that shoot at you), hold fire (stay hidden, e.g. an ambush). In our model positive ID is already the
spotting rule (combat.md §2), so "tight" adds nothing; we use **fire at will / return fire / hold fire**.
Hold fire has a real payoff here because firing is what reveals a hidden squad (combat.md §2.1: firing
posture × 2.0).

## 3. Retreat
Company of Heroes: a Retreat order sends the squad straight back to base at speed; guides describe it
taking reduced incoming accuracy on the way, and once given it cannot be undone. Players also "soft
retreat" with a normal move. It is the main tool for saving a squad that is losing a fight.

**Taken:** a **Fall back** order: run 50 m directly away from the threat, at Fast pace, not shooting, and
not slowed by suppression. No base (map 01 has none yet), no damage reduction: the protection is
distance and getting out of the beaten zone. It is also the rule broken squads follow on their own
(combat.md §4.4), so one behaviour, two triggers.

## 4. Broken units and control
- Close Combat and Combat Mission: units whose morale breaks stop obeying until they recover. Realistic,
  and a known source of player frustration when the unit ignores a click with no visible reason.
- Company of Heroes: no broken state; the player decides when to retreat.

Our middle ground (orders.md §6): a broken squad keeps running and does not shoot, but the player may
**steer** where it runs (a move away from the threat, or Fall back). Orders that would turn it back into
the fight are refused, and the refusal is shown on screen.

## 5. Queued orders
Most RTS games queue waypoints with Shift + right click. It needs a per-squad list of orders in sim
state and UI to show it; not needed to make the grey-box playable. Deferred (orders.md §8).

## Sources
- Combat Mission wiki, Move command: https://combatmission.fandom.com/wiki/Move_command?oldid=4433
- Battlefront forum, infantry movement rates: https://community.battlefront.com/topic/125977-infantry-movement-rates/
- Battlefront forum, Hunt and taking fire: https://community.battlefront.com/topic/140119-huntmove-command-and-taking-fire/
- Close Combat manual, Move and Move Fast: https://www.manualsdir.com/manuals/124140/microsoft-close-combat.html?page=41
- Company of Heroes 2 unit control (Prima): https://primagames.com/eguides/company-of-heroes-2-eguide/advanced-tactics/unit-control
- Company of Heroes 2 movement and retreat: https://segmentnext.com/company-of-heroes-2-how-to-control-units-movement-retreat-and-formations
- Weapons tight / hold / free (Wikipedia): https://en.wikipedia.org/wiki/Weapons_Tight
