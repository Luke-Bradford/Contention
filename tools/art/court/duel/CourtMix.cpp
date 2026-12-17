// Private art stage only. The same 30 Hz game clock drives the picture and Unreal's offline mixer.
#include "CoreMinimal.h"
#include "AudioDevice.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"
#include "Misc/CoreDelegates.h"
#include "Misc/FileHelper.h"
#include "Modules/ModuleManager.h"

class FCourtMix final : public IModuleInterface
{
    IConsoleObject* Command = nullptr;
    TWeakObjectPtr<UWorld> Owner;
    FDelegateHandle Frame;
    uint64 Start = 0;
    uint64 Duration = 0;
    FString Path;

    void Begin(const TArray<FString>& Args, UWorld* World)
    {
        int32 Count = 0;
        if (Frame.IsValid() || !World || !World->IsGameWorld() || Args.Num() != 2 ||
            !LexTryParseString(Count, *Args[0]) || Count < 30 || Count > 900 ||
            Args[1].IsEmpty() || Args[1].Len() > 48 || !FApp::UseFixedTimeStep())
        {
            UE_LOG(LogTemp, Error, TEXT("CourtMix requires one fixed-step game and 30 to 900 frames"));
            return;
        }
        for (TCHAR Ch : Args[1])
        {
            if (!FChar::IsAlnum(Ch) && Ch != '_') return;
        }
        FAudioDevice* Device = World->GetAudioDeviceRaw();
        if (!Device || !Device->IsNonRealtime())
        {
            UE_LOG(LogTemp, Error, TEXT("CourtMix requires -DeterministicAudio"));
            return;
        }
        Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Capture"), Args[1], TEXT("master.f32"));
        if (IFileManager::Get().FileExists(*Path)) return;
        Start = GFrameCounter;
        Duration = static_cast<uint64>(Count);
        Owner = World;
        Device->StartRecording(nullptr, Count / 30.f + 1.f);
        Frame = FCoreDelegates::OnEndFrame.AddRaw(this, &FCourtMix::EndFrame);
        UE_LOG(LogTemp, Display, TEXT("CourtMix begin frame=%llu count=%d"), Start, Count);
    }

    void EndFrame()
    {
        if (GFrameCounter - Start + 1 < Duration) return;
        FCoreDelegates::OnEndFrame.Remove(Frame);
        Frame.Reset();
        FAudioDevice* Device = Owner.IsValid() ? Owner->GetAudioDeviceRaw() : nullptr;
        if (!Device || !Device->IsNonRealtime()) return;
        float Channels = 0.f, Rate = 0.f;
        const auto& Samples = Device->StopRecording(nullptr, Channels, Rate);
        const int64 Bytes = static_cast<int64>(Samples.Num()) * sizeof(float);
        if (Bytes <= 0 || Bytes > MAX_int32 || !IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true) ||
            !FFileHelper::SaveArrayToFile(MakeArrayView(reinterpret_cast<const uint8*>(Samples.GetData()), static_cast<int32>(Bytes)),
                *Path, &IFileManager::Get(), FILEWRITE_NoReplaceExisting))
        {
            UE_LOG(LogTemp, Error, TEXT("CourtMix missing samples or write failure"));
            return;
        }
        UE_LOG(LogTemp, Display, TEXT("CourtMix end frame=%llu channels=%.0f rate=%.0f samples=%d"),
            GFrameCounter, Channels, Rate, Samples.Num());
    }

public:
    virtual void StartupModule() override
    {
        if (!FParse::Param(FCommandLine::Get(), TEXT("CourtOfflineMix"))) return;
        Command = IConsoleManager::Get().RegisterConsoleCommand(TEXT("Court.Mix"),
            TEXT("Court.Mix <30Hz frames> <name> records the offline game mix in Saved/Capture."),
            FConsoleCommandWithWorldAndArgsDelegate::CreateRaw(this, &FCourtMix::Begin));
    }

    virtual void ShutdownModule() override
    {
        if (Frame.IsValid()) FCoreDelegates::OnEndFrame.Remove(Frame);
        if (Command) IConsoleManager::Get().UnregisterConsoleObject(Command);
    }
};

IMPLEMENT_MODULE(FCourtMix, CourtMix)
