/*
 * DJSync.exe — lanceur portable en UN SEUL FICHIER (Windows).
 *
 * L'application (dossier PyInstaller : DJSync.exe + _internal + tools) est un zip collé à la fin de
 * ce petit exe, suivi d'un bloc de fin :
 *     "DJSYNCPK" | u64 début du zip | u64 taille du zip | version (32 octets, zéros en fin)
 * (cherché dans les 64 derniers Ko : une signature Authenticode peut venir après)
 *
 * Au lancement :
 *   1. si <dossier de l'exe>\.djsync\app\VERSION.txt == version embarquée : on lance l'application ;
 *   2. sinon (premier lancement, exe déplacé seul, dossier supprimé, nouvelle version) : fenêtre de
 *      progression (« installation » ou « mise à jour A -> B », 1.3.0-rc.3), extraction dans .djsync\app.new, remplacement de .djsync\app, puis lancement.
 *      Tout ce qui est dans .djsync est remplacé SAUF .djsync\data (réglages, journal, moteur yt-dlp).
 * .djsync reçoit les attributs « caché » + « système » : l'utilisateur ne voit que DJSync.exe.
 * L'application reçoit DJSYNC_APP_DIR = dossier de ce lanceur (où vivent ses données) et
 * DJSYNC_LAUNCHER = chemin de ce lanceur (pour pouvoir se désinstaller).
 * 1.4.1 (B84) : si le dossier de l'exe n'est pas modifiable (C:\Program Files sans droits
 * d'administrateur, dossier protégé), .djsync va dans %LOCALAPPDATA%\DJSync à la place ; l'application
 * reçoit alors DJSYNC_CONTENTS_DIR = ce dossier (son app\ et son data\). Sur une clé, rien ne change.
 *
 * 1.5.0-rc.4 (C311) : un seul écran de démarrage, dès le clic, dans les couleurs choisies (lues dans
 * <.djsync>\data\splash.txt, écrit par l'application ; sinon celles de Liquid) : logo, nom, version, barre
 * d'avancement et étape (vérification, installation ou mise à jour, démarrage, puis chargement des modules et
 * ouverture de la bibliothèque, envoyés par l'application). L'application reçoit DJSYNC_SPLASH_HWND (fenêtre de
 * l'écran) et y poste WM_APP+1 (wParam : avancement 0-100 de l'application, lParam : étape) puis WM_APP+2 quand
 * sa fenêtre est prête : l'écran se ferme. Il se ferme aussi si l'application s'arrête (ou au bout de 120 s).
 * L'écran natif de PyInstaller (Tcl/Tk) n'existe plus.
 *
 * Compilation (Linux, mingw-w64) : packaging/build_launcher.sh
 */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <stdint.h>
#include <wchar.h>

#include "miniz.h"

#define MAGIC "DJSYNCPK"
#define TRAILER_SIZE (8 + 8 + 8 + 32)
#define CONTENTS L".djsync"

static HWND g_win;

/* ------------------------------------------------------------------ messages */
static void show_error(const wchar_t *msg) {
    OutputDebugStringW(msg);                       /* visible dans un débogueur */
    fwprintf(stderr, L"%ls\n", msg);               /* CI / Wine : sortie d'erreur héritée */
    fflush(stderr);
    if (g_win) ShowWindow(g_win, SW_HIDE);         /* le message passe devant l'écran de démarrage */
    MessageBoxW(NULL, msg, L"DJSync", MB_ICONERROR | MB_OK);
}

static void fail(const wchar_t *what, DWORD code) {
    wchar_t msg[1024];
    swprintf(msg, 1024,
             L"DJSync could not start.\n%ls (error %lu)\n\n"
             L"DJSync n'a pas pu démarrer.\n\n"
             L"Check that the drive is not full or read-only, then try again.\n"
             L"Vérifiez que la clé n'est ni pleine ni protégée en écriture, puis réessayez.",
             what, (unsigned long)code);
    show_error(msg);
}

/* 1.5.0 (B163) : message complet, sans le conseil « clé pleine » (hors sujet quand un fichier est verrouillé) */
static void fail_plain(const wchar_t *en, const wchar_t *fr, DWORD code) {
    wchar_t msg[1024];
    if (code)
        swprintf(msg, 1024, L"DJSync could not start.\n%ls (error %lu)\n\nDJSync n'a pas pu démarrer.\n%ls (erreur %lu)",
                 en, (unsigned long)code, fr, (unsigned long)code);
    else
        swprintf(msg, 1024, L"DJSync could not start.\n%ls\n\nDJSync n'a pas pu démarrer.\n%ls", en, fr);
    show_error(msg);
}

/* ---------------------------------------------------- écran de démarrage (C311) */
/* Étapes (mêmes numéros dans djsync/ui/startup.py) */
#define STEP_CHECK 1
#define STEP_UPDATE 2
#define STEP_START 3
#define STEP_MODULES 4
#define STEP_LIBRARY 5
#define WM_DJ_PROGRESS (WM_APP + 1)
#define WM_DJ_READY (WM_APP + 2)

static HFONT g_font, g_font_bold, g_font_small;
static int g_dpi = 96, g_pct = 0, g_step = STEP_CHECK, g_app_from = 10, g_done = 0, g_french = -1;
static COLORREF g_bg = RGB(0, 0, 0), g_surface = RGB(0x1C, 0x1C, 0x1E), g_text_c = RGB(0xFF, 0xFF, 0xFF),
                g_dim = RGB(0x98, 0x98, 0x9D), g_accent = RGB(0x0A, 0x84, 0xFF);   /* Liquid, sombre (C306) */
static wchar_t g_version[40], g_update_text[256];

static int is_french(void) {
    if (g_french >= 0) return g_french;
    return PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_FRENCH;
}

static UINT screen_dpi(void) {
    typedef UINT(WINAPI * GetDpiForSystemFn)(void);
    GetDpiForSystemFn fn = (GetDpiForSystemFn)(void *)GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetDpiForSystem");
    if (fn) return fn();
    HDC dc = GetDC(NULL);
    UINT dpi = (UINT)GetDeviceCaps(dc, LOGPIXELSY);
    ReleaseDC(NULL, dc);
    return dpi ? dpi : 96;
}

/* « #RRGGBB » -> COLORREF ; 0 si la valeur n'est pas une couleur */
static int parse_color(const char *s, COLORREF *out) {
    unsigned r, g, b;
    if (!s || s[0] != '#' || strlen(s) < 7 || sscanf(s + 1, "%2x%2x%2x", &r, &g, &b) != 3) return 0;
    *out = RGB(r, g, b);
    return 1;
}

/* Couleurs et langue de l'écran : <base>\data\splash.txt (« clé=valeur » par ligne), écrit par l'application.
   Exposé pour les tests. */
void read_look(const wchar_t *base) {
    wchar_t path[MAX_PATH * 2];
    swprintf(path, MAX_PATH * 2, L"%ls\\data\\splash.txt", base);
    HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) return;
    char buf[1024];
    DWORD n = 0;
    ReadFile(h, buf, sizeof(buf) - 1, &n, NULL);
    CloseHandle(h);
    buf[n] = 0;
    char *save = NULL;
    for (char *line = strtok_s(buf, "\r\n", &save); line; line = strtok_s(NULL, "\r\n", &save)) {
        char *eq = strchr(line, '=');
        if (!eq) continue;
        *eq = 0;
        const char *k = line, *v = eq + 1;
        if (!strcmp(k, "bg")) parse_color(v, &g_bg);
        else if (!strcmp(k, "surface")) parse_color(v, &g_surface);
        else if (!strcmp(k, "text")) parse_color(v, &g_text_c);
        else if (!strcmp(k, "dim")) parse_color(v, &g_dim);
        else if (!strcmp(k, "accent")) parse_color(v, &g_accent);
        else if (!strcmp(k, "lang")) g_french = !strcmp(v, "fr");
    }
}

/* Texte d'installation ou de mise à jour : `previous` = version déjà sur la clé ("" si aucune). Exposé pour les
   tests. */
void window_text(const char *previous, const char *version, int french, wchar_t *title, size_t ntitle,
                 wchar_t *text, size_t ntext) {
    wchar_t v[40], old[70];
    MultiByteToWideChar(CP_UTF8, 0, version, -1, v, 40);
    MultiByteToWideChar(CP_UTF8, 0, previous ? previous : "", -1, old, 70);
    swprintf(title, ntitle, L"DJSync %ls", v);
    if (old[0] && wcscmp(old, v))
        swprintf(text, ntext, french ? L"Mise à jour de DJSync %ls → %ls…" : L"Updating DJSync %ls → %ls…", old, v);
    else
        swprintf(text, ntext, french ? L"Installation de DJSync %ls sur cette clé…"
                                     : L"Setting up DJSync %ls on this drive…", v);
}

/* Texte d'une étape (exposé pour les tests) */
const wchar_t *step_text(int step, int french) {
    switch (step) {
    case STEP_CHECK: return french ? L"Vérification…" : L"Checking…";
    case STEP_UPDATE: return g_update_text[0] ? g_update_text : (french ? L"Mise à jour…" : L"Updating…");
    case STEP_START: return french ? L"Démarrage…" : L"Starting…";
    case STEP_MODULES: return french ? L"Chargement des modules…" : L"Loading modules…";
    case STEP_LIBRARY: return french ? L"Ouverture de la bibliothèque…" : L"Opening the library…";
    default: return L"";
    }
}

static COLORREF mix(COLORREF a, COLORREF b, int k_percent) {
    return RGB((GetRValue(a) * (100 - k_percent) + GetRValue(b) * k_percent) / 100,
               (GetGValue(a) * (100 - k_percent) + GetGValue(b) * k_percent) / 100,
               (GetBValue(a) * (100 - k_percent) + GetBValue(b) * k_percent) / 100);
}

#define S(x) MulDiv((x), g_dpi, 96)
#define SPLASH_W 380
#define SPLASH_H 230

static void fill_round(HDC dc, RECT r, int radius, COLORREF c) {
    HBRUSH b = CreateSolidBrush(c);
    HPEN p = CreatePen(PS_SOLID, 1, c);
    HGDIOBJ ob = SelectObject(dc, b), op = SelectObject(dc, p);
    RoundRect(dc, r.left, r.top, r.right, r.bottom, radius, radius);
    SelectObject(dc, ob);
    SelectObject(dc, op);
    DeleteObject(b);
    DeleteObject(p);
}

static void paint(HWND h) {
    PAINTSTRUCT ps;
    HDC wdc = BeginPaint(h, &ps);
    RECT rc;
    GetClientRect(h, &rc);
    int w = rc.right, hh = rc.bottom;
    HDC dc = CreateCompatibleDC(wdc);                     /* dessin hors écran : pas de scintillement */
    HBITMAP bmp = CreateCompatibleBitmap(wdc, w, hh);
    HGDIOBJ old_bmp = SelectObject(dc, bmp);
    HBRUSH bg = CreateSolidBrush(g_surface);
    FillRect(dc, &rc, bg);
    DeleteObject(bg);
    SetBkMode(dc, TRANSPARENT);
    /* logo (icône de l'exe), nom, version */
    int logo = S(56);
    HICON icon = (HICON)LoadImageW(GetModuleHandleW(NULL), MAKEINTRESOURCEW(1), IMAGE_ICON, logo, logo, 0);
    if (icon) {
        DrawIconEx(dc, (w - logo) / 2, S(26), icon, logo, logo, 0, NULL, DI_NORMAL);
        DestroyIcon(icon);
    }
    RECT r = {0, S(88), w, S(120)};
    SelectObject(dc, g_font_bold);
    SetTextColor(dc, g_text_c);
    DrawTextW(dc, L"DJSync", -1, &r, DT_CENTER | DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX);
    r.top = S(120);
    r.bottom = S(140);
    SelectObject(dc, g_font_small);
    SetTextColor(dc, g_accent);
    wchar_t ver[48];
    swprintf(ver, 48, L"v%ls", g_version);
    DrawTextW(dc, ver, -1, &r, DT_CENTER | DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX);
    /* barre d'avancement : piste, puis la part faite dans la couleur choisie */
    int bx = S(40), bw = w - 2 * S(40), by = S(160), bh = S(6);
    RECT track = {bx, by, bx + bw, by + bh};
    fill_round(dc, track, bh, mix(g_surface, g_text_c, 18));
    int done = bw * (g_pct < 0 ? 0 : g_pct > 100 ? 100 : g_pct) / 100;
    if (done > bh) {
        RECT fill = {bx, by, bx + done, by + bh};
        fill_round(dc, fill, bh, g_accent);
    }
    /* étape */
    r.top = by + bh + S(10);
    r.bottom = r.top + S(22);
    r.left = S(16);
    r.right = w - S(16);
    SelectObject(dc, g_font);
    SetTextColor(dc, g_dim);
    DrawTextW(dc, step_text(g_step, is_french()), -1, &r, DT_CENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    /* liseré */
    HPEN pen = CreatePen(PS_SOLID, 1, mix(g_surface, g_text_c, 14));
    HGDIOBJ op = SelectObject(dc, pen), ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
    Rectangle(dc, 0, 0, w, hh);
    SelectObject(dc, op);
    SelectObject(dc, ob);
    DeleteObject(pen);
    BitBlt(wdc, 0, 0, w, hh, dc, 0, 0, SRCCOPY);
    SelectObject(dc, old_bmp);
    DeleteObject(bmp);
    DeleteDC(dc);
    EndPaint(h, &ps);
}

static void splash_set(int pct, int step) {
    if (pct > g_pct || step != g_step) {
        if (pct > g_pct) g_pct = pct > 100 ? 100 : pct;
        if (step) g_step = step;
        if (g_win) InvalidateRect(g_win, NULL, FALSE);
    }
}

static LRESULT CALLBACK wndproc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CLOSE: return 0;                      /* pas d'interruption pendant l'extraction */
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: paint(h); return 0;
    case WM_NCHITTEST: return HTCAPTION;          /* on peut déplacer l'écran */
    case WM_DJ_PROGRESS: {                        /* avancement de l'application, ramené à la fin de la barre */
        int app = (int)w < 0 ? 0 : (int)w > 100 ? 100 : (int)w;
        splash_set(g_app_from + (100 - g_app_from) * app / 100, (int)l);
        return 0;
    }
    case WM_DJ_READY: g_done = 1; return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void pump(void) {
    MSG msg;
    while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
}

static void splash_open(const char *version) {
    MultiByteToWideChar(CP_UTF8, 0, version && version[0] ? version : "", -1, g_version, 40);
    if (g_win) { InvalidateRect(g_win, NULL, FALSE); pump(); return; }
    WNDCLASSW wc = {0};
    wc.lpfnWndProc = wndproc;
    wc.hInstance = GetModuleHandleW(NULL);
    wc.hIcon = LoadIconW(wc.hInstance, MAKEINTRESOURCEW(1));
    wc.hCursor = LoadCursorW(NULL, (LPCWSTR)IDC_APPSTARTING);
    wc.lpszClassName = L"DJSyncSplash";
    RegisterClassW(&wc);
    g_dpi = (int)screen_dpi();
    g_font = CreateFontW(-MulDiv(9, g_dpi, 72), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS,
                         CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    g_font_small = CreateFontW(-MulDiv(9, g_dpi, 72), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET,
                               OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE,
                               L"Segoe UI");
    g_font_bold = CreateFontW(-MulDiv(18, g_dpi, 72), 0, 0, 0, FW_BOLD, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS,
                              CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    int w = S(SPLASH_W), h = S(SPLASH_H);
    RECT work;
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &work, 0);
    int x = work.left + (work.right - work.left - w) / 2, y = work.top + (work.bottom - work.top - h) / 2;
    g_win = CreateWindowExW(WS_EX_TOOLWINDOW, wc.lpszClassName, L"DJSync", WS_POPUP, x, y, w, h, NULL, NULL,
                            wc.hInstance, NULL);
    /* Windows 11 : coins arrondis (dwmapi chargée à la demande : rien à lier) */
    HMODULE dwm = LoadLibraryW(L"dwmapi.dll");
    if (dwm) {
        typedef HRESULT(WINAPI * SetAttrFn)(HWND, DWORD, LPCVOID, DWORD);
        SetAttrFn set_attr = (SetAttrFn)(void *)GetProcAddress(dwm, "DwmSetWindowAttribute");
        int round = 2;                            /* DWMWCP_ROUND */
        if (set_attr) set_attr(g_win, 33, &round, sizeof(round));
    }
    ShowWindow(g_win, SW_SHOWNORMAL);
    UpdateWindow(g_win);
    pump();
}

static void splash_close(void) {
    if (g_win) DestroyWindow(g_win);
    g_win = NULL;
    if (g_font) DeleteObject(g_font);
    if (g_font_bold) DeleteObject(g_font_bold);
    if (g_font_small) DeleteObject(g_font_small);
    g_font = g_font_bold = g_font_small = NULL;
}
#undef S

static int g_total = 1;

static void set_progress(int done) {             /* installation / mise à jour : de 5 à 60 % de la barre */
    splash_set(5 + (int)((long long)done * 55 / g_total), STEP_UPDATE);
    if (g_win) UpdateWindow(g_win);
}

/* ------------------------------------------------------------------ fichiers */
static int make_dirs(wchar_t *path) {            /* crée tous les dossiers de `path` (modifié puis rétabli) */
    for (wchar_t *p = path + 3; *p; p++) {
        if (*p == L'\\') {
            *p = 0;
            CreateDirectoryW(path, NULL);
            *p = L'\\';
        }
    }
    return CreateDirectoryW(path, NULL) || GetLastError() == ERROR_ALREADY_EXISTS;
}

static DWORD g_rm_error;                         /* 1.5.0 (B163) : première erreur de suppression (vrai code) */

static void remove_tree(const wchar_t *path) {
    wchar_t pattern[MAX_PATH * 2];
    swprintf(pattern, MAX_PATH * 2, L"%ls\\*", path);
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW(pattern, &fd);
    if (h != INVALID_HANDLE_VALUE) {
        do {
            if (!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..")) continue;
            wchar_t child[MAX_PATH * 2];
            swprintf(child, MAX_PATH * 2, L"%ls\\%ls", path, fd.cFileName);
            SetFileAttributesW(child, FILE_ATTRIBUTE_NORMAL);
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) remove_tree(child);
            else if (!DeleteFileW(child) && !g_rm_error) g_rm_error = GetLastError();
        } while (FindNextFileW(h, &fd));
        FindClose(h);
    }
    SetFileAttributesW(path, FILE_ATTRIBUTE_NORMAL);
    if (!RemoveDirectoryW(path) && !g_rm_error && GetLastError() != ERROR_FILE_NOT_FOUND
        && GetLastError() != ERROR_PATH_NOT_FOUND)
        g_rm_error = GetLastError();
}

/* 1.5.0 (B163) : programmes lancés depuis <app>\ (ancien DJSync, processus d'analyse, ffmpeg…) encore ouverts.
   kill = 1 : les ferme (TerminateProcess) et attend jusqu'à 5 s chacun. Rend le nombre trouvé. */
static int app_processes(const wchar_t *app, int kill) {
    wchar_t prefix[MAX_PATH * 2];
    swprintf(prefix, MAX_PATH * 2, L"%ls\\", app);
    size_t plen = wcslen(prefix);
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    PROCESSENTRY32W pe;
    pe.dwSize = sizeof(pe);
    int found = 0;
    DWORD me = GetCurrentProcessId();
    for (BOOL more = Process32FirstW(snap, &pe); more; more = Process32NextW(snap, &pe)) {
        if (pe.th32ProcessID == me || !pe.th32ProcessID) continue;
        DWORD rights = PROCESS_QUERY_LIMITED_INFORMATION | (kill ? PROCESS_TERMINATE | SYNCHRONIZE : 0);
        HANDLE ph = OpenProcess(rights, FALSE, pe.th32ProcessID);
        if (!ph) continue;
        wchar_t image[MAX_PATH * 2];
        DWORD n = MAX_PATH * 2;
        if (QueryFullProcessImageNameW(ph, 0, image, &n) && n > plen && !_wcsnicmp(image, prefix, plen)) {
            found++;
            if (kill && TerminateProcess(ph, 1)) WaitForSingleObject(ph, 5000);
        }
        CloseHandle(ph);
    }
    CloseHandle(snap);
    return found;
}

/* 1.5.0 (B163) : attendre (jusqu'à `ms`) qu'il n'y ait plus de programme ouvert dans <app>\ */
static int wait_app_closed(const wchar_t *app, DWORD ms) {
    DWORD t0 = GetTickCount();
    for (;;) {
        if (!app_processes(app, 0)) return 1;
        if (GetTickCount() - t0 >= ms) return 0;
        Sleep(250);
        pump();
    }
}

/* 1.5.0 (B163) : un ancien DJSync tourne encore : on demande s'il faut le fermer. 1 = la voie est libre. */
static int free_old_app(const wchar_t *app) {
    if (wait_app_closed(app, 10000)) return 1;     /* le temps qu'il finisse de se fermer */
    if (g_win) ShowWindow(g_win, SW_HIDE);
    int fr = is_french();
    int r = MessageBoxW(NULL,
                        fr ? L"Une ancienne version de DJSync est encore ouverte (parfois sans fenêtre, par exemple "
                             L"une analyse qui se termine).\n\nLa fermer pour installer la nouvelle version ?"
                           : L"An older DJSync is still running (sometimes without a window, for example an analysis "
                             L"that is finishing).\n\nClose it to install the new version?",
                        L"DJSync", MB_ICONWARNING | MB_YESNO | MB_DEFBUTTON1);
    if (g_win) ShowWindow(g_win, SW_SHOW);
    if (r != IDYES) return 0;
    app_processes(app, 1);
    return wait_app_closed(app, 5000);
}

static size_t write_cb(void *opaque, mz_uint64 ofs, const void *buf, size_t n) {
    DWORD done = 0;
    (void)ofs;                                    /* écriture séquentielle */
    return WriteFile((HANDLE)opaque, buf, (DWORD)n, &done, NULL) ? done : 0;
}

static int read_text(const wchar_t *path, char *out, int size) {
    HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    DWORD n = 0;
    ReadFile(h, out, size - 1, &n, NULL);
    CloseHandle(h);
    out[n] = 0;
    return 1;
}

/* ---------------------------------------------------------------- extraction */
static int extract(const wchar_t *self, uint64_t start, uint64_t size, const wchar_t *base, const char *version,
                   const char *previous) {
    wchar_t staging[MAX_PATH * 2], app[MAX_PATH * 2], data[MAX_PATH * 2];
    swprintf(staging, MAX_PATH * 2, L"%ls\\app.new", base);
    swprintf(app, MAX_PATH * 2, L"%ls\\app", base);
    swprintf(data, MAX_PATH * 2, L"%ls\\data", base);

    FILE *f = _wfopen(self, L"rb");
    if (!f) { fail(L"Cannot read DJSync.exe", GetLastError()); return 0; }
    _fseeki64(f, (long long)start, SEEK_SET);
    mz_zip_archive zip;
    memset(&zip, 0, sizeof(zip));
    if (!mz_zip_reader_init_cfile(&zip, f, size, 0)) {
        fclose(f);
        fail(L"DJSync.exe is damaged: download it again", 0);
        return 0;
    }
    int count = (int)mz_zip_reader_get_num_files(&zip);
    wchar_t title[64];
    window_text(previous, version, is_french(), title, 64, g_update_text, 256);
    g_total = count > 0 ? count : 1;
    splash_open(version);
    splash_set(5, STEP_UPDATE);
    make_dirs((wchar_t *)base);
    remove_tree(staging);
    int ok = make_dirs(staging);
    for (int i = 0; ok && i < count; i++) {
        mz_zip_archive_file_stat st;
        if (!mz_zip_reader_file_stat(&zip, i, &st)) { ok = 0; break; }
        wchar_t rel[MAX_PATH], target[MAX_PATH * 2];
        MultiByteToWideChar(CP_UTF8, 0, st.m_filename, -1, rel, MAX_PATH);
        for (wchar_t *p = rel; *p; p++) if (*p == L'/') *p = L'\\';
        swprintf(target, MAX_PATH * 2, L"%ls\\%ls", staging, rel);
        size_t len = wcslen(target);
        if (st.m_is_directory) {
            if (len && target[len - 1] == L'\\') target[len - 1] = 0;
            make_dirs(target);
        } else {
            wchar_t *slash = wcsrchr(target, L'\\');
            *slash = 0;
            make_dirs(target);
            *slash = L'\\';
            HANDLE h = CreateFileW(target, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
            if (h == INVALID_HANDLE_VALUE) { fail(target, GetLastError()); ok = 0; break; }
            ok = mz_zip_reader_extract_to_callback(&zip, i, write_cb, h, 0);
            CloseHandle(h);
            if (!ok) fail(L"Cannot write the files of DJSync (drive full?)", GetLastError());
        }
        set_progress(i + 1);
        pump();
    }
    mz_zip_reader_end(&zip);
    fclose(f);
    if (!ok) { remove_tree(staging); return 0; }

    /* version, puis remplacement : tout .djsync sauf data (anciennes versions, ancienne disposition) */
    wchar_t stamp[MAX_PATH * 2];
    swprintf(stamp, MAX_PATH * 2, L"%ls\\VERSION.txt", staging);
    HANDLE h = CreateFileW(stamp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD n;
    if (h != INVALID_HANDLE_VALUE) { WriteFile(h, version, (DWORD)strlen(version), &n, NULL); CloseHandle(h); }

    /* 1.5.0 (B163) : rien n'est effacé tant qu'un ancien DJSync tourne (sinon l'ancienne version était à moitié
       effacée puis le remplacement échouait, avec un code d'erreur sans rapport) */
    if (GetFileAttributesW(app) != INVALID_FILE_ATTRIBUTES && !free_old_app(app)) {
        remove_tree(staging);
        fail_plain(L"An older DJSync is still open: close it (or restart the computer), then start DJSync again.",
                   L"Une ancienne version de DJSync est encore ouverte : fermez-la (ou redémarrez l'ordinateur), "
                   L"puis relancez DJSync.", 0);
        return 0;
    }
    wchar_t pattern[MAX_PATH * 2];
    swprintf(pattern, MAX_PATH * 2, L"%ls\\*", base);
    WIN32_FIND_DATAW fd;
    HANDLE fh = FindFirstFileW(pattern, &fd);
    if (fh != INVALID_HANDLE_VALUE) {
        do {
            if (!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..") || !_wcsicmp(fd.cFileName, L"data")
                || !_wcsicmp(fd.cFileName, L"app.new")) continue;
            wchar_t child[MAX_PATH * 2];
            swprintf(child, MAX_PATH * 2, L"%ls\\%ls", base, fd.cFileName);
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) remove_tree(child);
            else { SetFileAttributesW(child, FILE_ATTRIBUTE_NORMAL); DeleteFileW(child); }
        } while (FindNextFileW(fh, &fd));
        FindClose(fh);
    }
    /* 1.5.0 (B163) : un fichier encore verrouillé (antivirus, Explorateur) : on réessaie pendant 10 s */
    g_rm_error = 0;
    for (DWORD t0 = GetTickCount(); GetFileAttributesW(app) != INVALID_FILE_ATTRIBUTES && GetTickCount() - t0 < 10000;) {
        g_rm_error = 0;
        remove_tree(app);
        if (GetFileAttributesW(app) == INVALID_FILE_ATTRIBUTES) break;
        Sleep(500);
        pump();
    }
    DWORD err = 0;
    if (GetFileAttributesW(app) != INVALID_FILE_ATTRIBUTES) err = g_rm_error ? g_rm_error : ERROR_SHARING_VIOLATION;
    else if (!MoveFileExW(staging, app, 0)) err = GetLastError();
    if (err) {
        fail_plain(L"A file of the previous version is still in use (antivirus, Explorer window or older DJSync): "
                   L"close it or restart the computer, then start DJSync again.",
                   L"Un fichier de l'ancienne version est encore utilisé (antivirus, fenêtre de l'Explorateur ou "
                   L"ancien DJSync) : fermez-le ou redémarrez l'ordinateur, puis relancez DJSync.", err);
        return 0;
    }
    (void)data;
    return 1;
}

/* 1.4.1 (B84) : peut-on écrire dans ce dossier ? (fichier d'essai, effacé à la fermeture) */
static int writable(const wchar_t *folder) {
    wchar_t probe[MAX_PATH * 2];
    swprintf(probe, MAX_PATH * 2, L"%ls\\.djsync-write-test-%lu", folder, (unsigned long)GetCurrentProcessId());
    HANDLE h = CreateFileW(probe, GENERIC_WRITE, 0, NULL, CREATE_NEW,
                           FILE_ATTRIBUTE_TEMPORARY | FILE_ATTRIBUTE_HIDDEN | FILE_FLAG_DELETE_ON_CLOSE, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    CloseHandle(h);
    return 1;
}

/* ------------------------------------------------------------------- lancement */
int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, LPWSTR args, int show) {
    (void)inst; (void)prev; (void)show;
    wchar_t self[MAX_PATH * 2], dir[MAX_PATH * 2], base[MAX_PATH * 2], exe[MAX_PATH * 2], stamp[MAX_PATH * 2];
    DWORD len = GetModuleFileNameW(NULL, self, MAX_PATH * 2);
    if (!len || len >= MAX_PATH * 2) { fail(L"Path too long", 0); return 1; }
    wcscpy(dir, self);
    *wcsrchr(dir, L'\\') = 0;
    swprintf(base, MAX_PATH * 2, L"%ls\\%ls", dir, CONTENTS);
    /* 1.4.1 (B84) : .djsync déjà là et modifiable, ou dossier de l'exe modifiable : comme avant ;
       sinon %LOCALAPPDATA%\DJSync (l'exe peut rester dans Program Files) */
    int moved = 0;
    DWORD attrs = GetFileAttributesW(base);
    int exists = attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY);
    if (!(exists ? writable(base) : writable(dir))) {
        wchar_t local[MAX_PATH * 2];
        DWORD n = GetEnvironmentVariableW(L"LOCALAPPDATA", local, MAX_PATH * 2);
        if (!n || n >= MAX_PATH * 2) {
            fail(L"This folder is read-only: put DJSync.exe in Documents or on the Desktop.\n"
                 L"Ce dossier est protégé : placez DJSync.exe dans Documents ou sur le Bureau.", 0);
            return 1;
        }
        swprintf(base, MAX_PATH * 2, L"%ls\\DJSync", local);
        if (!CreateDirectoryW(base, NULL) && GetLastError() != ERROR_ALREADY_EXISTS) {
            fail(L"This folder is read-only: put DJSync.exe in Documents or on the Desktop.\n"
                 L"Ce dossier est protégé : placez DJSync.exe dans Documents ou sur le Bureau.", GetLastError());
            return 1;
        }
        moved = 1;
    }
    read_look(base);                               /* 1.5.0-rc.4 (C311) : couleurs et langue choisies */
    swprintf(exe, MAX_PATH * 2, L"%ls\\app\\DJSync.exe", base);
    swprintf(stamp, MAX_PATH * 2, L"%ls\\app\\VERSION.txt", base);

    /* bloc de fin : normalement les 56 derniers octets ; un exe signé (Authenticode) a ensuite sa
       signature en fin de fichier, on le cherche donc dans les 64 derniers Ko */
    HANDLE h = CreateFileW(self, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) { fail(L"Cannot read DJSync.exe", GetLastError()); return 1; }
    LARGE_INTEGER fsize;
    GetFileSizeEx(h, &fsize);
    DWORD tail_len = fsize.QuadPart < 65536 ? (DWORD)fsize.QuadPart : 65536;
    unsigned char *tail = (unsigned char *)HeapAlloc(GetProcessHeap(), 0, tail_len);
    LARGE_INTEGER pos;
    pos.QuadPart = fsize.QuadPart - tail_len;
    DWORD got = 0;
    SetFilePointerEx(h, pos, NULL, FILE_BEGIN);
    ReadFile(h, tail, tail_len, &got, NULL);
    CloseHandle(h);
    uint64_t start = 0, size = 0;
    char version[33] = {0};
    int found = 0;
    for (long i = (long)got - TRAILER_SIZE; i >= 0 && !found; i--) {
        if (memcmp(tail + i, MAGIC, 8)) continue;
        memcpy(&start, tail + i + 8, 8);
        memcpy(&size, tail + i + 16, 8);
        if (start + size == (uint64_t)(pos.QuadPart + i)) {       /* le zip finit juste avant le bloc */
            memcpy(version, tail + i + 24, 32);
            found = 1;
        }
    }
    HeapFree(GetProcessHeap(), 0, tail);
    if (!found) { fail(L"DJSync.exe is incomplete: download it again", 0); return 1; }
    splash_open(version);                          /* 1.5.0-rc.4 (C311) : l'écran, dès le clic */
    splash_set(3, STEP_CHECK);

    char current[64] = {0};
    int ready = GetFileAttributesW(exe) != INVALID_FILE_ATTRIBUTES && read_text(stamp, current, sizeof(current))
                && !strcmp(current, version);
    if (!ready) {
        if (!extract(self, start, size, base, version, current)) { splash_close(); return 1; }
        g_app_from = 65;                           /* la suite de la barre : démarrage de l'application */
    }
    splash_set(ready ? 8 : 62, STEP_START);
    if (!moved)                                    /* %LOCALAPPDATA%\DJSync reste un dossier normal */
        SetFileAttributesW(base, FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM | FILE_ATTRIBUTE_DIRECTORY);

    SetEnvironmentVariableW(L"DJSYNC_APP_DIR", dir);
    SetEnvironmentVariableW(L"DJSYNC_CONTENTS_DIR", moved ? base : NULL);   /* 1.4.1 (B84) */
    SetEnvironmentVariableW(L"DJSYNC_LAUNCHER", self);           /* V1.2.0 : « Retirer DJSync de cette clé » */
    wchar_t hwnd_text[32];                                       /* 1.5.0-rc.4 (C311) : avancement de l'app */
    swprintf(hwnd_text, 32, L"%llu", (unsigned long long)(uintptr_t)g_win);
    SetEnvironmentVariableW(L"DJSYNC_SPLASH_HWND", g_win ? hwnd_text : NULL);
    wchar_t cmd[32768];
    swprintf(cmd, 32768, L"\"%ls\" %ls", exe, args ? args : L"");
    STARTUPINFOW si = {sizeof(si)};
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi)) {
        fail(L"Cannot start DJSync", GetLastError());
        splash_close();
        return 1;
    }
    /* 1.3.2 (B36) : Windows ne laisse passer au premier plan que le programme lancé par l'utilisateur ;
       le lanceur transmet ce droit à DJSync, sinon sa fenêtre s'ouvre derrière l'Explorateur. */
    AllowSetForegroundWindow(pi.dwProcessId);
    /* 1.5.0-rc.4 (C311) : l'écran reste là, l'application y envoie son avancement ; il se ferme quand sa fenêtre
       est prête, si elle s'arrête, ou au bout de 120 s */
    DWORD started = GetTickCount();
    while (g_win && !g_done && GetTickCount() - started < 120000) {
        DWORD r = MsgWaitForMultipleObjects(1, &pi.hProcess, FALSE, 250, QS_ALLINPUT);
        if (r == WAIT_OBJECT_0) break;                 /* l'application s'est arrêtée */
        pump();
    }
    splash_close();
    DWORD code = 0;
    wchar_t flag[8];
    if (GetEnvironmentVariableW(L"DJSYNC_SELFTEST", flag, 8)) {   /* CI : attendre le résultat de l'autotest */
        WaitForSingleObject(pi.hProcess, INFINITE);
        GetExitCodeProcess(pi.hProcess, &code);
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)code;
}
