#include <windows.h>
#include <wincrypt.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

namespace
{
// Fixed addresses from the reviewed build/windows-i386/th10.map at image base
// 0x400000. PlayerHandleCollisionHit (target 0x00426CF0) is the only owner
// that moves the player into the hit state for bullets, lasers and enemy
// contact. It takes one stack Player pointer and returns with RET 4.
const DWORD CollisionHit = 0x00435850;
const BYTE ExpectedEntry[] = {0x83, 0xEC, 0x14, 0x8B, 0x0D, 0x40, 0xE3, 0x45, 0x00};
const char ExpectedSha256[] = "90a257b5ffe0e5a57b99f307e680a6d52d1ef60f7d2607db46585b3cad242f9c";

bool VerifyImage(HANDLE file)
{
    HCRYPTPROV provider = 0;
    HCRYPTHASH hash = 0;
    BYTE buffer[16 * 1024];
    BYTE digest[32];
    DWORD count, size = sizeof(digest);
    bool valid = false;
    if (CryptAcquireContextW(&provider, NULL, NULL, PROV_RSA_AES, CRYPT_VERIFYCONTEXT) &&
        CryptCreateHash(provider, CALG_SHA_256, 0, 0, &hash))
    {
        while (ReadFile(file, buffer, sizeof(buffer), &count, NULL) &&
               (count == 0 || CryptHashData(hash, buffer, count, 0)))
        {
            if (count == 0)
            {
                char hex[65];
                if (CryptGetHashParam(hash, HP_HASHVAL, digest, &size, 0) && size == sizeof(digest))
                {
                    for (unsigned int i = 0; i < sizeof(digest); ++i)
                        sprintf(hex + 2 * i, "%02x", static_cast<unsigned int>(digest[i]));
                    valid = strcmp(hex, ExpectedSha256) == 0;
                }
                break;
            }
        }
    }
    if (hash)
        CryptDestroyHash(hash);
    if (provider)
        CryptReleaseContext(provider, 0);
    return valid;
}

bool MatchesMemory(HANDLE process, DWORD address, const BYTE *expected, SIZE_T size)
{
    BYTE actual[64];
    SIZE_T count = 0;
    return size <= sizeof(actual) &&
           ReadProcessMemory(process, reinterpret_cast<LPCVOID>(address), actual, size, &count) &&
           count == size && memcmp(actual, expected, size) == 0;
}

bool InstallPracticePatch(HANDLE process)
{
    if (!MatchesMemory(process, CollisionHit, ExpectedEntry, sizeof(ExpectedEntry)))
        return false;

    // Return before the hit owner sets runtime state 4, spawns the hit
    // effects, plays the hit sound or clears the spell bonus. The collision
    // tests still report contact, so the caller's bullet and laser handling
    // is unchanged.
    const BYTE ret4[] = {0xC2, 0x04, 0x00};
    LPVOID site = reinterpret_cast<LPVOID>(CollisionHit);
    DWORD savedProtection;
    if (!VirtualProtectEx(process, site, sizeof(ret4), PAGE_EXECUTE_READWRITE, &savedProtection))
        return false;
    SIZE_T count = 0;
    const bool wrote = WriteProcessMemory(process, site, ret4, sizeof(ret4), &count) &&
                       count == sizeof(ret4) &&
                       MatchesMemory(process, CollisionHit, ret4, sizeof(ret4));
    DWORD ignored;
    const bool restored = VirtualProtectEx(process, site, sizeof(ret4), savedProtection, &ignored) != FALSE;
    return wrote && restored && FlushInstructionCache(process, site, sizeof(ret4));
}
}

int wmain(int argc, wchar_t **argv)
{
    const bool checkOnly = argc == 2 && wcscmp(argv[1], L"--check") == 0;
    if (argc != 1 && !checkOnly)
    {
        fputs("Usage: th10-practice.exe [--check]\n", stderr);
        return 1;
    }
    wchar_t folder[MAX_PATH];
    DWORD length = GetModuleFileNameW(NULL, folder, MAX_PATH);
    if (!length || length >= MAX_PATH)
        return 1;
    wchar_t *separator = wcsrchr(folder, L'\\');
    if (!separator)
        return 1;
    *separator = L'\0';
    wchar_t game[MAX_PATH];
    if (_snwprintf(game, MAX_PATH, L"%ls\\th10-reconstructed.exe", folder) < 0)
        return 1;

    HANDLE file = CreateFileW(game, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                              FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE || !VerifyImage(file))
    {
        if (file != INVALID_HANDLE_VALUE)
            CloseHandle(file);
        fputs("The adjacent th10-reconstructed.exe differs from the reviewed playable build.\n", stderr);
        return 1;
    }
    if (checkOnly)
    {
        CloseHandle(file);
        puts("Reviewed TH10 playable executable verified.");
        return 0;
    }

    STARTUPINFOW startup = {};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION child = {};
    if (!CreateProcessW(game, NULL, NULL, NULL, FALSE, CREATE_SUSPENDED, NULL, folder, &startup, &child))
    {
        CloseHandle(file);
        fprintf(stderr, "Could not start the reviewed game (Win32 error %lu).\n", GetLastError());
        return 1;
    }
    const bool ready = InstallPracticePatch(child.hProcess) &&
                       ResumeThread(child.hThread) == 1;
    CloseHandle(file);
    if (!ready)
    {
        TerminateProcess(child.hProcess, 1);
        fputs("Practice patch verification failed. The suspended game was closed.\n", stderr);
    }
    else
    {
        printf("Player invincibility enabled in process %lu.\n", child.dwProcessId);
    }
    CloseHandle(child.hThread);
    CloseHandle(child.hProcess);
    return ready ? 0 : 1;
}
