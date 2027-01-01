/* SPDX-License-Identifier: GPL-3.0-or-later
   Windows host for a single compiled nu_ program. All resources are local.
   No path lookup, shell, interpreter installation or command-line evaluation. */
#define UNICODE 1
#define _UNICODE 1
#define WIN32_LEAN_AND_MEAN
#define WINVER 0x0A00
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <wchar.h>

extern int nu_run(const void *, size_t);
static HWND output;
static HFONT heading,body,small;
static HBRUSH background,ink;
static HINSTANCE application;
static wchar_t title[128]=L"nu_ program";
static char result[512*1024];
static size_t used;
static int pipe_mode;
static int scale=96;

void nu_failed(void){
    if(!pipe_mode)MessageBoxW(NULL,L"Could not run the embedded nu_ program. Check its inputs and build it again.",title,MB_OK|MB_ICONERROR);
}
void nu_output(const void *s,size_t count){
    if(count>sizeof result-used){nu_failed();exit(1);}
    memcpy(result+used,s,count);
    used+=count;
}
static const void *asset(unsigned id,DWORD *size){
    HRSRC res=FindResourceW(application,MAKEINTRESOURCEW(id),RT_RCDATA);
    if(!res)return NULL;
    *size=SizeofResource(application,res);
    HGLOBAL data=LoadResource(application,res);
    return data?LockResource(data):NULL;
}
static int px(int logical){return MulDiv(logical,scale,96);}
static HFONT font(int s,int weight){
    return CreateFontW(-px(s),0,0,0,weight,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,
                       CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,FIXED_PITCH,L"nu_ Mono");
}
static void layout(HWND w){
    RECT r;GetClientRect(w,&r);
    int h=r.bottom-px(174),width=r.right-px(68);
    MoveWindow(output,px(34),px(119),width>0?width:0,h>0?h:0,TRUE);
}
static void fonts(HWND w){
    HFONT prior=body;
    if(heading)DeleteObject(heading);
    if(small)DeleteObject(small);
    scale=GetDpiForWindow(w);if(!scale)scale=96;
    body=font(18,FW_NORMAL);heading=font(29,FW_BOLD);small=font(13,FW_NORMAL);
    SendMessageW(output,WM_SETFONT,(WPARAM)body,TRUE);
    if(prior)DeleteObject(prior);
}
static LRESULT CALLBACK window(HWND w,UINT msg,WPARAM wp,LPARAM lp){
    switch(msg){
        case WM_CREATE:
            output=CreateWindowExW(0,L"EDIT",L"",WS_VISIBLE|WS_CHILD|WS_VSCROLL|WS_TABSTOP|ES_MULTILINE|ES_READONLY|ES_AUTOVSCROLL,
                                  0,0,0,0,w,(HMENU)(INT_PTR)10,application,NULL);
            if(!output)return -1;
            fonts(w);return 0;
        case WM_SIZE:layout(w);InvalidateRect(w,NULL,TRUE);return 0;
        case WM_DPICHANGED:{
            RECT *r=(RECT*)lp;fonts(w);
            SetWindowPos(w,NULL,r->left,r->top,r->right-r->left,r->bottom-r->top,SWP_NOACTIVATE|SWP_NOZORDER);
            return 0;
        }
        case WM_SETFOCUS:SetFocus(output);return 0;
        case WM_GETMINMAXINFO:{
            MINMAXINFO *m=(MINMAXINFO*)lp;m->ptMinTrackSize.x=px(330);m->ptMinTrackSize.y=px(290);return 0;
        }
        case WM_PAINT:{
            PAINTSTRUCT paint;HDC dc=BeginPaint(w,&paint);
            RECT r;GetClientRect(w,&r);FillRect(dc,&r,background);
            SetBkMode(dc,TRANSPARENT);
            HGDIOBJ old=SelectObject(dc,small);
            SetTextColor(dc,RGB(165,165,165));
            const wchar_t *label=L"nu_   /   OUTPUT";
            TextOutW(dc,px(32),px(25),label,(int)wcslen(label));
            SelectObject(dc,heading);SetTextColor(dc,RGB(249,249,249));
            RECT head={px(32),px(48),r.right-px(30),px(94)};
            DrawTextW(dc,title,-1,&head,DT_SINGLELINE|DT_END_ELLIPSIS|DT_NOPREFIX);
            RECT card={px(20),px(102),r.right-px(20),r.bottom-px(39)};
            FillRect(dc,&card,ink);
            SelectObject(dc,small);SetTextColor(dc,RGB(172,172,172));
            const wchar_t *keys=L"Ctrl+A  Select all     Ctrl+C  Copy";
            TextOutW(dc,px(25),r.bottom-px(28),keys,(int)wcslen(keys));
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
    (void)previous;
    application=instance;
    pipe_mode=!wcscmp(command,L"--stdout");
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32);
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    DWORD length=0;
    const char *name=(const char*)asset(302,&length);
    if(name&&length>0&&length<300){
        int n=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,name,(int)length,title,127);
        if(n<=0)return 2;
        title[n]=0;
    }
    const void *program=asset(301,&length);
    if(!program||length<4||length>1048576){nu_failed();return 2;}
    if(nu_run(program,length))return 1;
    if(pipe_mode){
        DWORD done=0;
        return used&&(!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),result,(DWORD)used,&done,NULL)||done!=used)?3:0;
    }
    const void *type=asset(303,&length);
    DWORD count=0;
    HANDLE added=type?AddFontMemResourceEx((void*)type,length,0,&count):NULL;
    background=CreateSolidBrush(RGB(3,3,3));
    ink=CreateSolidBrush(RGB(21,21,21));
    WNDCLASSEXW wc={0};
    wc.cbSize=sizeof wc;wc.hInstance=instance;wc.lpfnWndProc=window;
    wc.hbrBackground=background;wc.hCursor=LoadCursorW(NULL,IDC_ARROW);
    wc.hIcon=LoadIconW(instance,MAKEINTRESOURCEW(1));wc.lpszClassName=L"NuLocalProgram";
    if(!RegisterClassExW(&wc))return 3;
    scale=GetDpiForSystem();
    int width=px(650),height=px(435);
    HWND w=CreateWindowExW(0,wc.lpszClassName,title,WS_OVERLAPPEDWINDOW|WS_CLIPCHILDREN,CW_USEDEFAULT,CW_USEDEFAULT,width,height,NULL,NULL,instance,NULL);
    if(!w)return 3;
    wchar_t *text=(wchar_t*)calloc(used+1,sizeof(wchar_t));
    wchar_t *lines=(wchar_t*)calloc(used*2+1,sizeof(wchar_t));
    if(!text||!lines)return 3;
    int chars=used?MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,result,(int)used,text,(int)used):0;
    if(used&&!chars)return 3;
    size_t cursor=0;
    for(int i=0;i<chars;i++){
        if(text[i]=='\n'&&(!i||text[i-1]!='\r'))lines[cursor++]='\r';
        lines[cursor++]=text[i];
    }
    SendMessageW(output,EM_SETLIMITTEXT,(WPARAM)(2*sizeof result),0);
    SetWindowTextW(output,used?lines:L"Program completed without printed output.");
    free(text);free(lines);
    ShowWindow(w,show);UpdateWindow(w);
    MSG message;
    while(GetMessageW(&message,NULL,0,0)>0){
        if(message.message==WM_KEYDOWN&&message.wParam=='A'&&(GetKeyState(VK_CONTROL)&0x8000)){
            SendMessageW(output,EM_SETSEL,0,-1);continue;
        }
        TranslateMessage(&message);DispatchMessageW(&message);
    }
    DeleteObject(background);DeleteObject(ink);DeleteObject(heading);DeleteObject(small);DeleteObject(body);
    if(added)RemoveFontMemResourceEx(added);
    return 0;
}
