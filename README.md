# Keepfall

A portrait mobile tower-war game made with Unity 6 (6000.7.1f1, URP). Your towers are blue. Charge at grey and enemy
towers, take them over, and conquer the map.

## Play

Open the project in Unity, open `Assets/Scenes/Main.unity`, set the Game view to a portrait size and press Play.

- **Drag** from a blue tower to another tower to charge. Troops keep flowing until you cut the path.
- **Swipe** across a path to cut it. A tower with no charges grows instead.
- **Size matters:** 10+ troops allow 2 charges and 30+ allow 3, and bigger towers also produce faster. A tower keeps
  its size until it is 2 troops below the threshold.
- **Rush** doubles production for six seconds. It charges over time and with every capture.
- **Final push:** a side that holds three quarters of all troops for a while charges faster and faster, up to twice the
  normal rate, so a decided battle ends quickly. The same goes for the enemy.

| Tower | Trains | Effect |
| --- | --- | --- |
| Normal | Swordsmen | Standard production |
| Barracks (long hall, banner) | Spearmen | Charges train 5% faster; idle growth is normal |
| Fortress (square, corner turrets) | Knights | Takes half damage once somebody owns it. Knights are trained at half speed but count as two troops |
| Cannon | Archers | Shoots nearby enemy troops every 3 seconds |
| Stable (barn, from level 16) | Cavalry | Rides 1.5x faster; charges train 3% faster |
| Mage (spire, from level 22) | Mages | Halves the speed of enemy troops nearby and slows training in enemy towers nearby by 40% |

Towers change shape and widen at 10, 30 and 60 troops.

## Code

- `Assets/Scripts/Sim`: the rules, enemy AI and level generator, with no Unity dependency.
- `Assets/Scripts/Game`: rendering, input, UI, sound and saving. Models are
  loaded from `Assets/Resources/Models` by the names in `Art/ART_BIBLE.md`; a mesh built in code replaces any missing one.
- `Assets/Shaders`: `Toon` for everything solid and `Water` for water and lava, both lit by `Keepfall.hlsl`.
- `Assets/Plugins/iOS`: haptics. Editor and development builds also log frame statistics every ten seconds of battle.
- `Assets/Scripts/Editor`: *Keepfall > Set Up Project* recreates the scene and player settings; *Keepfall > Rebuild
  Level Seeds* re-picks the layouts and star times for levels 4-100 and blocks the editor for around a quarter of an
  hour. Run it after changing the rules or the AI. `Trials.cs` plays the bot battles behind it and has no Unity dependency.
- `Assets/Tests/EditMode`: rule tests, the balance of each building on mirrored maps (`Logs/balance.txt`), and bots that
  check that every level can be won, that idling loses, and that the difficulty rises steadily (`Logs/levels.txt`).

The font is Lilita One (SIL Open Font License, see `Assets/Resources/Fonts`).
