#pragma once
#include "EclVm.hpp"

#include <stddef.h>
#include <stdlib.h>
#include <string.h>

// TH10's 0x1098-byte Enemy ECL resource is the concrete owner of the shared
// EclVmScriptDatabase layout. Its slot-zero AddScriptData implementation is the
// target-local EclVm.cpp body at 0x00450220, while this derived type contributes
// LoadPackage and LoadFile in the following vtable slots. The old two-slot base
// vtable remains a real target artifact at 0x0046D0F0, so keep its default
// package entry and lifecycle members while deriving from the shared database.
struct EnemyEclResourceBaseView : EclVmScriptDatabase
{
    EnemyEclResourceBaseView()
    {
        unsigned int *const tail = reinterpret_cast<unsigned int *>(
            reinterpret_cast<unsigned char *>(this) + 0x1090);
        tail[0] = 0;
        tail[1] = 0;
        memset(this, 0, sizeof(*this));
    }

    virtual int LoadPackage(const unsigned char *packageData);

    void *GetScriptData(int index);

    ~EnemyEclResourceBaseView()
    {
        if (subroutines != NULL)
        {
            free(subroutines);
            subroutines = NULL;
        }
    }
};

typedef char EnemyEclResourceBaseViewSizeIs1098[
    (sizeof(EnemyEclResourceBaseView) == 0x1098) ? 1 : -1];
typedef char EnemyEclResourceBaseScriptDataAt00C[
    (offsetof(EnemyEclResourceBaseView, files) == 0x0c) ? 1 : -1];
typedef char EnemyEclResourceBaseLookupTableAt08C[
    (offsetof(EnemyEclResourceBaseView, subroutines) == 0x8c) ? 1 : -1];
