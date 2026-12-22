// Test-only frame tracer for TH10 retail/reconstruction replay comparison.
// tracer.exe EXE OUT BP SPEC...
//   BP   hex address of a function entered once per game frame (stdcall, arg0 = object)
//   SPEC g:ADDR:N  -> N dwords at absolute ADDR
//        a:OFF:N   -> N dwords at [esp+4]+OFF (the breakpoint function's first argument)
//        s:OFF:N   -> N dwords at esp+OFF (return address and stack)
//        p:OFF:N   -> N dwords at the pointer stored at esp+OFF
// Writes one line per hit. On an access violation, writes registers and a
// stack dump and terminates the game.
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Spec
{
    char kind;
    DWORD addr;
    DWORD count;
};

static bool ReadDwords(HANDLE process, DWORD address, DWORD *out, DWORD count)
{
    SIZE_T got = 0;
    return ReadProcessMemory(process, (LPCVOID)address, out, count * 4, &got) && got == count * 4;
}

static bool WriteByte(HANDLE process, DWORD address, BYTE value)
{
    DWORD old;
    SIZE_T done = 0;
    VirtualProtectEx(process, (LPVOID)address, 1, PAGE_EXECUTE_READWRITE, &old);
    bool ok = WriteProcessMemory(process, (LPVOID)address, &value, 1, &done) && done == 1;
    VirtualProtectEx(process, (LPVOID)address, 1, old, &old);
    FlushInstructionCache(process, (LPCVOID)address, 1);
    return ok;
}

int main(int argc, char **argv)
{
    if (argc < 4)
        return 2;
    Spec specs[32];
    int specCount = 0;
    for (int i = 4; i < argc && specCount < 32; ++i)
    {
        char *p = argv[i];
        specs[specCount].kind = p[0];
        specs[specCount].addr = strtoul(p + 2, &p, 16);
        specs[specCount].count = strtoul(p + 1, NULL, 10);
        ++specCount;
    }
    // BP "wADDR" selects watch mode: a 2-byte hardware write watch at ADDR.
    const bool watch = argv[3][0] == 'w';
    const DWORD bp = strtoul(argv[3] + (watch ? 1 : 0), NULL, 16);
    FILE *out = fopen(argv[2], "w");
    if (!out)
        return 3;
    STARTUPINFOA si = {};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi = {};
    if (!CreateProcessA(argv[1], NULL, NULL, NULL, FALSE, DEBUG_ONLY_THIS_PROCESS, NULL, NULL, &si, &pi))
        return 4;
    // Optional pacing gate (see replay-clock.c): present outside stage loading.
    char gatePath[MAX_PATH] = "", flagsText[32] = "";
    GetEnvironmentVariableA("TH10_TRACE_GATE", gatePath, sizeof(gatePath));
    GetEnvironmentVariableA("TH10_TRACE_FLAGS", flagsText, sizeof(flagsText));
    const DWORD flagsAddress = strtoul(flagsText, NULL, 16);
    int gateState = -1;
    BYTE original = 0;
    bool armed = false;
    unsigned long hits = 0;
    DEBUG_EVENT ev;
    for (;;)
    {
        if (!WaitForDebugEvent(&ev, INFINITE))
            return 5;
        DWORD status = DBG_CONTINUE;
        if (ev.dwDebugEventCode == EXIT_PROCESS_DEBUG_EVENT)
        {
            fprintf(out, "exit %lu hits=%lu\n", ev.u.ExitProcess.dwExitCode, hits);
            break;
        }
        if (watch && (ev.dwDebugEventCode == CREATE_PROCESS_DEBUG_EVENT ||
                      ev.dwDebugEventCode == CREATE_THREAD_DEBUG_EVENT))
        {
            HANDLE t = ev.dwDebugEventCode == CREATE_PROCESS_DEBUG_EVENT ?
                ev.u.CreateProcessInfo.hThread : ev.u.CreateThread.hThread;
            CONTEXT dc = {};
            dc.ContextFlags = CONTEXT_DEBUG_REGISTERS;
            GetThreadContext(t, &dc);
            dc.Dr0 = bp;
            dc.Dr7 = (dc.Dr7 & ~0xF0003u) | 1u | (1u << 16) | (1u << 18);
            SetThreadContext(t, &dc);
            if (ev.dwDebugEventCode == CREATE_PROCESS_DEBUG_EVENT && ev.u.CreateProcessInfo.hFile)
                CloseHandle(ev.u.CreateProcessInfo.hFile);
        }
        else if (ev.dwDebugEventCode == CREATE_PROCESS_DEBUG_EVENT)
        {
            SIZE_T got;
            ReadProcessMemory(pi.hProcess, (LPCVOID)bp, &original, 1, &got);
            armed = WriteByte(pi.hProcess, bp, 0xCC);
            if (ev.u.CreateProcessInfo.hFile)
                CloseHandle(ev.u.CreateProcessInfo.hFile);
        }
        else if (ev.dwDebugEventCode == LOAD_DLL_DEBUG_EVENT && ev.u.LoadDll.hFile)
            CloseHandle(ev.u.LoadDll.hFile);
        else if (ev.dwDebugEventCode == EXCEPTION_DEBUG_EVENT)
        {
            const EXCEPTION_RECORD &r = ev.u.Exception.ExceptionRecord;
            HANDLE thread = OpenThread(THREAD_ALL_ACCESS, FALSE, ev.dwThreadId);
            CONTEXT c = {};
            c.ContextFlags = CONTEXT_FULL | CONTEXT_DEBUG_REGISTERS;
            GetThreadContext(thread, &c);
            if (watch && r.ExceptionCode == EXCEPTION_SINGLE_STEP)
            {
                DWORD values[64];
                fprintf(out, "%lu eip=%08lx tid=%lu |", hits++, c.Eip, ev.dwThreadId);
                for (int i = 0; i < specCount; ++i)
                {
                    DWORD n = specs[i].count > 64 ? 64 : specs[i].count;
                    DWORD address = specs[i].kind == 's' ? c.Esp + specs[i].addr : specs[i].addr;
                    if (!ReadDwords(pi.hProcess, address, values, n))
                        memset(values, 0xEE, sizeof(values));
                    for (DWORD j = 0; j < n; ++j)
                        fprintf(out, " %08lx", values[j]);
                    fputs(" |", out);
                }
                fputc('\n', out);
                c.Dr6 = 0;
                SetThreadContext(thread, &c);
            }
            else if (r.ExceptionCode == EXCEPTION_BREAKPOINT && (DWORD)r.ExceptionAddress == bp && armed)
            {
                DWORD arg0 = 0, values[64];
                ReadDwords(pi.hProcess, c.Esp + 4, &arg0, 1);
                fprintf(out, "%lu", hits++);
                for (int i = 0; i < specCount; ++i)
                {
                    DWORD n = specs[i].count > 64 ? 64 : specs[i].count;
                    DWORD address = specs[i].kind == 'a' ? arg0 + specs[i].addr :
                                    specs[i].kind == 's' ? c.Esp + specs[i].addr : specs[i].addr;
                    if (specs[i].kind == 'p' && !ReadDwords(pi.hProcess, c.Esp + specs[i].addr, &address, 1))
                        address = 0;
                    if (!ReadDwords(pi.hProcess, address, values, n))
                        memset(values, 0xEE, sizeof(values));
                    for (DWORD j = 0; j < n; ++j)
                        fprintf(out, " %08lx", values[j]);
                    fputs(" |", out);
                }
                fputc('\n', out);
                if (gatePath[0] && flagsAddress)
                {
                    DWORD flags = 0;
                    ReadDwords(pi.hProcess, flagsAddress, &flags, 1);
                    const int want = (flags & 2) == 0;
                    if (want != gateState)
                    {
                        if (want)
                            CloseHandle(CreateFileA(gatePath, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL));
                        else
                            DeleteFileA(gatePath);
                        gateState = want;
                    }
                }
                WriteByte(pi.hProcess, bp, original);
                c.Eip = bp;
                c.EFlags |= 0x100;
                SetThreadContext(thread, &c);
            }
            else if (r.ExceptionCode == EXCEPTION_SINGLE_STEP && armed)
            {
                WriteByte(pi.hProcess, bp, 0xCC);
            }
            else if (r.ExceptionCode == EXCEPTION_ACCESS_VIOLATION)
            {
                fprintf(out, "AV first=%lu eip=%08lx addr=%08lx write=%lu hits=%lu\n",
                        ev.u.Exception.dwFirstChance, c.Eip, r.ExceptionInformation[1],
                        r.ExceptionInformation[0], hits);
                fprintf(out, "eax=%08lx ebx=%08lx ecx=%08lx edx=%08lx esi=%08lx edi=%08lx ebp=%08lx esp=%08lx\n",
                        c.Eax, c.Ebx, c.Ecx, c.Edx, c.Esi, c.Edi, c.Ebp, c.Esp);
                DWORD stack[512];
                if (ReadDwords(pi.hProcess, c.Esp, stack, 512))
                    for (int i = 0; i < 512; ++i)
                        fprintf(out, "stk %08lx: %08lx\n", c.Esp + 4 * i, stack[i]);
                fflush(out);
                TerminateProcess(pi.hProcess, 1);
            }
            else if (r.ExceptionCode != EXCEPTION_BREAKPOINT)
                status = DBG_EXCEPTION_NOT_HANDLED;
            CloseHandle(thread);
        }
        ContinueDebugEvent(ev.dwProcessId, ev.dwThreadId, status);
    }
    fclose(out);
    return 0;
}
