using UnrealBuildTool;
using System.Collections.Generic;

public class ARPoolUnrealEditorTarget : TargetRules
{
    public ARPoolUnrealEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V2;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_3;
        ExtraModuleNames.Add("ARPoolUnreal");
    }
}
