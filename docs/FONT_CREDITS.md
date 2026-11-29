# 글꼴 출처

| 용도 | 한글 글꼴 |
| --- | --- |
| 게임 글꼴(WP7DATA 001, 24×24 4비트) 한글 2,350자 이상 | 나눔스퀘어네오 Bold (`NanumSquareNeo-cBd.ttf`) |
| 그림 글자 — 고딕 라벨·버튼 | 나눔스퀘어네오 Bold / ExtraBold (`NanumSquareNeo-cBd.ttf`, `NanumSquareNeo-dEb.ttf`) |
| 그림 글자 — 명조 제목·스토리 자막 | 서울한강체 M / B / EB (`SeoulHangangM.ttf`, `SeoulHangangB.ttf`, `SeoulHangangEB.ttf`) |
| 그림 글자 — 아주 작은 글자 | 갈무리 7 / 9 / 11 / 11 Bold |

- 게임 글꼴은 4배 크기로 그린 뒤 24×24 로 줄이고 원본과 같은 4비트 농도로 바꿨습니다(`tools/fontgen.py`).
- 그림 글자는 원본 글자의 잉크 높이·굵기를 재서 같은 높이·중심에 맞춰 그렸습니다(`tools/gfx.py`).
- 나눔스퀘어네오: © NAVER Corp., SIL Open Font License 1.1 (`LICENSES/NanumSquareNeo-OFL-1.1.txt`)
- 갈무리: © 2019-2024 Lee Minseo, SIL Open Font License 1.1 (`LICENSES/Galmuri-OFL-1.1.txt`)
- 서울한강체: 서울특별시, 서울서체 이용 조건에 따라 무료 사용(`LICENSES/SeoulHangang-NOTICE.txt`)

글꼴 파일은 저장소에 포함하지 않습니다. 재빌드하려면 나눔스퀘어네오·서울한강체 ttf 를 저장소 최상위에, 갈무리 ttf 를 `work/fonts/`에 두세요.
