# 재빌드

## 준비물

- 원본 ISO `Winning Post 7 Maximum 2008 (Japan).iso` (해시는 README) — 저장소 최상위에 둡니다.
- 글꼴: `NanumSquareNeo-cBd.ttf`, `NanumSquareNeo-dEb.ttf`, `SeoulHangangM.ttf`, `SeoulHangangB.ttf`, `SeoulHangangEB.ttf` (저장소 최상위), `Galmuri7.ttf`, `Galmuri9.ttf`, `Galmuri11.ttf`, `Galmuri11-Bold.ttf` (`work/fonts/`)
- Python 3.12 이상, `pip install pillow numpy capstone`
- xdelta3 (배포 파일을 만들 때만)

## 원본 추출

ISO 에서 `SLPM_669.50`, `WP7MSG.DAT`, `WP7DATA.DAT` 를 `work/orig/` 로 꺼낸 뒤(7-Zip 등 ISO9660 을 읽는 도구) 아래를 실행합니다.

```powershell
python tools/wp7data.py                 # WP7DATA 서브파일 → work/data/NNN.bin
python tools/extract_msg.py             # 메시지 원문 → work/trans/msg_src.json
```

## 원문 작업 목록 (배포하지 않음)

번역 파일 `translation/out/*.tsv` 는 줄 ID 만 가지고 있고, 빌드는 같은 ID 의 원문 목록 `translation/jobs/*.tsv` 를 함께 읽습니다. 원문 목록은 일본어 원문이라 저장소에 넣지 않았습니다.

```powershell
python tools/make_msg_jobs.py           # 메시지 → translation/jobs/mNN.tsv
python tools/make_elf_jobs.py           # 실행 파일 문자열 → translation/jobs/eNN.tsv
python tools/make_comm_jobs.py          # 실황 중계 → translation/jobs/cNN.tsv
```

인명(`n00~n02`)·말 이름(`h00`)·낱말 사전(`w00~w04`) 원문 목록은 제작 중 대화형으로 뽑아 만든 것이라 같은 순서로 다시 만드는 스크립트는 공개하지 않았습니다. 이 목록이 없으면 해당 부분은 원문 그대로 빌드되며, 말 이름 목록(`h00`)이 없으면 빌드가 멈춥니다. 인명·말 이름 보조 표는 원문 대신 원문의 SHA-1 앞 16자리를 키로 씁니다(`tools/build.py jpkey`).

## 그림 글자

```powershell
python tools/gfx.py apply               # translation/gfx/*.tsv → work/gfx_patched/NNN.bin
```

`translation/gfx/*.tsv` 의 원문 칸(7번째)은 공개본에서 `-` 로 비웠습니다. 빌드에는 쓰이지 않습니다.

## 빌드

```powershell
python tools/build.py                   # → Winning Post 7 Maximum 2008 (Korean).iso
```

원문 목록과 글꼴이 제작 환경과 같으면 결과 ISO 의 SHA-1 이 README 의 값과 같습니다.

## 배포 파일

```powershell
xdelta3 -e -0 -S none -A -s "Winning Post 7 Maximum 2008 (Japan).iso" "Winning Post 7 Maximum 2008 (Korean).iso" Winning_Post_7_Maximum_2008_KO_v1.8.xdelta
```

## 번역 수정

- 대사·문자열: `translation/out/<작업>.tsv` 의 `ID <TAB> 번역` 줄을 고칩니다. 규칙은 `docs/STYLE.md`.
- 그림 글자: `translation/gfx/NNN_KKK.tsv` 의 한국어 칸과 옵션을 고친 뒤 `gfx.py apply`.
- 한글은 KS X 1001 2,350자 안에서만 쓸 수 있습니다.
