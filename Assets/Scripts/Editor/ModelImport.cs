using UnityEditor;
using UnityEngine;

namespace TowerWar.EditorTools
{
    /// <summary>Import rules for the models that the scripts in Art/ export: exact paint and normals, no materials.</summary>
    public class ModelImport : AssetPostprocessor
    {
        void OnPreprocessModel()
        {
            if (!assetPath.StartsWith("Assets/Resources/Models/")) return;
            var m = (ModelImporter)assetImporter;
            m.materialImportMode = ModelImporterMaterialImportMode.None; m.animationType = ModelImporterAnimationType.None;
            m.importAnimation = false; m.importCameras = false; m.importLights = false; m.importBlendShapes = false;
            m.importNormals = ModelImporterNormals.Import; m.importTangents = ModelImporterTangents.None;
            m.weldVertices = true; m.optimizeMeshVertices = true; m.optimizeMeshPolygons = true; m.isReadable = false;
            m.indexFormat = ModelImporterIndexFormat.Auto; m.bakeAxisConversion = false; m.useFileScale = true;
        }
    }
}
