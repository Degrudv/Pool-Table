#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ARPoolStateTypes.h"
#include "ARPoolUDPReceiverComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnARPoolStateUpdated, const FARPoolState&, State);

UCLASS(ClassGroup=(ARPool), meta=(BlueprintSpawnableComponent))
class ARPOOLBRIDGE_API UARPoolUDPReceiverComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UARPoolUDPReceiverComponent();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ARPool")
    FString ListenAddress = TEXT("127.0.0.1");

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ARPool")
    int32 ListenPort = 5005;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ARPool")
    bool bLogMalformedPackets = false;

    UPROPERTY(BlueprintAssignable, Category="ARPool")
    FOnARPoolStateUpdated OnStateUpdated;

    UFUNCTION(BlueprintCallable, Category="ARPool")
    FARPoolState GetLatestState() const { return LatestState; }

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
    class FSocket* Socket = nullptr;
    FARPoolState LatestState;

    bool StartSocket();
    void StopSocket();
    bool ParseStateJson(const FString& JsonString, FARPoolState& OutState) const;
};
