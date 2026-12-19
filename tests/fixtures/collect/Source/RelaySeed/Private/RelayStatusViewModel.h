#pragma once

#include "MVVMViewModelBase.h"
#include "RelayStatusViewModel.generated.h"

UCLASS(BlueprintType)
class URelayStatusViewModel : public UMVVMViewModelBase
{
    GENERATED_BODY()

public:
    UPROPERTY(BlueprintReadOnly, FieldNotify, Category="Sample")
    FText StatusText;

    void SetCollected(bool bCollected)
    {
        const FText Message = bCollected
            ? NSLOCTEXT("RelayStatus", "Collected", "Collected! You win. Press R to play again.")
            : NSLOCTEXT("RelayStatus", "Ready", "Find and click the cube to win. Press R to restart.");
        UE_MVVM_SET_PROPERTY_VALUE(StatusText, Message);
    }
};
