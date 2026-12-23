# Peddy

ADDY + PET. 작업 표시줄에서 뛰어다니거나 그 위를 날아다니는 작은 펫입니다. 누르면 다른 앱이 저장해 둔 소식을 말풍선으로 알려 줍니다. 지금은 [AI Battery](https://github.com/addy-x/ai-battery)의 Gemini·Claude 사용량을 읽습니다. Windows 전용입니다.

## 쓰는 법

- **말풍선**: 펫을 누르면 남은 사용량과 초기화 시각이 나옵니다. 8초 뒤나 다시 누르면 닫힙니다.
- **속도**: 가장 적게 남은 값에 맞춰 느려지고 0%가 되면 멈춰서 쉽니다.
- **캐릭터**: 트레이 메뉴 "캐릭터"에서 고릅니다. 콩콩이, 링달팽이, 네모등딱지는 뛰고 빙글씨앗, 꼬마가오리, 솜나방은 납니다.
- **내 그림 넣기**: "캐릭터 > 캐릭터 그림 폴더 열기…"로 연 폴더(`~/.peddy/pets`)에 그림을 넣으면 3초 안에 메뉴에 나타납니다. `run-말.png`는 뛰고 `fly-드래곤.png`는 납니다. 오른쪽을 보는 그림이어야 합니다. 배경이 투명한 PNG가 가장 깔끔하고, 단색 배경은 알아서 지웁니다(고리 가운데처럼 막힌 곳은 남습니다).
- **숨기기**: 트레이 메뉴 "펫 보이기"를 끕니다. Peddy를 한 번 더 실행하면 다시 나옵니다. 전체 화면으로 쓰는 동안에는 저절로 숨습니다.
- **자동 실행**: 트레이 메뉴 "Windows 시작 시 자동 실행"으로 켭니다. 처음에는 꺼져 있습니다.

설정, 로그, 내 그림은 `~/.peddy`에 있습니다.

## 실행과 빌드

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller pytest
.venv\Scripts\python.exe -m peddy               # 소스에서 실행
.venv\Scripts\python.exe -m pytest              # 테스트
.venv\Scripts\python.exe packaging\build.py     # dist\Peddy\Peddy.exe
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
- `read()`는 3초마다 불립니다. 그 앱이 저장해 둔 파일만 읽고, 쓰거나 네트워크를 쓰지 않습니다.
- 한 앱을 읽다가 오류가 나도 나머지는 그대로 나옵니다.

AI Battery에서는 `~/.claude`의 `jam-usage.json`, `claude-usage.json`과 숨긴 항목을 알기 위한 `ai-battery.json`을 읽습니다. 값을 새로 조회하는 일은 AI Battery가 하므로, AI Battery가 꺼져 있으면 Claude 값에 "오래된 값"이 붙습니다.

## 그림

기본 캐릭터는 `design/pet-concepts`의 원본으로 `packaging/make_pets.py`가 만듭니다. 펫 코드와 그림은 AI Battery의 `feature/pet-mode` 브랜치(c758e0e)에서 옮겨 왔습니다.
