#define UNICODE
#include <windows.h>
#include <sddl.h>
#include <userenv.h>
#include <cstdio>
#include <string>
#include <vector>
#pragma comment(lib, "userenv.lib")
#pragma comment(lib, "advapi32.lib")

// Test-only broker. Its only child is a fixed qa.cmd inside a disposable fixture.
int wmain(int argc, wchar_t** argv) {
    if (argc < 3) return 2;
    const std::wstring mode = argv[1];
    const wchar_t* profile = argv[2];
    PSID sid = nullptr;
    if (mode == L"create") {
        HRESULT hr = CreateAppContainerProfile(profile, profile, L"Offline Unreal QA", nullptr, 0, &sid);
        if (FAILED(hr)) {
            std::fwprintf(stderr, L"CreateAppContainerProfile failed: %08lx\n", hr);
            return 1;
        }
        LPWSTR text = nullptr;
        if (!ConvertSidToStringSidW(sid, &text)) return 1;
        std::wprintf(L"%ls\n", text);
        LocalFree(text);
        FreeSid(sid);
        return 0;
    }
    if (mode == L"remove") return FAILED(DeleteAppContainerProfile(profile));
    if (mode != L"run" || argc != 4) return 2;
    if (FAILED(DeriveAppContainerSidFromAppContainerName(profile, &sid))) return 1;
    SECURITY_CAPABILITIES capabilities = {};
    capabilities.AppContainerSid = sid;
    STARTUPINFOEXW startup = {};
    startup.StartupInfo.cb = sizeof(startup);
    SIZE_T size = 0;
    InitializeProcThreadAttributeList(nullptr, 1, 0, &size);
    std::vector<BYTE> buffer(size);
    startup.lpAttributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(buffer.data());
    if (!InitializeProcThreadAttributeList(startup.lpAttributeList, 1, 0, &size) ||
        !UpdateProcThreadAttribute(startup.lpAttributeList, 0, PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES,
                                   &capabilities, sizeof(capabilities), nullptr, nullptr)) return 1;
    wchar_t system[MAX_PATH] = {};
    if (!GetSystemDirectoryW(system, MAX_PATH)) return 1;
    std::wstring command = std::wstring(system) + L"\\cmd.exe";
    wchar_t arguments[] = L"cmd.exe /d /c qa.cmd";
    PROCESS_INFORMATION child = {};
    BOOL started = CreateProcessW(command.c_str(), arguments, nullptr, nullptr, FALSE,
                                  EXTENDED_STARTUPINFO_PRESENT | CREATE_NO_WINDOW, nullptr, argv[3],
                                  &startup.StartupInfo, &child);
    DeleteProcThreadAttributeList(startup.lpAttributeList);
    FreeSid(sid);
    if (!started) {
        std::fwprintf(stderr, L"CreateProcessW failed: %lu\n", GetLastError());
        return 1;
    }
    WaitForSingleObject(child.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(child.hProcess, &code);
    CloseHandle(child.hThread);
    CloseHandle(child.hProcess);
    return static_cast<int>(code);
}
