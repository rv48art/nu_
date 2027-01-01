/* SPDX-License-Identifier: GPL-3.0-or-later
   A fixed-program reader. Input arrives through a picker, a local drop or an explicit CLI request. */
#define UNICODE 1
#define _UNICODE 1
#define WIN32_LEAN_AND_MEAN
#define WINVER 0x0A00
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <commdlg.h>
#include <shellapi.h>
#include <process.h>
#include <stdlib.h>
#include <stdio.h>
#include <wchar.h>
#include "file.h"

#define READY (WM_APP+10)
#define PICK 20
static HINSTANCE app;
static HWND result,choose;
static HFONT heading,body,small;
static HBRUSH bg,ink;
static wchar_t title[128]=L"nu_ reader";
static const wchar_t *hints[]={L"File details   /   64 MiB",L"Text lines   /   4 MiB",L"Raw bytes   /   1 MiB"};
static const wchar_t *hint;
static unsigned mode;
static int scale=96;
static int running;
static char *text;
static size_t amount;
static const void *code;
static DWORD length;
static wchar_t path[32768],label[320],message[330];
static const wchar_t *next_hint;

static const void *resource(int id,DWORD *n){
    HRSRC r=FindResourceW(app,MAKEINTRESOURCEW(id),RT_RCDATA);
    if(!r)return NULL;
    *n=SizeofResource(app,r);
    HGLOBAL h=LoadResource(app,r);
    return h?LockResource(h):NULL;
}
static int read_one(const wchar_t *file){
    Document d;
    text=NULL;amount=0;
    wcscpy(message,L"Check the local file, its extension and size. A nu_ copy must have two matching checksums.");
    if(!open_input(file,mode,&d))return 2;
    int success=emit_input(code,length,mode,&d,&text,&amount);
    free(d.data);
    if(!success){
        wcscpy(message,mode==LINES?
            L"Check the program and the text. Use UTF-8 without NUL and up to 8,192 lines of at most 4,096 bytes.":
            L"Check the program, its input mode and output length.");
        return 3;
    }
    wchar_t original[245];
    if(!MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,d.name,-1,original,245))return 4;
    swprintf(label,320,L"%ls   /   %u B",original,d.size);
    return 0;
}
static unsigned __stdcall worker(void *arg){
    int status=read_one(path);
    PostMessageW((HWND)arg,READY,(WPARAM)status,0);
    return 0;
}
static int px(int logical){return MulDiv(logical,scale,96);}
static HFONT font(int size,int weight){
    return CreateFontW(-px(size),0,0,0,weight,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,
                       CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,FIXED_PITCH,L"nu_ Mono");
}
static void fonts(HWND w){
    HFONT prior=body;
    if(heading)DeleteObject(heading);
    if(small)DeleteObject(small);
    scale=GetDpiForWindow(w);if(!scale)scale=96;
    body=font(17,FW_NORMAL);heading=font(28,FW_BOLD);small=font(14,FW_NORMAL);
    SendMessageW(result,WM_SETFONT,(WPARAM)body,TRUE);
    SendMessageW(choose,WM_SETFONT,(WPARAM)body,TRUE);
    if(prior)DeleteObject(prior);
}
static void layout(HWND w){
    RECT r;GetClientRect(w,&r);
    int h=r.bottom-px(206),width=r.right-px(88);
    MoveWindow(result,px(44),px(123),width>0?width:0,h>0?h:0,TRUE);
    MoveWindow(choose,r.right-px(205),r.bottom-px(59),px(177),px(38),TRUE);
    InvalidateRect(w,NULL,TRUE);
}
static void begin(HWND w){
    if(running)return;
    running=1;
    SetWindowTextW(result,L"Checking the selected file…");
    EnableWindow(choose,FALSE);
    hint=L"Reading locally…";InvalidateRect(w,NULL,TRUE);
    uintptr_t h=_beginthreadex(NULL,0,worker,w,0,NULL);
    if(h)CloseHandle((HANDLE)h);
    else{
        running=0;EnableWindow(choose,TRUE);hint=L"Try again";
        SetWindowTextW(result,L"Unable to start the reader.");
    }
}
static void pick(HWND w){
    if(running)return;
    path[0]=0;
    OPENFILENAMEW p={0};
    p.lStructSize=sizeof p;p.hwndOwner=w;
    p.lpstrTitle=L"Choose one file";p.lpstrFilter=L"All files\0*.*\0nu_ files\0*.nuimg;*.nuaud;*.nuvid;*.nuapp;*.nufile\0\0";
    p.lpstrFile=path;p.nMaxFile=32768;
    p.Flags=OFN_EXPLORER|OFN_NOCHANGEDIR|OFN_DONTADDTORECENT|OFN_FILEMUSTEXIST|OFN_PATHMUSTEXIST|OFN_HIDEREADONLY;
    if(GetOpenFileNameW(&p))begin(w);
}
static int show_output(void){
    if(!amount){SetWindowTextW(result,L"Program completed without printed output.");return 1;}
    wchar_t *s=calloc(amount+1,sizeof *s),*o=calloc(2*amount+1,sizeof *o);
    if(!s||!o){free(s);free(o);return 0;}
    int n=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,text,(int)amount,s,(int)amount);
    size_t cursor=0;
    for(int i=0;i<n;i++){
        if(s[i]=='\n'&&(!i||s[i-1]!='\r'))o[cursor++]='\r';
        o[cursor++]=s[i];
    }
    BOOL ok=n>0&&SetWindowTextW(result,o);
    free(o);free(s);
    return ok;
}
static LRESULT CALLBACK window(HWND w,UINT msg,WPARAM wp,LPARAM lp){
    switch(msg){
        case WM_CREATE:
            result=CreateWindowExW(0,L"EDIT",L"Choose one file or drop it here.\r\n\r\nThe program reads a local copy. The original stays unchanged.",
                 WS_CHILD|WS_VISIBLE|WS_VSCROLL|WS_TABSTOP|ES_MULTILINE|ES_READONLY|ES_AUTOVSCROLL,
                 0,0,0,0,w,(HMENU)(INT_PTR)10,app,NULL);
            choose=CreateWindowExW(0,L"BUTTON",L"Choose a file",WS_CHILD|WS_VISIBLE|WS_TABSTOP|BS_OWNERDRAW,
                 0,0,0,0,w,(HMENU)(INT_PTR)PICK,app,NULL);
            if(!result||!choose)return -1;
            SendMessageW(result,EM_SETLIMITTEXT,150000,0);
            fonts(w);DragAcceptFiles(w,TRUE);return 0;
        case WM_COMMAND:
            if(LOWORD(wp)==PICK&&HIWORD(wp)==BN_CLICKED)pick(w);
            return 0;
        case WM_DROPFILES:{
            HDROP h=(HDROP)wp;
            if(!running&&DragQueryFileW(h,0xffffffff,NULL,0)==1&&DragQueryFileW(h,0,NULL,0)<32768&&
               DragQueryFileW(h,0,path,32768))begin(w);
            DragFinish(h);return 0;
        }
        case READY:
            if(!running)return 0;
            running=0;EnableWindow(choose,TRUE);
            next_hint=label;
            if(wp||!show_output()){
                SetWindowTextW(result,wp?message:L"Unable to show the result.");next_hint=L"File was not processed";
            }
            hint=next_hint;
            SetFocus(result);InvalidateRect(w,NULL,TRUE);return 0;
        case WM_SIZE:layout(w);return 0;
        case WM_DPICHANGED:{
            RECT *r=(RECT*)lp;fonts(w);
            SetWindowPos(w,NULL,r->left,r->top,r->right-r->left,r->bottom-r->top,SWP_NOACTIVATE|SWP_NOZORDER);
            return 0;
        }
        case WM_SETFOCUS:SetFocus(running?result:choose);return 0;
        case WM_GETMINMAXINFO:{
            MINMAXINFO *m=(MINMAXINFO*)lp;m->ptMinTrackSize.x=px(440);m->ptMinTrackSize.y=px(335);return 0;
        }
        case WM_DRAWITEM:{
            if(wp!=PICK)break;
            DRAWITEMSTRUCT *b=(DRAWITEMSTRUCT*)lp;
            RECT r=b->rcItem;HDC dc=b->hDC;
            HBRUSH white=CreateSolidBrush((b->itemState&(ODS_SELECTED|ODS_DISABLED))?RGB(173,174,175):RGB(248,248,248));
            FillRect(dc,&r,white);DeleteObject(white);
            SetBkMode(dc,TRANSPARENT);SetTextColor(dc,RGB(12,13,14));
            HGDIOBJ old=SelectObject(dc,body);
            DrawTextW(dc,L"Choose a file",-1,&r,DT_CENTER|DT_VCENTER|DT_SINGLELINE|DT_NOPREFIX);
            if(b->itemState&ODS_FOCUS){InflateRect(&r,-3,-3);DrawFocusRect(dc,&r);}
            SelectObject(dc,old);return TRUE;
        }
        case WM_PAINT:{
            PAINTSTRUCT paint;HDC dc=BeginPaint(w,&paint);
            RECT r;GetClientRect(w,&r);FillRect(dc,&r,bg);
            SetBkMode(dc,TRANSPARENT);HGDIOBJ old=SelectObject(dc,small);
            SetTextColor(dc,RGB(181,183,187));
            wchar_t head[96];swprintf(head,96,L"nu_   /   %ls",hints[mode]);
            TextOutW(dc,px(29),px(26),head,(int)wcslen(head));
            SelectObject(dc,heading);SetTextColor(dc,RGB(249,249,249));
            RECT name={px(28),px(52),r.right-px(28),px(96)};
            DrawTextW(dc,title,-1,&name,DT_SINGLELINE|DT_END_ELLIPSIS|DT_NOPREFIX);
            RECT paper={px(28),px(105),r.right-px(28),r.bottom-px(71)};
            FillRect(dc,&paper,ink);
            SelectObject(dc,small);SetTextColor(dc,RGB(184,184,184));
            RECT status={px(28),r.bottom-px(59),r.right-px(226),r.bottom-px(21)};
            DrawTextW(dc,hint,-1,&status,DT_SINGLELINE|DT_VCENTER|DT_END_ELLIPSIS|DT_NOPREFIX);
            SelectObject(dc,old);EndPaint(w,&paint);return 0;
        }
        case WM_CTLCOLORSTATIC:case WM_CTLCOLOREDIT:{
            HDC dc=(HDC)wp;SetTextColor(dc,RGB(248,248,247));SetBkColor(dc,RGB(21,21,21));return (LRESULT)ink;
        }
        case WM_DESTROY:PostQuitMessage(0);return 0;
    }
    return DefWindowProcW(w,msg,wp,lp);
}

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,PWSTR command,int show){
    (void)previous;(void)command;app=instance;hint=L"Ctrl+O   /   Choose one local file";
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32);
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    DWORD n=0;
    const char *name=(const char*)resource(302,&n);
    if(!name||!n||n>=300)return 2;
    int chars=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,name,(int)n,title,127);
    if(!chars)return 2;
    title[chars]=0;
    const unsigned char *choice=resource(306,&n);
    if(!choice||n!=1||*choice>BYTES)return 2;
    mode=*choice;code=resource(301,&length);
    if(!code||length<4||length>1048576)return 2;
    int argc=0;wchar_t **argv=CommandLineToArgvW(GetCommandLineW(),&argc);
    if(!argv)return 2;
    if(argc==3&&!wcscmp(argv[1],L"--stdout")){
        int status=read_one(argv[2]);LocalFree(argv);
        if(status)return status;
        DWORD done=0;
        return amount&&(!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),text,(DWORD)amount,&done,NULL)||done!=amount)?4:0;
    }
    if(argc==2&&wcslen(argv[1])<32768)wcscpy(path,argv[1]);
    else if(argc!=1){LocalFree(argv);return 2;}
    LocalFree(argv);
    const void *type=resource(303,&n);
    DWORD count=0;
    HANDLE added=type?AddFontMemResourceEx((void*)type,n,0,&count):NULL;
    bg=CreateSolidBrush(RGB(3,3,3));ink=CreateSolidBrush(RGB(21,21,21));
    WNDCLASSEXW wc={0};
    wc.cbSize=sizeof wc;wc.hInstance=instance;wc.lpfnWndProc=window;
    wc.hbrBackground=bg;wc.hCursor=LoadCursorW(NULL,IDC_ARROW);
    wc.hIcon=LoadIconW(instance,MAKEINTRESOURCEW(1));wc.lpszClassName=L"NuLocalReader";
    if(!RegisterClassExW(&wc))return 3;
    scale=GetDpiForSystem();
    HWND w=CreateWindowExW(0,wc.lpszClassName,title,WS_OVERLAPPEDWINDOW|WS_CLIPCHILDREN,CW_USEDEFAULT,CW_USEDEFAULT,
                           px(670),px(492),NULL,NULL,instance,NULL);
    if(!w)return 3;
    ShowWindow(w,show);UpdateWindow(w);
    if(*path)begin(w);
    MSG message;
    while(GetMessageW(&message,NULL,0,0)>0){
        if(message.message==WM_KEYDOWN&&(GetKeyState(VK_CONTROL)&0x8000)){
            if(message.wParam=='A'){SendMessageW(result,EM_SETSEL,0,-1);continue;}
            if(message.wParam=='O'){pick(w);continue;}
        }
        if(message.message==WM_KEYDOWN&&message.wParam==VK_RETURN&&GetFocus()==choose){pick(w);continue;}
        if(!IsDialogMessageW(w,&message)){TranslateMessage(&message);DispatchMessageW(&message);}
    }
    DeleteObject(bg);DeleteObject(ink);DeleteObject(heading);DeleteObject(small);DeleteObject(body);
    if(added)RemoveFontMemResourceEx(added);
    return 0;
}
