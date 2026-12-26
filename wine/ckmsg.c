/* CKMSG.EXE (test only): list = visible windows + controls | cmd HWND ID = WM_COMMAND | btn HWND = BM_CLICK | lb HWND x y = mouse click message
   mem xADDR xHEXBYTES .. = write into the game | get xADDR N = read N bytes | find TEXT = addresses of a text (_ = space) | end KIND = start ending 1-4 (as 45a010 does: kind 68b235, step 68b1d8 = 13, step before 68b1dc) */
#include <windows.h>
static HANDLE out; static void p(const char*f,...){char b[1200];DWORD n;va_list a;va_start(a,f);n=wvsprintfA(b,f,a);va_end(a);WriteFile(out,b,n,&n,0);}
static BOOL CALLBACK ch(HWND h,LPARAM l){char t[200]="",c[80];RECT r;DWORD_PTR x;if(!IsWindowVisible(h))return 1;GetClassNameA(h,c,80);
 SendMessageTimeoutA(h,WM_GETTEXT,199,(LPARAM)t,SMTO_ABORTIFHUNG,300,&x);GetWindowRect(h,&r);
 p("%s%x id=%d %s [%s] %d,%d %dx%d%s\n",l?"  ":"",h,GetDlgCtrlID(h),c,t,r.left,r.top,r.right-r.left,r.bottom-r.top,IsWindowEnabled(h)?"":" disabled");
 if(!l)EnumChildWindows(h,ch,1);return 1;}
static UINT num(char**s){UINT v=0;int hex=0;while(**s==' ')++*s;if(**s=='x'){hex=1;++*s;}while(**s&&**s!=' '){char c=*(*s)++;v=v*(hex?16:10)+(c>='a'?c-'a'+10:c-'0');}return v;}
static HANDLE game;static char*strstr_(char*a,const char*b){for(;*a;a++){int i=0;while(b[i]&&a[i]==b[i])i++;if(!b[i])return a;}return 0;}
static BOOL CALLBACK fg(HWND h,LPARAM l){char t[80]="";DWORD id;if(!IsWindowVisible(h))return 1;GetWindowTextA(h,t,79);if(!strstr_(t,"Genghis Khan IV"))return 1;
 GetWindowThreadProcessId(h,&id);game=OpenProcess(PROCESS_ALL_ACCESS,0,id);return 0;}
static void put(UINT a,const void*b,UINT n){DWORD o;SIZE_T w=0;VirtualProtectEx(game,(void*)(UINT_PTR)a,n,PAGE_EXECUTE_READWRITE,&o);WriteProcessMemory(game,(void*)(UINT_PTR)a,b,n,&w);
 VirtualProtectEx(game,(void*)(UINT_PTR)a,n,o,&o);FlushInstructionCache(game,(void*)(UINT_PTR)a,n);p("write %x %u -> %u\n",a,n,(UINT)w);}
static void memory(char k,char*s){UINT a,i,n;BYTE b[256];SIZE_T r=0;EnumWindows(fg,0);if(!game){p("no game window\n");return;}
 if(k=='g'){a=num(&s);n=num(&s);if(n>256)n=256;ReadProcessMemory(game,(void*)(UINT_PTR)a,b,n,&r);for(i=0;i<r;i++)p("%02x ",b[i]);p("\n");}
 else if(k=='f'){static BYTE m[65536+64];UINT l=0,j,c=0;while(*s==' ')s++;while(s[l]&&s[l]!=' '){if(s[l]=='_')s[l]=' ';l++;}
  for(a=0x5d8000;a<0x7f000000&&c<20;a+=65536){r=0;if(!ReadProcessMemory(game,(void*)(UINT_PTR)a,m,65536,&r))continue;for(i=0;i+l<=r;i++){for(j=0;j<l&&m[i+j]==(BYTE)s[j];j++);if(j==l){p("%x\n",a+i);if(++c>=20)break;}}}}
 else if(k=='e'){DWORD st=0,was;b[0]=(BYTE)num(&s);ReadProcessMemory(game,(void*)0x68b1d8,&st,4,&r);was=st==6?3:st==8?4:st;p("step was %d\n",st);put(0x68b235,b,1);put(0x68b1dc,&was,4);st=13;put(0x68b1d8,&st,4);}
 else while(*s){a=num(&s);while(*s==' ')s++;if(*s=='x')s++;for(n=0;*s&&*s!=' '&&n<256;n++){char h[4];char*q=h;h[0]='x';h[1]=*s++;h[2]=*s?*s++:0;h[3]=0;b[n]=(BYTE)num(&q);}if(n)put(a,b,n);while(*s==' ')s++;}}
void WINAPI start(void){char*s=GetCommandLineA();out=GetStdHandle(STD_OUTPUT_HANDLE);if(*s=='"'){s++;while(*s&&*s!='"')s++;s++;}else while(*s&&*s!=' ')s++;while(*s==' ')s++;
 if(*s=='l'&&s[1]=='i')EnumWindows(ch,0);
 else if(*s=='m'||*s=='g'||*s=='f'||*s=='e'){char k=*s;while(*s&&*s!=' ')s++;memory(k,s);}
 else{char k=*s;HWND h;while(*s&&*s!=' ')s++;h=(HWND)(UINT_PTR)num(&s);
  if(k=='c')PostMessageA(h,WM_COMMAND,num(&s),0);
  else if(k=='b')PostMessageA(h,BM_CLICK,0,0);
  else{UINT x=num(&s),y=num(&s);PostMessageA(h,WM_LBUTTONDOWN,1,MAKELPARAM(x,y));PostMessageA(h,WM_LBUTTONUP,0,MAKELPARAM(x,y));}}
 ExitProcess(0);}
