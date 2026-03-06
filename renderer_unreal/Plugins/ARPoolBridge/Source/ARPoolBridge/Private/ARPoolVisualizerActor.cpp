#include "ARPoolVisualizerActor.h"

#include "ARPoolUDPReceiverComponent.h"
#include "Algo/Sort.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "UObject/ConstructorHelpers.h"

AARPoolVisualizerActor::AARPoolVisualizerActor()
{
    PrimaryActorTick.bCanEverTick = true;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    RootComponent = SceneRoot;

    ProjectionSurface = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ProjectionSurface"));
    ProjectionSurface->SetupAttachment(SceneRoot);
    ProjectionSurface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ProjectionSurface->SetMobility(EComponentMobility::Movable);
    ProjectionSurface->SetCastShadow(false);
    ProjectionSurface->SetRelativeLocation(FVector::ZeroVector);
    ProjectionSurface->SetRelativeRotation(FRotator(-90.0f, 0.0f, 0.0f));
    ProjectionSurface->SetRelativeScale3D(FVector(19.2f, 10.8f, 1.0f));

    static ConstructorHelpers::FObjectFinder<UStaticMesh> PlaneMesh(TEXT("/Engine/BasicShapes/Plane.Plane"));
    if (PlaneMesh.Succeeded())
    {
        ProjectionSurface->SetStaticMesh(PlaneMesh.Object);
    }

    ReceiverComponent = CreateDefaultSubobject<UARPoolUDPReceiverComponent>(TEXT("ARPoolReceiver"));
}

void AARPoolVisualizerActor::BeginPlay()
{
    Super::BeginPlay();

    if (ReceiverComponent)
    {
        ReceiverComponent->OnStateUpdated.AddDynamic(this, &AARPoolVisualizerActor::OnStateUpdated);
    }

    if (ThemeParameterCollection)
    {
        ParameterInstance = GetWorld()->GetParameterCollectionInstance(ThemeParameterCollection);
    }

    EnsureTrailPoolSize(MaxTrailComponents);
    ApplyThemeMaterial(TEXT("water"));
}

void AARPoolVisualizerActor::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (!bHasState || !GetWorld())
    {
        return;
    }

    const float PacketAge = GetWorld()->GetTimeSeconds() - LastStateWorldSeconds;
    UpdateMaterialParameters(LatestState, PacketAge);

    if (PacketAge > PacketTimeoutSeconds)
    {
        DeactivateTrailPool();
    }
}

void AARPoolVisualizerActor::OnStateUpdated(const FARPoolState& State)
{
    if (!GetWorld())
    {
        return;
    }

    LatestState = State;
    bHasState = true;
    LastStateWorldSeconds = GetWorld()->GetTimeSeconds();

    const FString ThemeName = State.Theme.IsEmpty() ? TEXT("water") : State.Theme.ToLower();
    ApplyThemeMaterial(ThemeName);
    UpdateMaterialParameters(State, 0.0f);
    UpdateBallTrailsAndRipples(State, LastStateWorldSeconds);
    ProcessEvents(State, LastStateWorldSeconds);
}

void AARPoolVisualizerActor::ApplyThemeMaterial(const FString& ThemeName)
{
    if (!ProjectionSurface)
    {
        return;
    }

    const FString Normalized = ThemeName.IsEmpty() ? TEXT("water") : ThemeName.ToLower();
    if (Normalized == ActiveTheme && ProjectionMID)
    {
        return;
    }

    UMaterialInterface* ThemeMaterial = LoadThemeMaterial(Normalized);
    if (!ThemeMaterial)
    {
        return;
    }

    ProjectionMID = ProjectionSurface->CreateDynamicMaterialInstance(0, ThemeMaterial);
    if (!ProjectionMID)
    {
        ProjectionSurface->SetMaterial(0, ThemeMaterial);
    }

    ActiveTheme = Normalized;
}

UMaterialInterface* AARPoolVisualizerActor::LoadThemeMaterial(const FString& ThemeName)
{
    if (const TObjectPtr<UMaterialInterface>* Found = ThemeMaterialCache.Find(ThemeName))
    {
        return Found->Get();
    }

    const FString AssetPath = FString::Printf(
        TEXT("/Game/ARPool/Materials/MI_Theme_%s.MI_Theme_%s"),
        *ThemeName,
        *ThemeName
    );

    UMaterialInterface* Material = Cast<UMaterialInterface>(
        StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, *AssetPath)
    );

    if (!Material && !ThemeName.Equals(TEXT("water"), ESearchCase::IgnoreCase))
    {
        return LoadThemeMaterial(TEXT("water"));
    }

    ThemeMaterialCache.Add(ThemeName, Material);
    return Material;
}

void AARPoolVisualizerActor::UpdateMaterialParameters(const FARPoolState& State, float PacketAgeSeconds)
{
    if (!ParameterInstance)
    {
        return;
    }

    const float TableWidth = FMath::Max(1.0f, State.TableSize.X);
    const float TableHeight = FMath::Max(1.0f, State.TableSize.Y);

    ParameterInstance->SetScalarParameterValue(TEXT("ThemeId"), ThemeToId(State.Theme));
    ParameterInstance->SetScalarParameterValue(TEXT("ProfileQuality"), ProfileToQuality(State.Profile));
    ParameterInstance->SetScalarParameterValue(TEXT("BallCount"), static_cast<float>(State.Balls.Num()));
    ParameterInstance->SetScalarParameterValue(TEXT("CueDetected"), State.Cue.bDetected ? 1.0f : 0.0f);
    ParameterInstance->SetScalarParameterValue(TEXT("CueConfidence"), State.Cue.Confidence);
    ParameterInstance->SetScalarParameterValue(TEXT("PacketAgeSec"), FMath::Max(0.0f, PacketAgeSeconds));
    ParameterInstance->SetScalarParameterValue(TEXT("FirstCollisionValid"), State.FirstCollision.bValid ? 1.0f : 0.0f);

    ParameterInstance->SetVectorParameterValue(
        TEXT("TableSize"),
        FLinearColor(TableWidth, TableHeight, 1.0f / TableWidth, 1.0f / TableHeight)
    );

    ParameterInstance->SetVectorParameterValue(
        TEXT("CueLine"),
        FLinearColor(State.Cue.P1.X, State.Cue.P1.Y, State.Cue.P2.X, State.Cue.P2.Y)
    );

    ParameterInstance->SetVectorParameterValue(
        TEXT("CueTip"),
        FLinearColor(State.Cue.Tip.X, State.Cue.Tip.Y, 0.0f, 0.0f)
    );

    for (int32 Index = 0; Index < 3; ++Index)
    {
        const FName ParamName(*FString::Printf(TEXT("PredSeg%d"), Index + 1));
        FLinearColor SegmentColor(0.0f, 0.0f, 0.0f, 0.0f);
        if (State.Segments.IsValidIndex(Index))
        {
            const FVector4& Segment = State.Segments[Index];
            SegmentColor = FLinearColor(Segment.X, Segment.Y, Segment.Z, Segment.W);
        }
        ParameterInstance->SetVectorParameterValue(ParamName, SegmentColor);
    }

    if (State.FirstCollision.bValid)
    {
        ParameterInstance->SetVectorParameterValue(
            TEXT("FirstCollision"),
            FLinearColor(
                State.FirstCollision.Position.X,
                State.FirstCollision.Position.Y,
                static_cast<float>(State.FirstCollision.BallId),
                1.0f
            )
        );
    }
    else
    {
        ParameterInstance->SetVectorParameterValue(TEXT("FirstCollision"), FLinearColor::Black);
    }

    TArray<const FARPoolBall*> SortedBalls;
    SortedBalls.Reserve(State.Balls.Num());
    for (const FARPoolBall& Ball : State.Balls)
    {
        SortedBalls.Add(&Ball);
    }

    SortedBalls.Sort([this](const FARPoolBall& A, const FARPoolBall& B)
    {
        return BallSpeed(A) > BallSpeed(B);
    });

    for (int32 Index = 0; Index < 8; ++Index)
    {
        const FName ParamName(*FString::Printf(TEXT("Ball%02d"), Index + 1));
        FLinearColor BallVector(0.0f, 0.0f, 0.0f, 0.0f);

        if (SortedBalls.IsValidIndex(Index))
        {
            const FARPoolBall& Ball = *SortedBalls[Index];
            BallVector = FLinearColor(Ball.X, Ball.Y, BallSpeed(Ball), Ball.Confidence);
        }

        ParameterInstance->SetVectorParameterValue(ParamName, BallVector);
    }
}

void AARPoolVisualizerActor::UpdateBallTrailsAndRipples(const FARPoolState& State, float WorldTimeSeconds)
{
    EnsureTrailPoolSize(MaxTrailComponents);

    TArray<const FARPoolBall*> SortedBalls;
    SortedBalls.Reserve(State.Balls.Num());
    for (const FARPoolBall& Ball : State.Balls)
    {
        SortedBalls.Add(&Ball);
    }

    SortedBalls.Sort([this](const FARPoolBall& A, const FARPoolBall& B)
    {
        return BallSpeed(A) > BallSpeed(B);
    });

    int32 TrailIndex = 0;
    for (const FARPoolBall* Ball : SortedBalls)
    {
        if (Ball == nullptr)
        {
            continue;
        }

        const float Speed = BallSpeed(*Ball);
        if (Speed >= MinTrailSpeed && BallTrailSystem && TrailPool.IsValidIndex(TrailIndex))
        {
            UNiagaraComponent* Trail = TrailPool[TrailIndex];
            if (Trail)
            {
                if (Trail->GetAsset() != BallTrailSystem)
                {
                    Trail->SetAsset(BallTrailSystem);
                }

                Trail->SetWorldLocation(FVector(Ball->X, Ball->Y, 2.0f));
                Trail->SetVariableFloat(TEXT("User.Speed"), Speed);
                Trail->SetVariableFloat(TEXT("User.Confidence"), Ball->Confidence);
                Trail->Activate(true);
            }
            ++TrailIndex;
        }

        if (Speed >= MinRippleSpeed && BallRippleSystem && GetWorld())
        {
            const float LastEmit = LastRippleTimeByBallId.FindRef(Ball->Id);
            if (WorldTimeSeconds - LastEmit >= RippleCooldownSeconds)
            {
                UNiagaraComponent* Ripple = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                    GetWorld(),
                    BallRippleSystem,
                    FVector(Ball->X, Ball->Y, 4.0f),
                    FRotator::ZeroRotator,
                    FVector(1.0f),
                    true,
                    true,
                    ENCPoolMethod::AutoRelease,
                    true
                );

                if (Ripple)
                {
                    Ripple->SetVariableFloat(TEXT("User.Speed"), Speed);
                    Ripple->SetVariableFloat(TEXT("User.Confidence"), Ball->Confidence);
                }

                LastRippleTimeByBallId.Add(Ball->Id, WorldTimeSeconds);
            }
        }

        if (TrailIndex >= TrailPool.Num())
        {
            break;
        }
    }

    for (int32 Index = TrailIndex; Index < TrailPool.Num(); ++Index)
    {
        if (TrailPool[Index] && TrailPool[Index]->IsActive())
        {
            TrailPool[Index]->Deactivate();
        }
    }
}

void AARPoolVisualizerActor::ProcessEvents(const FARPoolState& State, float WorldTimeSeconds)
{
    if (!PocketCelebrationSystem || !GetWorld())
    {
        return;
    }

    for (const FARPoolEvent& Event : State.Events)
    {
        if (!Event.Type.Equals(TEXT("BALL_POTTED"), ESearchCase::IgnoreCase))
        {
            continue;
        }

        const FString EventKey = BuildEventKey(Event);
        if (ProcessedEventKeys.Contains(EventKey))
        {
            continue;
        }

        UNiagaraComponent* Celebration = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
            GetWorld(),
            PocketCelebrationSystem,
            FVector(Event.Position.X, Event.Position.Y, 18.0f),
            FRotator::ZeroRotator,
            FVector(1.0f),
            true,
            true,
            ENCPoolMethod::AutoRelease,
            true
        );

        if (Celebration)
        {
            Celebration->SetVariableFloat(TEXT("User.Intensity"), 1.0f);
            Celebration->SetVariableFloat(TEXT("User.Time"), WorldTimeSeconds);
        }

        ProcessedEventKeys.Add(EventKey);
        ProcessedEventHistory.Add(EventKey);

        constexpr int32 MaxEventHistory = 256;
        if (ProcessedEventHistory.Num() > MaxEventHistory)
        {
            const FString Oldest = ProcessedEventHistory[0];
            ProcessedEventHistory.RemoveAt(0);
            ProcessedEventKeys.Remove(Oldest);
        }
    }
}

void AARPoolVisualizerActor::EnsureTrailPoolSize(int32 Required)
{
    if (!SceneRoot)
    {
        return;
    }

    const int32 Target = FMath::Clamp(Required, 1, 32);
    while (TrailPool.Num() < Target)
    {
        UNiagaraComponent* Trail = NewObject<UNiagaraComponent>(this);
        if (!Trail)
        {
            break;
        }

        Trail->SetupAttachment(SceneRoot);
        Trail->SetAutoActivate(false);
        Trail->SetAutoDestroy(false);
        if (BallTrailSystem)
        {
            Trail->SetAsset(BallTrailSystem);
        }

        Trail->RegisterComponent();
        TrailPool.Add(Trail);
    }
}

void AARPoolVisualizerActor::DeactivateTrailPool()
{
    for (UNiagaraComponent* Trail : TrailPool)
    {
        if (Trail && Trail->IsActive())
        {
            Trail->Deactivate();
        }
    }
}

float AARPoolVisualizerActor::ThemeToId(const FString& ThemeName) const
{
    const FString Theme = ThemeName.ToLower();
    if (Theme == TEXT("neon_grid"))
    {
        return 1.0f;
    }
    if (Theme == TEXT("galaxy"))
    {
        return 2.0f;
    }
    if (Theme == TEXT("lava"))
    {
        return 3.0f;
    }
    if (Theme == TEXT("cyberpunk"))
    {
        return 4.0f;
    }
    if (Theme == TEXT("blueprint"))
    {
        return 5.0f;
    }
    if (Theme == TEXT("ice"))
    {
        return 6.0f;
    }
    if (Theme == TEXT("classic_felt"))
    {
        return 7.0f;
    }
    return 0.0f;
}

float AARPoolVisualizerActor::ProfileToQuality(const FString& Profile) const
{
    const FString ProfileUpper = Profile.ToUpper();
    if (ProfileUpper == TEXT("LOW"))
    {
        return 0.35f;
    }
    if (ProfileUpper == TEXT("MEDIUM"))
    {
        return 0.65f;
    }
    return 1.0f;
}

float AARPoolVisualizerActor::BallSpeed(const FARPoolBall& Ball) const
{
    return FMath::Sqrt(Ball.Vx * Ball.Vx + Ball.Vy * Ball.Vy);
}

FString AARPoolVisualizerActor::BuildEventKey(const FARPoolEvent& Event) const
{
    return FString::Printf(
        TEXT("%s_%.0f_%.1f_%.1f"),
        *Event.Type,
        Event.TimestampMs,
        Event.Position.X,
        Event.Position.Y
    );
}



