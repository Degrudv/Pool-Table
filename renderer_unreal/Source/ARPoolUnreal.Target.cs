using UnrealBuildTool;
using System.Collections.Generic;

public class ARPoolUnrealTarget : TargetRules
{
    public ARPoolUnrealTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V2;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_3;
        ExtraModuleNames.Add("ARPoolUnreal");
    }
}
