# T-223 브랜드 rail 대비 계산

`AdminShell railTone="brand"`의 기본 `--kt-rail-*` 값(OKLCH, `h`·`c`는 `--kt-brand`)을 sRGB로 바꿔 WCAG 2 대비를 계산했다. 실행: 2026-12-17, Windows Python 3.14.3 `python -I`, 아래 스크립트 원문. 같은 입력이면 같은 결과가 나온다.

- 색역 밖 색은 두 방식으로 계산했다. `gamut map`은 CSS Color 4처럼 밝기·색상을 유지하고 채도를 줄이고, `channel clip`은 sRGB 채널을 0~1로 자른다(Chromium 근사).
- brand 표본은 소비자 조사 전달값(Map 청록 169, Weather·Geo 파랑 255·263, Concierge 보라 293, 빨강 15 부근(앱 미확인), Transport 자홍 `oklch(50% .16 330)`)과 극단값(노랑 90, 무채색 100)이다. 앱별 실제 `--kt-brand`와의 대조와 브라우저 실측은 `NOT_RUN(소비자 저장소 e2e 몫)`이다.
- 최솟값: 글자/배경 12.75, 보조 글자/배경 8.58, 보조 글자/hover 6.58, 선택 글자/알약 11.64, 포커스/배경 8.68, 위험 글자/배경 7.47. 비활성 글자(4.50)는 대비 기준 예외지만 4.5:1을 넘는다.

| brand(L c h) | 방식 | 글자/배경 | 보조/배경 | 보조/hover | 글자/누름 | 선택 글자/알약 | 포커스/배경 | 비활성/배경 | 위험/배경 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| teal 169 (0.514 0.081) | gamut map | 12.75 | 8.58 | 6.58 | 8.28 | 11.64 | 9.21 | 4.50 | 7.62 |
| teal 169 (0.514 0.081) | channel clip | 12.75 | 8.58 | 6.58 | 8.28 | 11.64 | 9.21 | 4.50 | 7.47 |
| blue 255 (0.5 0.15) | gamut map | 13.02 | 8.71 | 6.69 | 8.47 | 11.88 | 9.30 | 4.57 | 7.82 |
| blue 255 (0.5 0.15) | channel clip | 13.02 | 8.71 | 6.69 | 8.47 | 11.81 | 9.18 | 4.57 | 7.67 |
| blue 263 (0.5 0.17) | gamut map | 13.14 | 8.76 | 6.73 | 8.56 | 12.04 | 9.35 | 4.60 | 7.90 |
| blue 263 (0.5 0.17) | channel clip | 13.14 | 8.76 | 6.73 | 8.55 | 11.97 | 9.13 | 4.60 | 7.74 |
| violet 293 (0.49 0.22) | gamut map | 13.59 | 8.91 | 6.88 | 8.90 | 12.54 | 9.54 | 4.69 | 8.19 |
| violet 293 (0.49 0.22) | channel clip | 13.59 | 8.90 | 6.88 | 8.90 | 12.46 | 9.07 | 4.69 | 8.03 |
| red 15 (0.55 0.19) | gamut map | 13.51 | 8.79 | 6.83 | 8.92 | 12.30 | 9.39 | 4.63 | 8.16 |
| red 15 (0.55 0.19) | channel clip | 13.50 | 8.79 | 6.83 | 8.92 | 11.77 | 8.68 | 4.63 | 8.00 |
| magenta 330 (0.5 0.16) | gamut map | 13.42 | 8.78 | 6.81 | 8.84 | 12.24 | 9.26 | 4.62 | 8.10 |
| magenta 330 (0.5 0.16) | channel clip | 13.42 | 8.78 | 6.81 | 8.84 | 12.24 | 9.26 | 4.62 | 7.95 |
| yellow 90 (0.6 0.15) | gamut map | 12.97 | 8.66 | 6.67 | 8.47 | 11.82 | 9.24 | 4.55 | 7.79 |
| yellow 90 (0.6 0.15) | channel clip | 12.93 | 8.64 | 6.65 | 8.46 | 11.78 | 9.21 | 4.53 | 7.62 |
| grey 100 (0.5 0.01) | gamut map | 12.95 | 8.64 | 6.65 | 8.45 | 11.81 | 9.22 | 4.54 | 7.77 |
| grey 100 (0.5 0.01) | channel clip | 12.95 | 8.64 | 6.65 | 8.45 | 11.81 | 9.22 | 4.54 | 7.62 |

## 스크립트

```python
import math
def to_lin(L,C,h):
    a=C*math.cos(math.radians(h)); b=C*math.sin(math.radians(h))
    l_=L+0.3963377774*a+0.2158037573*b; m_=L-0.1055613458*a-0.0638541728*b; s_=L-0.0894841775*a-1.2914855480*b
    l,m,s=l_**3,m_**3,s_**3
    return (4.0767416621*l-3.3077115913*m+0.2309699292*s,-1.2684380046*l+2.6097574011*m-0.3413193965*s,-0.0041960863*l-0.7034186147*m+1.7076147010*s)
def ok(c): return all(-1e-4<=x<=1+1e-4 for x in c)
def mapped(L,C,h):
    if ok(to_lin(L,C,h)): return to_lin(L,C,h)
    lo,hi=0,C
    for _ in range(40):
        mid=(lo+hi)/2
        lo,hi=(mid,hi) if ok(to_lin(L,mid,h)) else (lo,mid)
    return [min(max(x,0),1) for x in to_lin(L,lo,h)]
def clipped(L,C,h):
    # 채널 clip: 비선형 sRGB에서 0..1로 자른 뒤 다시 선형화(Chromium 동작 근사)
    def enc(x): x=max(x,0); return 1.055*x**(1/2.4)-0.055 if x>0.0031308 else 12.92*x
    def dec(x): return ((x+0.055)/1.055)**2.4 if x>0.04045 else x/12.92
    return [dec(min(max(enc(x),0),1)) for x in to_lin(L,C,h)]
def Y(c): return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def cr(a,b): ya,yb=Y(a),Y(b); return (max(ya,yb)+.05)/(min(ya,yb)+.05)
brands=[("teal 169",.514,.081,169),("blue 255",.5,.15,255),("blue 263",.5,.17,263),("violet 293",.49,.22,293),("red 15",.55,.19,15),("magenta 330",.5,.16,330),("yellow 90",.6,.15,90),("grey 100",.5,.01,100)]
print("| brand(L c h) | 방식 | 글자/배경 | 보조/배경 | 보조/hover | 글자/누름 | 선택 글자/알약 | 포커스/배경 | 비활성/배경 | 위험/배경 |")
print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
mins={}
for n,L,C,h in brands:
    for mode,f in (("gamut map",mapped),("channel clip",clipped)):
        bg=f(.29,C*.6,h);hov=f(.36,C*.6,h);prs=f(.40,C*.6,h);fg=f(.97,.015,h);mu=f(.84,C*.4,h);act=f(.95,.035,h);af=f(.30,C*.7,h);fo=f(.86,C*.6,h);di=f(.66,C*.3,h);de=f(.82,.11,25)
        r=[cr(fg,bg),cr(mu,bg),cr(mu,hov),cr(fg,prs),cr(af,act),cr(fo,bg),cr(di,bg),cr(de,bg)]
        print(f"| {n} ({L} {C}) | {mode} | "+" | ".join(f"{x:.2f}" for x in r)+" |")
```
