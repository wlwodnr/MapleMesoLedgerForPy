# Maple Ledger Pro - Python Desktop Version

기존 웹 기반 메이플 재화 관리 대시보드를 Python 데스크톱 프로그램으로 이식한 버전입니다.

## 이번 수정 사항

- 그래프 영역의 한글이 `□□□`처럼 깨지는 문제를 줄이기 위해 Matplotlib 한글 폰트 설정을 추가했습니다.
- Windows에서는 `C:/Windows/Fonts/malgun.ttf`를 우선 사용합니다.
- 버튼, 콤보박스, 날짜 입력창의 기본 OS 그림자/입체감을 줄이고 더 평평한 스타일로 수정했습니다.
- 그래프 배경, 축, 범례를 밝은 카드형 UI에 맞게 정리했습니다.

## 실행 방법

```bash
pip install -r requirements.txt
python main.py
```

## Windows exe 배포 파일 만들기

```bat
build_windows.bat
```

빌드가 끝나면 아래 파일을 실행하면 됩니다.

```text
dist\MapleLedgerPro\MapleLedgerPro.exe
```

## 폴더 구조

```text
MapleLedgerProPython/
 ├─ main.py
 ├─ requirements.txt
 ├─ build_windows.bat
 └─ assets/
     ├─ Meso.png
     └─ Pice of Erda.png
```


## 빌드 배치 파일 오류가 날 때

`'/3'은(는) 내부 또는 외부 명령...`처럼 뜨면 배치 파일의 한글/특수문자 인코딩이 깨진 상태일 가능성이 큽니다.
이번 버전의 `build_windows.bat`은 ASCII 문자만 사용하도록 바꿨습니다.

실행은 압축을 푼 폴더에서 `build_windows.bat`을 더블클릭하거나, 터미널에서 아래처럼 실행하면 됩니다.

```bat
build_windows.bat
```

빌드 결과는 아래 위치에 생성됩니다.

```text
dist\MapleLedgerPro\MapleLedgerPro.exe
```

## 지원 기능

- JSON 파일 불러오기
- JSON 파일 드래그 앤 드롭 불러오기
- 현재 파일 자동 저장
- 다른 이름으로 내보내기
- 메소/조각 기록 추가
- 수입/소모 구분
- 기록 수정/삭제
- 조각 판매 정산: `조각 수량 × 개당 가격 × 0.95`
- 전체/메소/조각 필터
- 최신순/금액높은순/금액낮은순 정렬
- 총 메소/총 조각/통합 예상 수익 계산
- 최근 1주일/1개월/3개월 그래프

## 그래도 그래프 한글이 깨질 때

Windows라면 보통 `맑은 고딕`이 있어 바로 해결됩니다. 그래도 깨지면 아래 중 하나를 확인해 주세요.

1. `C:\Windows\Fonts\malgun.ttf` 파일이 있는지 확인
2. 가상환경에서 다시 실행
3. Matplotlib 캐시 삭제 후 재실행

Matplotlib 캐시는 보통 아래 위치 중 하나입니다.

```text
C:\Users\사용자명\.matplotlib
C:\Users\사용자명\AppData\Local\matplotlib
```


## 문제 해결
- 이전 UI가 그대로 보이면 예전 `dist` 폴더의 exe를 실행한 것일 수 있습니다. 새 압축을 푼 폴더에서 `build_windows.bat`를 다시 실행해 주세요.
- 이번 빌드 스크립트는 `build`, `dist`, `MapleLedgerPro.spec`를 먼저 삭제한 뒤 새로 빌드합니다.
- 그래프 한글이 깨지면 Windows에 `맑은 고딕` 또는 `나눔고딕`이 설치되어 있는지 확인해 주세요.


## 추가 기능
- 그래프 위에 마우스를 올리면 해당 날짜의 메소/조각 수치가 툴팁으로 표시됩니다.


## 컴팩트 대시보드 버전
이번 버전은 스크롤을 줄이기 위해 기록 목록과 기간별 분석 그래프를 가로 2열로 배치했습니다.
상단 파일/입력/수익 카드는 높이를 줄였고, 테이블 행과 버튼 크기도 한 화면에 더 잘 들어오도록 조정했습니다.


## UI 추가 수정
- 기록 목록 컬럼 폭 조정: 항목 칸을 줄이고 금액/관리 칸을 넓혔습니다.
- 삭제 확인창 버튼 가시성 개선: 기본 Yes/No 대신 삭제/취소 버튼을 명확하게 표시합니다.
