# Peddy

ADDY + PET. 작업 표시줄 위를 뛰어다니거나 날아다니는 작은 펫입니다. 모니터가 여러 대면 모든 작업 표시줄을 오갑니다. 누르면 다른 앱이 저장해 둔 소식을 말풍선으로 알려 줍니다. 지금은 AI Battery(따로 만든 사용량 위젯)의 Gemini·Claude 사용량을 읽습니다. Windows 전용입니다.

## 쓰는 법

- **말풍선**: 펫을 누르면 남은 사용량과 초기화 시각이 나옵니다. 링은 5시간, 옆의 세로 막대는 주간에 남은 양입니다. 8초(Claude 답변이 있으면 15초) 뒤나 다시 누르면 닫힙니다.
- **사용량 알림**: 남은 %가 바뀌면 그 항목만 알리고, 초기화 10분 전에 한 번 더 알립니다.
- **정각 알림**: 정각이 되면 재주를 부리고 시각을 알려 줍니다. 다른 때는 펫을 누르면 볼 수 있습니다.
- **Claude 답변**: Claude Code가 하는 말을 띄웁니다(600자까지). 길면 전광판처럼 흘러갑니다. 펫을 우클릭하면 마지막 답변 전체가 큰 말풍선으로 나오고 표도 칸에 맞춰 보입니다. 작업 중간에 하는 말도 나오고, 마지막 말은 펫을 누르면 다시 볼 수 있습니다. 말풍선의 Claude 답변을 누르면 Claude 앱이 앞으로 나옵니다. `~/.claude/projects`의 대화 기록을 읽기만 하고 어디에도 저장하거나 보내지 않습니다. 화면에 답변이 보이는 것이 싫으면 트레이 메뉴 "Claude 답변 보여 주기"를 끕니다.
- **옮기기**: 마우스로 끌어다 놓으면 한동안 그 근처에 머뭅니다.
- **재주와 잠**: 캐릭터마다 재주가 하나씩 있습니다. 가끔 졸고, 3분 동안 컴퓨터를 쓰지 않으면 잡니다. 트레이 메뉴 "재주 부리기", "재우기"로 시킬 수도 있습니다.
- **색과 모양**: 트레이 메뉴 "색"에서 색을 고르거나 저절로 바뀌게 하고, "모양"에서 도트로 바꿉니다.
- **속도 고르기**: 트레이 메뉴 "펫 속도"와 "글자 흐르는 속도"에서 다섯 단계로 고릅니다. 글자 속도는 다음 말풍선부터 바뀝니다.
- **속도**: 가장 적게 남은 값에 맞춰 느려지고 0%가 되면 멈춰서 쉽니다.
- **캐릭터**: 트레이 메뉴 "캐릭터"에서 그림을 보고 고릅니다. Bonk(콩), Donut(달팽이), Tank(등딱지 강아지), Lotl(우파루파), Maple(여우), Nimbus(구름 양), Pip(펭귄)은 땅에서 다니고, Twirl(씨앗), Manto(가오리), Mochi(나방), Echo(고래)는 떠다닙니다.
- **내 그림 넣기**: "캐릭터 > 캐릭터 그림 폴더 열기…"로 연 폴더(`~/.peddy/pets`)에 그림을 넣으면 3초 안에 메뉴에 나타납니다. `run-말.png`는 뛰고 `fly-드래곤.png`는 납니다. 오른쪽을 보는 그림이어야 합니다. 배경이 투명한 PNG가 가장 깔끔하고, 단색 배경은 알아서 지웁니다(고리 가운데처럼 막힌 곳은 남습니다).
- **숨기기**: 트레이 메뉴 "펫 보이기"를 끕니다. Peddy를 한 번 더 실행하면 다시 나옵니다. 전체 화면으로 쓰는 동안에는 저절로 숨습니다.
- **자동 실행**: 설치하면 켜집니다. 트레이 메뉴 "Windows 시작 시 자동 실행"으로 끄고 켭니다.

설정, 로그, 내 그림은 `~/.peddy`에 있습니다.

## 설치

1. **[Peddy-Setup.zip 내려받기](https://github.com/addy-x/peddy/releases/latest/download/Peddy-Setup.zip)**를 눌러 받고 압축을 풉니다. (우클릭 > "압축 풀기")
2. 안에 있는 `Peddy-Setup.exe`를 실행합니다. "Windows의 PC 보호" 창이 뜨면 "추가 정보 > 실행"을 누릅니다. 서명하지 않은 파일이라 나오는 안내입니다. 스마트 앱 컨트롤이 켜진 PC에서는 막힐 수 있습니다.
3. "확인"을 누르면 설치되고, 끝나면 바로 켤 수 있습니다. 다음부터는 시작 메뉴에서 "Peddy"를 찾습니다.

관리자 권한도 Python도 필요 없습니다(64비트 Windows). `%LOCALAPPDATA%\Programs\Peddy`에 설치되고, 새 버전도 같은 방법으로 덮어 설치합니다. 설치하면 로그인할 때 저절로 켜집니다.

지울 때는 Windows 설정의 "설치된 앱"에서 Peddy를 제거합니다. `~/.peddy`의 설정과 내 그림은 남습니다.

## 실행과 빌드

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller pytest
.venv\Scripts\python.exe -m peddy               # 소스에서 실행
.venv\Scripts\python.exe -m pytest              # 테스트
.venv\Scripts\python.exe packaging\build.py     # dist\Peddy\Peddy.exe, dist\Peddy-Setup.exe와 zip
powershell -ExecutionPolicy Bypass -File packaging\install.ps1   # 빌드한 것을 이 PC에 설치
```

## 다른 앱 붙이기

앱마다 `peddy/sources/`에 파일 하나를 둡니다. `read()`가 `Item` 목록을 돌려주는 클래스를 쓰고 `peddy/sources/__init__.py`의 `SOURCES`에 더하면 끝입니다.

```python
class Memos:
    name = "Memos"

    def read(self) -> list[Item]:
        return [Item("오늘 할 일", ("3개 남았어요",))]
```

- `lines`는 말풍선에 나오는 글, `energy`(0~1)는 펫의 속도입니다. 속도와 상관없는 앱은 `energy`를 비워 둡니다.
- 새 일이 생겼을 때 펫이 먼저 말하게 하려면 `news()`를 쓰고 `NEWS`에도 더합니다.
- `read()`는 3초마다 불립니다. 그 앱이 저장해 둔 파일만 읽고, 쓰거나 네트워크를 쓰지 않습니다.
- 한 앱을 읽다가 오류가 나도 나머지는 그대로 나옵니다.

AI Battery에서는 `~/.claude`의 `jam-usage.json`, `claude-usage.json`과 숨긴 항목을 알기 위한 `ai-battery.json`을 읽습니다. 값을 새로 조회하는 일은 AI Battery가 하므로, AI Battery가 꺼져 있으면 Claude 값에 "오래된 값"이 붙습니다.

## 그림

기본 캐릭터의 동작 그림은 Gemini가 그린 `design/pet-motion`의 원본으로 `packaging/make_pets.py`가 만듭니다. 처음 시안은 `design/pet-concepts`에 있습니다. 펫 코드와 그림은 AI Battery의 `feature/pet-mode` 브랜치(c758e0e)에서 옮겨 왔습니다.
