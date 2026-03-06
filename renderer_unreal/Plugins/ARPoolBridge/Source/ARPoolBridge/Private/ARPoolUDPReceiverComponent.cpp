#include "ARPoolUDPReceiverComponent.h"

#include "Common/UdpSocketBuilder.h"
#include "Containers/StringConv.h"
#include "Dom/JsonObject.h"
#include "IPAddress.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "SocketSubsystem.h"
#include "Sockets.h"

namespace
{
template <typename TNumber>
bool TryGetNumberField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* FieldName, TNumber& OutValue)
{
    if (!Obj.IsValid())
    {
        return false;
    }

    double Value = 0.0;
    if (!Obj->TryGetNumberField(FieldName, Value))
    {
        return false;
    }

    OutValue = static_cast<TNumber>(Value);
    return true;
}
bool TryGetIntField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* FieldName, int32& OutValue)
{
    if (!Obj.IsValid())
    {
        return false;
    }

    double Value = 0.0;
    if (!Obj->TryGetNumberField(FieldName, Value))
    {
        return false;
    }

    OutValue = static_cast<int32>(Value);
    return true;
}

bool TryGetArray2(const TSharedPtr<FJsonObject>& Obj, const TCHAR* FieldName, FVector2D& OutValue)
{
    if (!Obj.IsValid())
    {
        return false;
    }

    const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
    if (!Obj->TryGetArrayField(FieldName, Arr) || Arr == nullptr || Arr->Num() < 2)
    {
        return false;
    }

    OutValue = FVector2D(
        static_cast<float>((*Arr)[0]->AsNumber()),
        static_cast<float>((*Arr)[1]->AsNumber())
    );
    return true;
}

bool TryGetArray4(const TSharedPtr<FJsonObject>& Obj, const TCHAR* FieldName, FVector4& OutValue)
{
    if (!Obj.IsValid())
    {
        return false;
    }

    const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
    if (!Obj->TryGetArrayField(FieldName, Arr) || Arr == nullptr || Arr->Num() < 4)
    {
        return false;
    }

    OutValue = FVector4(
        static_cast<float>((*Arr)[0]->AsNumber()),
        static_cast<float>((*Arr)[1]->AsNumber()),
        static_cast<float>((*Arr)[2]->AsNumber()),
        static_cast<float>((*Arr)[3]->AsNumber())
    );
    return true;
}
} // namespace

UARPoolUDPReceiverComponent::UARPoolUDPReceiverComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
}

void UARPoolUDPReceiverComponent::BeginPlay()
{
    Super::BeginPlay();
    StartSocket();
}

void UARPoolUDPReceiverComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    StopSocket();
    Super::EndPlay(EndPlayReason);
}

bool UARPoolUDPReceiverComponent::StartSocket()
{
    if (Socket != nullptr)
    {
        return true;
    }

    FIPv4Address Addr;
    if (!FIPv4Address::Parse(ListenAddress, Addr))
    {
        UE_LOG(LogTemp, Error, TEXT("ARPoolUDPReceiver invalid address: %s"), *ListenAddress);
        return false;
    }

    Socket = FUdpSocketBuilder(TEXT("ARPoolStateReceiver"))
        .AsNonBlocking()
        .AsReusable()
        .BoundToAddress(Addr)
        .BoundToPort(ListenPort)
        .WithReceiveBufferSize(2 * 1024 * 1024);

    if (Socket == nullptr)
    {
        UE_LOG(LogTemp, Error, TEXT("ARPoolUDPReceiver failed to create socket on port %d"), ListenPort);
        return false;
    }

    UE_LOG(LogTemp, Log, TEXT("ARPoolUDPReceiver listening on %s:%d"), *ListenAddress, ListenPort);
    return true;
}

void UARPoolUDPReceiverComponent::StopSocket()
{
    if (Socket)
    {
        Socket->Close();
        ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(Socket);
        Socket = nullptr;
    }
}

void UARPoolUDPReceiverComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (Socket == nullptr)
    {
        return;
    }

    uint32 PendingSize = 0;
    while (Socket->HasPendingData(PendingSize))
    {
        TArray<uint8> Data;
        Data.SetNumUninitialized(FMath::Min(PendingSize, 65535u));

        int32 BytesRead = 0;
        if (!Socket->Recv(Data.GetData(), Data.Num(), BytesRead) || BytesRead <= 0)
        {
            break;
        }

        FUTF8ToTCHAR Converter(reinterpret_cast<const ANSICHAR*>(Data.GetData()), BytesRead);
        FString JsonString(Converter.Length(), Converter.Get());

        FARPoolState Parsed;
        if (ParseStateJson(JsonString, Parsed))
        {
            LatestState = Parsed;
            OnStateUpdated.Broadcast(LatestState);
        }
        else if (bLogMalformedPackets)
        {
            UE_LOG(LogTemp, Warning, TEXT("ARPoolUDPReceiver dropped malformed packet (%d bytes)"), BytesRead);
        }
    }
}

bool UARPoolUDPReceiverComponent::ParseStateJson(const FString& JsonString, FARPoolState& OutState) const
{
    TSharedPtr<FJsonObject> Root;
    TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonString);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        return false;
    }

    OutState = FARPoolState();

    Root->TryGetStringField(TEXT("state"), OutState.RuntimeState);
    Root->TryGetStringField(TEXT("profile"), OutState.Profile);
    TryGetNumberField(Root, TEXT("timestamp_ms"), OutState.TimestampMs);

    const TSharedPtr<FJsonObject>* DebugObj = nullptr;
    if (Root->TryGetObjectField(TEXT("debug"), DebugObj) && DebugObj != nullptr && DebugObj->IsValid())
    {
        (*DebugObj)->TryGetStringField(TEXT("theme"), OutState.Theme);
    }
    if (OutState.Theme.IsEmpty())
    {
        Root->TryGetStringField(TEXT("theme"), OutState.Theme);
    }

    const TSharedPtr<FJsonObject>* TableObj = nullptr;
    if (Root->TryGetObjectField(TEXT("table"), TableObj) && TableObj != nullptr && TableObj->IsValid())
    {
        const TArray<TSharedPtr<FJsonValue>>* SizeArray = nullptr;
        if ((*TableObj)->TryGetArrayField(TEXT("size_px"), SizeArray) && SizeArray != nullptr && SizeArray->Num() >= 2)
        {
            OutState.TableSize.X = static_cast<float>((*SizeArray)[0]->AsNumber());
            OutState.TableSize.Y = static_cast<float>((*SizeArray)[1]->AsNumber());
        }
    }

    OutState.Balls.Reset();
    const TArray<TSharedPtr<FJsonValue>>* BallsArray = nullptr;
    if (Root->TryGetArrayField(TEXT("balls"), BallsArray) && BallsArray != nullptr)
    {
        OutState.Balls.Reserve(BallsArray->Num());
        for (const TSharedPtr<FJsonValue>& Value : *BallsArray)
        {
            const TSharedPtr<FJsonObject>* BallObj = nullptr;
            if (!Value->TryGetObject(BallObj) || BallObj == nullptr || !BallObj->IsValid())
            {
                continue;
            }

            FARPoolBall Ball;
            TryGetIntField(*BallObj, TEXT("id"), Ball.Id);
            TryGetNumberField(*BallObj, TEXT("x"), Ball.X);
            TryGetNumberField(*BallObj, TEXT("y"), Ball.Y);
            TryGetNumberField(*BallObj, TEXT("vx"), Ball.Vx);
            TryGetNumberField(*BallObj, TEXT("vy"), Ball.Vy);
            TryGetNumberField(*BallObj, TEXT("r"), Ball.Radius);
            TryGetNumberField(*BallObj, TEXT("confidence"), Ball.Confidence);
            OutState.Balls.Add(Ball);
        }
    }

    OutState.Segments.Reset();
    const TSharedPtr<FJsonObject>* PredObj = nullptr;
    if (Root->TryGetObjectField(TEXT("prediction"), PredObj) && PredObj != nullptr && PredObj->IsValid())
    {
        const TArray<TSharedPtr<FJsonValue>>* SegArray = nullptr;
        if ((*PredObj)->TryGetArrayField(TEXT("segments"), SegArray) && SegArray != nullptr)
        {
            OutState.Segments.Reserve(SegArray->Num());
            for (const TSharedPtr<FJsonValue>& SegmentValue : *SegArray)
            {
                const TArray<TSharedPtr<FJsonValue>>* Segment = nullptr;
                if (!SegmentValue->TryGetArray(Segment) || Segment == nullptr || Segment->Num() < 4)
                {
                    continue;
                }

                OutState.Segments.Add(FVector4(
                    static_cast<float>((*Segment)[0]->AsNumber()),
                    static_cast<float>((*Segment)[1]->AsNumber()),
                    static_cast<float>((*Segment)[2]->AsNumber()),
                    static_cast<float>((*Segment)[3]->AsNumber())
                ));
            }
        }

        const TSharedPtr<FJsonObject>* FirstObj = nullptr;
        if ((*PredObj)->TryGetObjectField(TEXT("first_collision"), FirstObj) && FirstObj != nullptr && FirstObj->IsValid())
        {
            OutState.FirstCollision.bValid = true;
            TryGetIntField(*FirstObj, TEXT("ball_id"), OutState.FirstCollision.BallId);
            TryGetNumberField(*FirstObj, TEXT("x"), OutState.FirstCollision.Position.X);
            TryGetNumberField(*FirstObj, TEXT("y"), OutState.FirstCollision.Position.Y);
        }
    }

    OutState.Cue = FARPoolCue();
    const TSharedPtr<FJsonObject>* CueObj = nullptr;
    if (Root->TryGetObjectField(TEXT("cue"), CueObj) && CueObj != nullptr && CueObj->IsValid())
    {
        bool bDetected = false;
        if ((*CueObj)->TryGetBoolField(TEXT("detected"), bDetected))
        {
            OutState.Cue.bDetected = bDetected;
        }

        TryGetNumberField(*CueObj, TEXT("confidence"), OutState.Cue.Confidence);
        TryGetArray2(*CueObj, TEXT("tip"), OutState.Cue.Tip);

        FVector4 CueLine;
        if (TryGetArray4(*CueObj, TEXT("line"), CueLine))
        {
            OutState.Cue.P1 = FVector2D(CueLine.X, CueLine.Y);
            OutState.Cue.P2 = FVector2D(CueLine.Z, CueLine.W);
        }
    }

    OutState.Events.Reset();
    const TArray<TSharedPtr<FJsonValue>>* EventArray = nullptr;
    if (Root->TryGetArrayField(TEXT("events"), EventArray) && EventArray != nullptr)
    {
        OutState.Events.Reserve(EventArray->Num());
        for (const TSharedPtr<FJsonValue>& Value : *EventArray)
        {
            const TSharedPtr<FJsonObject>* EventObj = nullptr;
            if (!Value->TryGetObject(EventObj) || EventObj == nullptr || !EventObj->IsValid())
            {
                continue;
            }

            FARPoolEvent Event;
            (*EventObj)->TryGetStringField(TEXT("type"), Event.Type);
            TryGetNumberField(*EventObj, TEXT("timestamp_ms"), Event.TimestampMs);

            const TSharedPtr<FJsonObject>* PayloadObj = nullptr;
            if ((*EventObj)->TryGetObjectField(TEXT("payload"), PayloadObj) && PayloadObj != nullptr && PayloadObj->IsValid())
            {
                TryGetNumberField(*PayloadObj, TEXT("x"), Event.Position.X);
                TryGetNumberField(*PayloadObj, TEXT("y"), Event.Position.Y);
            }

            OutState.Events.Add(Event);
        }
    }

    // Keep parsed state coherent even when profile is absent.
    if (OutState.Profile.IsEmpty())
    {
        OutState.Profile = TEXT("HIGH");
    }

    // Validate parse produced at least one useful field to avoid empty-packet churn.
    return !OutState.RuntimeState.IsEmpty() || OutState.Balls.Num() > 0 || OutState.Events.Num() > 0 || !OutState.Theme.IsEmpty() || OutState.TimestampMs > 0.0f;
}


