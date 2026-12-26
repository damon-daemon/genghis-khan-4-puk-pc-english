/* CK4MM.DLL: stands in for WINMM.dll in KOEICDA.DLL (setup_test.py renames that import).
 * The MCI "cdaudio" commands play the ripped CD tracks, MUSIC\TRACKnn.BIN (raw 44.1 kHz 16-bit stereo
 * with the 2 s pregap in front); everything else goes to the real winmm (see sk2mm.def). */
#include <windows.h>
#include <mmsystem.h>
#define CDID   0x4344
#define SECTOR 2352
#define PREGAP (150 * SECTOR)
#define LAST   19
#define NBUF   6
#define BUFSZ  (SECTOR * 10)                 /* 10 frames = 0.13 s */

static CRITICAL_SECTION cs;
static char dir[MAX_PATH];
static DWORD timefmt = MCI_FORMAT_MSF, cur_track = 1;
static volatile LONG stop_req, mode = MCI_MODE_STOP;
static HANDLE thread, wake;
static HWAVEOUT wo;
static struct { DWORD track, from, to; } job;   /* from/to in CD frames inside the track */
static char bufs[NBUF][BUFSZ];

static HANDLE open_track(DWORD t)
{
    char p[MAX_PATH + 32];
    wsprintfA(p, "%s\\MUSIC\\TRACK%02u.BIN", dir, t);
    return CreateFileA(p, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
}
static DWORD frames(DWORD t)
{
    HANDLE f; DWORD n;
    if (t < 2 || t > LAST || (f = open_track(t)) == INVALID_HANDLE_VALUE) return 0;
    n = GetFileSize(f, NULL); CloseHandle(f);
    return n > PREGAP ? (n - PREGAP) / SECTOR : 0;
}
static DWORD WINAPI player(void *arg)
{
    WAVEHDR h[NBUF]; HANDLE f; DWORD i, n, left = (job.to - job.from) * SECTOR; int eof = 0, busy;
    for (i = 0; i < NBUF; i++) {
        h[i].lpData = bufs[i]; h[i].dwBufferLength = BUFSZ; h[i].dwFlags = 0; h[i].dwLoops = 0;
        waveOutPrepareHeader(wo, &h[i], sizeof h[i]); h[i].dwFlags |= WHDR_DONE;
    }
    f = open_track(job.track);
    if (f == INVALID_HANDLE_VALUE) eof = 1;
    else SetFilePointer(f, PREGAP + job.from * SECTOR, NULL, FILE_BEGIN);
    while (!stop_req) {
        for (busy = i = 0; i < NBUF; i++) {
            if (!(h[i].dwFlags & WHDR_DONE)) { busy = 1; continue; }
            if (eof) continue;
            n = left < BUFSZ ? left : BUFSZ;
            if (!n || !ReadFile(f, bufs[i], n, &n, NULL) || !n) { eof = 1; continue; }
            left -= n; h[i].dwBufferLength = n; h[i].dwFlags &= ~WHDR_DONE;
            if (waveOutWrite(wo, &h[i], sizeof h[i])) { h[i].dwFlags |= WHDR_DONE; eof = 1; }
            else busy = 1;
        }
        if (eof && !busy) break;
        WaitForSingleObject(wake, 100);
    }
    waveOutReset(wo);
    for (i = 0; i < NBUF; i++) waveOutUnprepareHeader(wo, &h[i], sizeof h[i]);
    if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
    mode = MCI_MODE_STOP;
    return 0;
}
static void stop(void)
{
    if (thread) {
        stop_req = 1; SetEvent(wake);
        WaitForSingleObject(thread, INFINITE); CloseHandle(thread); thread = NULL;
    }
    if (wo) { waveOutClose(wo); wo = NULL; }
    mode = MCI_MODE_STOP;
}
static DWORD msf(DWORD f) { return MCI_MAKE_MSF(f / 4500, f / 75 % 60, f % 75); }
static DWORD play(DWORD fl, const MCI_PLAY_PARMS *p)
{
    WAVEFORMATEX w; DWORD id, len;
    if (!(fl & MCI_FROM)) {                     /* no start position: resume, or replay */
        if (mode == MCI_MODE_PAUSE) { waveOutRestart(wo); mode = MCI_MODE_PLAY; return 0; }
        if (mode == MCI_MODE_PLAY) return 0;
        job.track = cur_track; job.from = 0;
    } else {
        job.track = MCI_TMSF_TRACK(p->dwFrom);
        job.from = (MCI_TMSF_MINUTE(p->dwFrom) * 60 + MCI_TMSF_SECOND(p->dwFrom)) * 75 + MCI_TMSF_FRAME(p->dwFrom);
    }
    stop();
    if (!(len = frames(job.track))) return MCIERR_OUTOFRANGE;
    job.to = len;
    if ((fl & MCI_TO) && MCI_TMSF_TRACK(p->dwTo) == job.track) {
        DWORD to = (MCI_TMSF_MINUTE(p->dwTo) * 60 + MCI_TMSF_SECOND(p->dwTo)) * 75 + MCI_TMSF_FRAME(p->dwTo);
        if (to < len) job.to = to;
    }
    if (job.from >= job.to) return MCIERR_OUTOFRANGE;
    w.wFormatTag = WAVE_FORMAT_PCM; w.nChannels = 2; w.nSamplesPerSec = 44100; w.wBitsPerSample = 16;
    w.nBlockAlign = 4; w.nAvgBytesPerSec = 176400; w.cbSize = 0;
    if (waveOutOpen(&wo, WAVE_MAPPER, &w, (DWORD_PTR)wake, 0, CALLBACK_EVENT)) { wo = NULL; return MCIERR_HARDWARE; }
    cur_track = job.track; stop_req = 0; mode = MCI_MODE_PLAY;
    if (!(thread = CreateThread(NULL, 0, player, NULL, 0, &id))) { stop(); return MCIERR_OUT_OF_MEMORY; }
    SetThreadPriority(thread, THREAD_PRIORITY_ABOVE_NORMAL);
    return 0;
}
static DWORD status(DWORD fl, MCI_STATUS_PARMS *p)
{
    DWORD t, n;
    if (!(fl & MCI_STATUS_ITEM)) return MCIERR_MISSING_PARAMETER;
    switch (p->dwItem) {
    case MCI_STATUS_MEDIA_PRESENT: case MCI_STATUS_READY: p->dwReturn = TRUE; return 0;
    case MCI_STATUS_NUMBER_OF_TRACKS: p->dwReturn = LAST; return 0;
    case MCI_STATUS_CURRENT_TRACK: p->dwReturn = cur_track; return 0;
    case MCI_STATUS_MODE: p->dwReturn = mode; return 0;
    case MCI_STATUS_TIME_FORMAT: p->dwReturn = timefmt; return 0;
    case MCI_STATUS_LENGTH:
        if (fl & MCI_TRACK) n = frames(p->dwTrack);
        else for (n = 0, t = 2; t <= LAST; t++) n += frames(t);
        p->dwReturn = msf(n); return 0;
    case MCI_STATUS_POSITION: p->dwReturn = cur_track; return 0;
    }
    return MCIERR_UNSUPPORTED_FUNCTION;
}
MCIERROR WINAPI cdSendCommandA(MCIDEVICEID id, UINT msg, DWORD_PTR fl, DWORD_PTR parm)
{
    DWORD r = 0;
    if (msg == MCI_SYSINFO && LOWORD(((MCI_SYSINFO_PARMSA *)parm)->wDeviceType) == MCI_DEVTYPE_CD_AUDIO) {
        MCI_SYSINFO_PARMSA *q = (void *)parm;
        if (fl & MCI_SYSINFO_QUANTITY) *(DWORD *)q->lpstrReturn = 1;    /* one drive ... */
        else lstrcpynA(q->lpstrReturn, "cdaudio", q->dwRetSize);        /* ... called cdaudio */
        return 0;
    }
    if (msg == MCI_OPEN && (fl & MCI_OPEN_TYPE) && (fl & MCI_OPEN_TYPE_ID) &&
        LOWORD(((MCI_OPEN_PARMSA *)parm)->lpstrDeviceType) == MCI_DEVTYPE_CD_AUDIO) {
        ((MCI_OPEN_PARMSA *)parm)->wDeviceID = CDID;
        return 0;
    }
    if (id != CDID) return mciSendCommandA(id, msg, fl, parm);
    EnterCriticalSection(&cs);
    switch (msg) {
    case MCI_PLAY:   r = play(fl, (void *)parm); break;
    case MCI_STOP: case MCI_CLOSE: stop(); break;
    case MCI_PAUSE:  if (mode == MCI_MODE_PLAY) { waveOutPause(wo); mode = MCI_MODE_PAUSE; } break;
    case MCI_RESUME: if (mode == MCI_MODE_PAUSE) { waveOutRestart(wo); mode = MCI_MODE_PLAY; } break;
    case MCI_SET:    if (fl & MCI_SET_TIME_FORMAT) timefmt = ((MCI_SET_PARMS *)parm)->dwTimeFormat; break;
    case MCI_STATUS: r = status(fl, (void *)parm); break;
    default: r = MCIERR_UNSUPPORTED_FUNCTION;
    }
    LeaveCriticalSection(&cs);
    return r;
}
/* Test only: if SPEED.TXT (a digit 1-9) lies next to the game, its GetTickCount and Sleep run that many times faster; read again every
 * 0.2 s, so dump/watch.py can go fast between events and slow while something is shown. */
static volatile LONG factor = 1;
static DWORD real0, virt0, look;
static int read_speed(void)
{
    char p[MAX_PATH + 32], c = 0; DWORD n = 0; HANDLE f;
    wsprintfA(p, "%s\\SPEED.TXT", dir);
    f = CreateFileA(p, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) return 0;
    ReadFile(f, &c, 1, &n, NULL); CloseHandle(f);
    return n && c >= '1' && c <= '9' ? c - '0' : 1;
}
static DWORD WINAPI fast_tick(void)
{
    DWORD t, v; int k;
    EnterCriticalSection(&cs);
    t = GetTickCount(); v = virt0 + (t - real0) * factor;
    if (t - look > 200) { look = t; k = read_speed(); real0 = t; virt0 = v; factor = k ? k : 1; }
    LeaveCriticalSection(&cs);
    return v;
}
static void WINAPI fast_sleep(DWORD ms) { Sleep(ms == INFINITE || ms < 2 ? ms : (ms + factor - 1) / factor); }
static void speed_init(void)
{
    char *exe = (char *)GetModuleHandleA(NULL); DWORD old, *iat = (DWORD *)(exe + 0x13e558);   /* Sleep, GetTickCount */
    HMODULE k = GetModuleHandleA("kernel32.dll");
    if (!read_speed() || iat[0] != (DWORD)GetProcAddress(k, "Sleep") || iat[1] != (DWORD)GetProcAddress(k, "GetTickCount")) return;
    real0 = virt0 = look = GetTickCount();
    VirtualProtect(iat, 8, PAGE_READWRITE, &old); iat[0] = (DWORD)fast_sleep; iat[1] = (DWORD)fast_tick; VirtualProtect(iat, 8, old, &old);
}
BOOL WINAPI DllMain(HINSTANCE h, DWORD why, void *x)
{
    int i, n = 0;
    if (why == DLL_PROCESS_ATTACH) {
        InitializeCriticalSection(&cs); wake = CreateEventA(NULL, FALSE, FALSE, NULL);
        GetModuleFileNameA(h, dir, MAX_PATH);
        for (i = 0; dir[i]; i++) if (dir[i] == '\\') n = i;
        dir[n] = 0; speed_init();
    }
    return TRUE;
}
