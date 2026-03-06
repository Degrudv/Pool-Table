using UnrealBuildTool;

public class ARPoolBridge : ModuleRules
{
    public ARPoolBridge(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(new string[]
        {
            "Core",
            "CoreUObject",
            "Engine",
            "InputCore",
            "Json",
            "JsonUtilities",
            "Networking",
            "Sockets",
            "Niagara",
            "UMG"
        });
    }
}
