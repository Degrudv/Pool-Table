#pragma once

#include "CoreMinimal.h"
#include "ARPoolStateTypes.generated.h"

USTRUCT(BlueprintType)
struct FARPoolBall
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    int32 Id = -1;

    UPROPERTY(BlueprintReadOnly)
    float X = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float Y = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float Vx = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float Vy = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float Radius = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float Confidence = 0.0f;
};

USTRUCT(BlueprintType)
struct FARPoolEvent
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FString Type;

    UPROPERTY(BlueprintReadOnly)
    float TimestampMs = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    FVector2D Position = FVector2D::ZeroVector;
};

USTRUCT(BlueprintType)
struct FARPoolCue
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bDetected = false;

    UPROPERTY(BlueprintReadOnly)
    FVector2D P1 = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector2D P2 = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector2D Tip = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    float Confidence = 0.0f;
};

USTRUCT(BlueprintType)
struct FARPoolFirstCollision
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bValid = false;

    UPROPERTY(BlueprintReadOnly)
    int32 BallId = -1;

    UPROPERTY(BlueprintReadOnly)
    FVector2D Position = FVector2D::ZeroVector;
};

USTRUCT(BlueprintType)
struct FARPoolState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FString RuntimeState;

    UPROPERTY(BlueprintReadOnly)
    FString Profile;

    UPROPERTY(BlueprintReadOnly)
    FString Theme;

    UPROPERTY(BlueprintReadOnly)
    float TimestampMs = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    FVector2D TableSize = FVector2D(1920.0f, 1080.0f);

    UPROPERTY(BlueprintReadOnly)
    TArray<FARPoolBall> Balls;

    UPROPERTY(BlueprintReadOnly)
    TArray<FVector4> Segments;

    UPROPERTY(BlueprintReadOnly)
    FARPoolFirstCollision FirstCollision;

    UPROPERTY(BlueprintReadOnly)
    FARPoolCue Cue;

    UPROPERTY(BlueprintReadOnly)
    TArray<FARPoolEvent> Events;
};
