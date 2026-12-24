# Keepfall

A portrait mobile tower-war game made with Unity 6 (6000.7.1f1, URP). Your towers are blue. Charge at grey and enemy
towers, take them over, and conquer the map.

## Play

Open the project in Unity, open `Assets/Scenes/Main.unity`, set the Game view to a portrait size and press Play.

- **Drag** from a blue tower to another tower to charge. Troops keep flowing until you cut the path.
- **Swipe** across a path to cut it. A tower with no charges grows instead.
- **Size matters:** 10+ troops allow 2 charges and 30+ allow 3, and bigger towers also produce faster.
- **Rush** doubles production for six seconds. It charges over time and with every capture.

| Tower | Effect |
| --- | --- |
| Normal | Standard production |
| Barracks (gabled roof, flag) | 1.5x production |
| Fortress (square, corner turrets) | Takes half damage |
| Cannon | Shoots nearby enemy troops |

## Code

- `Assets/Scripts/Sim`: the rules, enemy AI and level generator, with no Unity dependency.
- `Assets/Scripts/Game`: rendering, input, UI, sound and saving. Meshes, sounds and UI shapes are generated in code.
- `Assets/Scripts/Editor`: *Keepfall > Set Up Project* recreates the scene and player settings; *Keepfall > Rebuild
  Level Seeds* re-picks the layouts and star times for levels 4-100. Run it after changing the rules or the AI.
- `Assets/Tests/EditMode`: rule tests, plus a bot that must be able to win each of the first 100 levels.

The font is Lilita One (SIL Open Font License, see `Assets/Resources/Fonts`).
