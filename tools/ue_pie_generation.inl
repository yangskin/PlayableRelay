#include "Misc/Guid.h"
#include "UObject/WeakObjectPtrTemplates.h"

// One unambiguous PIE world, sampled only on the editor game thread. A map path
// can survive travel and a UObject slot can be recycled. Do not keep worlds alive.
static FString RelayPIEGeneration(UWorld* World)
{
    static TWeakObjectPtr<UWorld> LastWorld;
    static FGuid Generation;
    if (LastWorld.Get() != World)
    {
        LastWorld = World;
        Generation = FGuid::NewGuid();
    }
    return Generation.ToString(EGuidFormats::Digits);
}
