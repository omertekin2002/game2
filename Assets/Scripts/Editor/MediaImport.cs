using UnityEditor;
using UnityEngine;

namespace TowerWar.EditorTools
{
    /// <summary>Import rules for interface art, the app icon and audio, so replacing a file never needs manual settings.</summary>
    public class MediaImport : AssetPostprocessor
    {
        const string Ui = "Assets/Resources/UI/", Audio = "Assets/Resources/Audio/";
        /// <summary>Plates stretch between borders this wide.</summary>
        const int Border = 44;

        public override uint GetVersion() => 3;

        void OnPreprocessTexture()
        {
            var t = (TextureImporter)assetImporter;
            if (assetPath == ProjectSetup.IconPath)
            {
                t.textureType = TextureImporterType.Default; t.mipmapEnabled = false; t.npotScale = TextureImporterNPOTScale.None;
                t.alphaSource = TextureImporterAlphaSource.None; t.textureCompression = TextureImporterCompression.Uncompressed; t.maxTextureSize = 1024;
                return;
            }
            if (!assetPath.StartsWith(Ui)) return;
            string name = System.IO.Path.GetFileNameWithoutExtension(assetPath);
            bool plate = name.StartsWith("Panel") || name == "Button" || name == "Badge";
            t.textureType = TextureImporterType.Sprite; t.spriteImportMode = SpriteImportMode.Single; t.spritePixelsPerUnit = 100;
            var s = new TextureImporterSettings(); t.ReadTextureSettings(s);
            s.spriteMeshType = SpriteMeshType.FullRect; s.spriteAlignment = (int)SpriteAlignment.Center; s.spriteGenerateFallbackPhysicsOutline = false;
            s.spriteBorder = plate ? Vector4.one * Border : Vector4.zero; t.SetTextureSettings(s);
            t.alphaIsTransparency = true; t.mipmapEnabled = false; t.wrapMode = TextureWrapMode.Clamp; t.filterMode = FilterMode.Bilinear;
            t.npotScale = TextureImporterNPOTScale.None; t.isReadable = false; t.maxTextureSize = 2048;
            t.textureCompression = TextureImporterCompression.CompressedHQ;
        }

        void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(Audio)) return;
            var a = (AudioImporter)assetImporter; bool music = assetPath.EndsWith(".ogg");
            var s = a.defaultSampleSettings; s.compressionFormat = AudioCompressionFormat.Vorbis;
            // Music is decoded from storage while it plays; effects are unpacked once so that they start without delay.
            s.loadType = music ? AudioClipLoadType.Streaming : AudioClipLoadType.DecompressOnLoad;
            s.quality = music ? 0.55f : 0.8f; s.preloadAudioData = !music; s.sampleRateSetting = AudioSampleRateSetting.PreserveSampleRate;
            a.defaultSampleSettings = s; a.forceToMono = !music; a.loadInBackground = music;
        }
    }
}
