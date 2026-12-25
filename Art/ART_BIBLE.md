# Keepfall art guide

Keepfall is a portrait mobile tower-war game. Towers sit on a board; streams of soldiers run between them. The look is
**premium stylised toy-like 3D**, in the league of Clash Royale or Kingdom Rush: chunky forms, bold silhouettes, bevelled
edges, rich clean colour, a few well-placed details. Not realistic, not low-effort low-poly, never noisy.

## What the player sees
- Fixed camera above the board, looking down at **63 degrees**, 32 degree FOV. Roofs and tops matter most, then the
  front (-Y) faces. Backs and undersides are never seen, so spend nothing on them.
- An iPhone shows a tower about 80 pt wide and a soldier about 25 pt tall. **Judge work at that size**: shrink your
  render until a tower is 100 px wide. If you cannot tell the type, tier and faction in half a second, redesign it.
- Sunlight comes from the right front. The engine adds shadows, rim light, wind sway and glow.

## Technical contract (verified; do not change it)
- Everything is a Python script using `Art/kf.py` (read it first; it is short), run with `Art/kfrun Art/<dir>/<x>.py`.
  Always start with `import sys, os; sys.path.insert(0, <Art directory>); from kf import *; reset()`.
- No textures and no materials. Paint lives in vertex colours; alpha is the **faction mask**. Towers, soldiers and flags
  are recoloured at runtime: neutral grey, blue, red, gold, purple. Preview at least neutral, blue and gold.
- UV.x is wind sway (0-1), UV.y is glow (0-1). `kf` handles both.
- Units: X right, Y away from the camera, Z up. Origin at ground centre.
- Finish every mesh with `ao()` once, then `export()`. Mesh names must match the tables below exactly.
- Model with real geometry and `gradient()`; avoid thin parts under 0.02 units, coplanar overlaps (z-fighting) and gaps.
- If `kf.py` lacks something, write the helper in your own script. Do not edit `kf.py`: others are using it.
- Only write in your own files. **Never open or drive Unity, never run git commands, never touch other agents' files.**
  Only the engine agent uses Unity.
- Preview with `preview()` into a subfolder named after your task and **look at the images with the Read tool**. Iterate
  at least four times. Be your own harshest art director: compare against real top-grossing mobile games.

## Towers: `Models/Towers/<Kind>_T<1-4>.fbx`, main mesh named `Body`
Start from `plinth(tier)`. Footprint radius at most 0.72 (roof overhang up to 0.78). Total height including roof but not
flagpole: T1 about 1.35, T2 1.75, T3 2.2, T4 2.6. Budget 2,500 / 3,500 / 5,000 / 7,000 triangles.
A troop counter floats above the tower, so keep the top centre a clean shape.
Tier is troop strength and must be obvious at a glance through **silhouette**, not detail: T1 small and humble (timber
accents), T2 taller and sturdier stone, T3 grand with extra turrets or wings and a gold trim, T4 majestic, the fully
grown version, with a crown-like gold top feature. Each tier must clearly be the same building grown up.
At least 35% of the area seen from above must be faction coloured (mask 1), mostly roofs, plus banners.

| Kind | Role | Silhouette |
| --- | --- | --- |
| `Keep` | standard | round tower, conical tiled roof, ring of battlements |
| `Barracks` | fast production | long gabled hall, training yard props, weapon rack, big banner |
| `Fortress` | half damage, trains knights | massive square castle, four corner turrets, thick walls, portcullis |
| `Cannon` | shoots enemies, trains archers | open round platform with a huge cannon |
| `Stable` | trains cavalry | broad barn with a horseshoe emblem, hay, fence, open doors |
| `Mage` | slows enemies, trains mages | slender twisted spire with a floating glowing crystal |

`Cannon` files hold a second mesh `Turret` (barrel and mount) modelled at the origin axis, pointing to -Y, which the
engine rotates about the vertical axis. `Mage` files hold a second mesh `Spin` (crystal and orbiting shards) which slowly
rotates about the vertical axis. Both are placed at the tower origin, already at their final height.

## Units: `Models/Units/<Kind>.fbx`
Meshes `Run_00` to `Run_15` (one perfect 16-frame loop), `Idle` (standing guard) and `Fall` (knocked back, limbs flung,
still upright-ish; the engine tumbles it). Facing **+Y** (the direction of travel). Feet touch Z = 0 at contact.
Chunky heroic proportions, height about 0.78 without weapon or plume: big head and helmet (about 0.28), broad shoulders,
short sturdy legs, big hands, big boots, oversized weapon. Seen from above, the helmet, shoulders, weapon and shield do
the talking, so give each unit an unmistakable top silhouette. 900 to 1,500 triangles per frame (cavalry 2,200).
At least half of the unit must be faction coloured (tunic, cape, shield face, plume); armour is bright metal.
Real running: two steps per loop, opposed arms and legs, knee and elbow bends, body bob, lean, cape and plume follow-through.

| Kind | Gear |
| --- | --- |
| `Swordsman` | round shield, broad sword, open helmet with small plume |
| `Spearman` | long spear, tall kite shield, conical helm |
| `Knight` | full plate, tower shield, huge mace or greatsword, wide, heavy stomp |
| `Archer` | hood, longbow in hand, quiver with fletched arrows |
| `Cavalry` | armoured horse with caparison, rider with lance |
| `Mage` | big pointed hat, robe, staff with a glowing crystal |

## Environments: `Models/Env/<Theme>.fbx`
Meshes: `Ground` (board plus all scenery), `Water` (optional flat surfaces, painted; the engine animates it), and
obstacles `Rock_A`, `Rock_B`, `Rock_C` (each at the origin, footprint radius exactly 1.0, height 1.4 to 2.0, faction mask 0).
- The playfield is X -4.5 to 4.5, Y -6.9 to 6.9, top surface exactly Z = 0, flat, **calm and low contrast** so towers and
  soldiers pop. Subtle tonal patches or tiles are fine; nothing may stand on it. Paint it lighter than the surroundings.
- Give the board a beautiful edge (cliff, wall, carved rim, stream bank) and a rich diorama around it. Scenery may start at
  |X| > 5.0 or |Y| > 7.4 and must stay under Z = 0.6 in front of the board (Y < -7.4). Behind the board (Y > 7.4) the HUD
  overlaps, so keep it handsome but quiet. Phones see X -5 to 5 at the front and -7 to 7 at the back, Y -11 to 14; tablets see
  X -13 to 13. Cover X -16 to 16, Y -16 to 24 with no visible void. Put the best work within X -7 to 7.
- Budget 45,000 triangles for `Ground`, 1,200 per rock. Never use faction blue, red, gold or purple as large flat areas.

| Theme | Mood |
| --- | --- |
| `Greenmarch` | lush meadow, round leafy trees, river, wooden bridge, windmill, wildflowers |
| `DuneReach` | warm sandstone, palms, oasis, half-buried ruins, tents |
| `Frosthold` | snow, pines, frozen lake, ice crystals, warm-lit cabins |
| `Emberfall` | basalt cliffs, glowing lava streams, charred trees, dark towers |
| `BlossomVale` | cherry blossoms, stone lanterns, koi pond, red arch bridge, small shrine |
