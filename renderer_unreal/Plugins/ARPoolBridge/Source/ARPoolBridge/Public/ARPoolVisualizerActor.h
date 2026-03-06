#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ARPoolStateTypes.h"
#include "ARPoolVisualizerActor.generated.h"

class UARPoolUDPReceiverComponent;
class UMaterialParameterCollection;
class UMaterialParameterCollectionInstance;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
class UNiagaraSystem;
class USceneComponent;
class UStaticMeshComponent;

UCLASS()
class ARPOOLBRIDGE_API AARPoolVisualizerActor : public AActor
{
    GENERATED_BODY()

public:
    AARPoolVisualizerActor();

protected:
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="ARPool|Components")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="ARPool|Components")
    TObjectPtr<UStaticMeshComponent> ProjectionSurface;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="ARPool|Components")
    TObjectPtr<UARPoolUDPReceiverComponent> ReceiverComponent;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|Material")
    TObjectPtr<UMaterialParameterCollection> ThemeParameterCollection;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|FX")
    TObjectPtr<UNiagaraSystem> BallTrailSystem;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|FX")
    TObjectPtr<UNiagaraSystem> BallRippleSystem;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|FX")
    TObjectPtr<UNiagaraSystem> PocketCelebrationSystem;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|FX", meta=(ClampMin="1", ClampMax="32"))
    int32 MaxTrailComponents = 16;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|FX", meta=(ClampMin="0.0", ClampMax="2000.0"))
    float MinTrailSpeed = 4.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|FX", meta=(ClampMin="0.0", ClampMax="2000.0"))
    float MinRippleSpeed = 14.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|FX", meta=(ClampMin="0.02", ClampMax="1.0"))
    float RippleCooldownSeconds = 0.11f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="ARPool|Runtime", meta=(ClampMin="0.05", ClampMax="2.0"))
    float PacketTimeoutSeconds = 0.5f;

    UFUNCTION()
    void OnStateUpdated(const FARPoolState& State);

private:
    void ApplyThemeMaterial(const FString& ThemeName);
    UMaterialInterface* LoadThemeMaterial(const FString& ThemeName);

    void UpdateMaterialParameters(const FARPoolState& State, float PacketAgeSeconds);
    void UpdateBallTrailsAndRipples(const FARPoolState& State, float WorldTimeSeconds);
    void ProcessEvents(const FARPoolState& State, float WorldTimeSeconds);

    void EnsureTrailPoolSize(int32 Required);
    void DeactivateTrailPool();

    float ThemeToId(const FString& ThemeName) const;
    float ProfileToQuality(const FString& Profile) const;
    float BallSpeed(const FARPoolBall& Ball) const;
    FString BuildEventKey(const FARPoolEvent& Event) const;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollectionInstance> ParameterInstance;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> ProjectionMID;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UNiagaraComponent>> TrailPool;

    UPROPERTY(Transient)
    TMap<FString, TObjectPtr<UMaterialInterface>> ThemeMaterialCache;

    FARPoolState LatestState;
    bool bHasState = false;
    float LastStateWorldSeconds = -1000.0f;

    FString ActiveTheme;
    TMap<int32, float> LastRippleTimeByBallId;
    TSet<FString> ProcessedEventKeys;
    TArray<FString> ProcessedEventHistory;
};
