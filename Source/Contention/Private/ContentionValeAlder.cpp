#include "ContentionValeAlder.h"

#include "ContentionValeBough.h"
#include "ContentionValeWattle.h"

namespace ContentionValeAlder
{
namespace
{
// The meshes Alder delivers that the game draws, without SM_ (vale_alder_rules.FROM_BOUGH and FROM_WATTLE;
// tools/unreal/test_vale_alder.py checks these lists against them).
const TCHAR* const FromBough[] = {
	TEXT("tree_oak_0"), TEXT("tree_oak_0_down"), TEXT("tree_oak_1"), TEXT("tree_oak_1_down"),
	TEXT("shrub_0"), TEXT("shrub_1"), TEXT("shrub_2"), TEXT("grass_0"), TEXT("grass_1"), TEXT("grass_2"),
};
const TCHAR* const FromWattle[] = {
	TEXT("hedge_0"), TEXT("hedge_1"), TEXT("hedge_2"), TEXT("hedge_3"), TEXT("hedge_4"), TEXT("hedge_5"), TEXT("hedge_6"),
	TEXT("hedge_cut_0"), TEXT("hedge_cut_1"), TEXT("hedge_cut_2"),
};

template <int32 N>
bool Lists(const TCHAR* const (&List)[N], const FString& Name)
{
	for (const TCHAR* P : List)
	{
		if (Name == P)
		{
			return true;
		}
	}
	return false;
}

FString PathIn(const TCHAR* InFolder, const FString& Name)
{
	return FString::Printf(TEXT("%s/SM_%s.SM_%s"), InFolder, *Name, *Name);
}

// The mesh name (no SM_) of an object path `<InFolder>/SM_<name>.SM_<name>`, empty when the path is not that shape in that folder.
FString NameIn(const TCHAR* InFolder, const FString& ObjectPath)
{
	const FString Head = FString(InFolder) + TEXT("/SM_");
	if (!ObjectPath.StartsWith(Head, ESearchCase::CaseSensitive))
	{
		return FString();
	}
	FString Package, Object;
	if (!ObjectPath.RightChop(Head.Len()).Split(TEXT(".SM_"), &Package, &Object, ESearchCase::CaseSensitive) || Package != Object)
	{
		return FString();
	}
	return Package;
}
} // namespace

FString MeshPath(FName KitName)
{
	const FString N = KitName.ToString();
	if (ContentionValeBough::IsKit(KitName))
	{
		const FString Name = N.RightChop(FCString::Strlen(ContentionValeBough::Prefix));
		return Lists(FromBough, Name) ? PathIn(Folder, Name) : FString();
	}
	if (ContentionValeWattle::IsKit(KitName))
	{
		const FString Name = N.RightChop(FCString::Strlen(ContentionValeWattle::Prefix));
		return Lists(FromWattle, Name) ? PathIn(Folder, Name) : FString();
	}
	return FString();
}

FString SwapPath(const FString& ObjectPath, bool bToAlder)
{
	if (bToAlder)
	{
		const FString FromB = NameIn(ContentionValeBough::Folder, ObjectPath);
		if (!FromB.IsEmpty())
		{
			return Lists(FromBough, FromB) ? PathIn(Folder, FromB) : FString();
		}
		const FString FromW = NameIn(ContentionValeWattle::Folder, ObjectPath);
		return !FromW.IsEmpty() && Lists(FromWattle, FromW) ? PathIn(Folder, FromW) : FString();
	}
	const FString Name = NameIn(Folder, ObjectPath);
	return Lists(FromBough, Name)  ? PathIn(ContentionValeBough::Folder, Name)
		: Lists(FromWattle, Name) ? PathIn(ContentionValeWattle::Folder, Name)
								  : FString();
}
} // namespace ContentionValeAlder
