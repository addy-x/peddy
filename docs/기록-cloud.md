# 작업 기록: 클라우드에서 한 일

## 2026-12-27 새 버전 알림과 업데이트 (브랜치 `new-version-news`, main f9d8dba에서 시작)

Addy가 시안을 보고 "이대로 만들어 줘", 이어서 버튼을 `업데이트`와 `다운로드`로 나누자고 한 기능입니다. GitHub에 올릴지와 릴리스할지는 Addy가 정합니다.

**한 일**

- `peddy/updates.py`: 설치된 앱 찾기(30초마다), GitHub에 최신 버전 묻기(앱마다 하루 한 번, 실패하면 1분·5분·30분·2시간·6시간 뒤), 미룬 버전 기억하기. 다른 스레드에서 돌아 펫이 멈추지 않습니다.
- `peddy/installer.py`: `업데이트`를 눌렀을 때만 릴리스의 `<setup>.zip`을 내려받아 크기와 SHA-256(릴리스 API의 `digest`)을 확인하고 설치합니다. 한 번에 하나씩, Peddy는 마지막입니다.
- `peddy/bubble.py`: 사용량이나 시각 위에 새 버전과 `업데이트`, `다운로드`, 작은 글씨 `다음에`. 진행률, `취소`, 실패한 이유도 여기 나옵니다.
- `peddy/app.py`: 트레이 메뉴 `새 버전 알림`, `함께 쓰면 좋은 앱`. 설치 프로그램이 알리면(`Local\peddy-quit`) 스스로 끝나기.
- `packaging/install.ps1`: 새 파일을 옆에 다 복사한 다음 폴더를 바꾸고, 실패하면 되돌립니다. `-Update`는 자동 실행 설정을 건드리지 않습니다.
- `packaging/setup_main.py`: `/Update`. 옷은 쓰던 그대로, 끝나면(실패해도) Peddy를 다시 켭니다.
- `peddy/win.py`: 파일에 적힌 버전 읽기, 켜져 있는지 보기, 다른 프로그램 켜기, 자동 실행 값을 기억했다 되돌리기.

**정한 것**

- 컴퓨터를 켜고 그날 처음 확인했을 때 한 번 말합니다. 계속 켜 두면 더 새로운 것이 있을 때만 말합니다.
- 받는 주소는 코드에 적힌 네 저장소뿐입니다. GitHub의 답에서는 버전 번호, 크기, SHA-256만 씁니다.
- 확인할 값이 없거나, 다르거나, 설치하지 못하면 받는 곳을 엽니다. 인터넷이 끊기거나 자리가 부족하면 열지 않고 다시 누르게 합니다.
- AI Battery의 설치 프로그램은 쓰던 것을 먼저 지우고, 꺼 둔 자동 실행도 켭니다. 그래서 Peddy가 폴더를 복사해 두었다가 실패하면(일부만 복사된 때도) 되돌리고, 자동 실행 값도 되돌립니다.
- Memos의 설치 프로그램은 4.0.0부터 켜져 있는 Memos에 저장하고 끝내 달라고 알리고, 실패하면 스스로 되돌립니다. 저장하지 못한 글이나 설정이 있어 안 닫히면 코드 2로 끝나고, 그때만 "Memos를 닫으면 업데이트할게요"가 나옵니다. Memos 저장소는 바꿀 것이 없습니다.

**확인한 것**: 리눅스의 가상 화면에서 흉내 낸 작업 표시줄, 레지스트리, 메뉴 창, GitHub, 설치 프로그램으로 돌렸습니다. `install.ps1`의 바꾸기와 되돌리기는 리눅스의 PowerShell 7로 돌렸습니다.

**집 PC(Windows)에서 시험하기**

릴리스 없이 합니다. 번호만 다른 시험판 둘(0.12.1과 0.12.2)을 만들고, `packaging/try_update.py`가 이 PC 안에서 GitHub 대신 답합니다. AI Battery와 Memos는 옛 버전을 깔지 않습니다. 설치된 앱 목록에 적힌 번호만 낮춰, 지금 릴리스를 다시 설치하게 합니다. 옛 Memos가 메모를 건드릴 일이 없습니다.

1. **준비.** 쓰던 저장소는 그대로 두고 옆에 폴더를 하나 더 만듭니다. Python 3.11 이상이면 됩니다. 라이선스 글은 그 Python에서 찾고, 없으면 `packaging/licenses`의 사본을 넣습니다.
   ```powershell
   git fetch origin
   git worktree add ..\peddy-update-test origin/new-version-news
   cd ..\peddy-update-test
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller pytest
   ```
2. **백업.** Peddy, AI Battery, Memos를 트레이에서 종료한 다음 합니다. Memos의 메모 폴더를 다른 곳으로 정해 두었으면(`~\.memoit_custom`의 설정에서 `local_memo_path`) 그 폴더도 복사합니다. 폴더 크기가 원본과 같은지 보고 넘어갑니다.
   ```powershell
   $b = "$HOME\peddy-update-backup"; New-Item -ItemType Directory "$b\Programs" | Out-Null
   foreach ($n in 'Peddy', 'AI Battery', 'Memos') {
     if (Test-Path "$env:LOCALAPPDATA\Programs\$n") { Copy-Item "$env:LOCALAPPDATA\Programs\$n" "$b\Programs\$n" -Recurse }
     reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\$n" "$b\$n.reg" /y
   }
   reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" "$b\Run.reg" /y
   reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" "$b\Approved.reg" /y
   Copy-Item "$HOME\.peddy" "$b\.peddy" -Recurse
   Copy-Item "$HOME\.memoit_custom" "$b\.memoit_custom" -Recurse
   New-Item -ItemType Directory "$b\.claude" | Out-Null; Copy-Item "$HOME\.claude\ai-battery*" "$b\.claude"
   ```
   설치된 앱 목록에 없는 앱은 `reg export`가 오류를 냅니다. 그 앱은 업데이트 시험에서 뺍니다.
3. **시험과 빌드.** 하나씩 합니다. 빌드는 낮은 우선순위로 돕니다.
   ```powershell
   .venv\Scripts\python.exe -m pytest -q
   .venv\Scripts\python.exe packaging\try_update.py build
   ```
4. **Peddy가 자신을 바꾸기.** 0.12.1을 깔고, 다른 창에서 `serve`를 켠 채로 둡니다.
   ```powershell
   Start-Process build\try\old\dist\Peddy-Setup.exe /S -Wait
   Remove-Item "$HOME\.peddy\updates.json" -ErrorAction SilentlyContinue
   .venv\Scripts\python.exe packaging\try_update.py serve     # 다른 창
   Start-Process "$env:LOCALAPPDATA\Programs\Peddy\Peddy.exe"
   ```
   - [ ] 1분 안에 새 버전이 나왔다고 말하고, 누르면 `업데이트`, `다운로드`, `다음에`가 나온다
   - [ ] `serve --wrong`으로 켜 두고 `업데이트`: "파일을 확인하지 못했어요"가 나오고 0.12.1이 그대로다(받는 곳이 열린다)
   - [ ] 설치 폴더의 파일 하나를 잡아 두고(`$f = [IO.File]::Open("$env:LOCALAPPDATA\Programs\Peddy\install.ps1", 'Open', 'Read', 'None')`, 끝나면 `$f.Close()`) `업데이트`: 못 했다고 말하고 0.12.1이 다시 켜진다
   - [ ] `serve`로 켜 두고 `업데이트`: 펫이 사라졌다가 돌아와 0.12.2라고 말하고, 트레이에 옛 아이콘이 남지 않는다. 옷과 자동 실행은 쓰던 그대로다
   - [ ] `/S /NoOutfits`로 0.12.1을 깔고 한 번 더: `_internal\peddy\frames\outfits`가 여전히 없다
5. **AI Battery와 Memos.** 이제 켜져 있는 0.12.2는 진짜 GitHub에 묻습니다. `~\.peddy\updates.json`에 네 앱의 진짜 번호가 적힌 다음, 설치된 앱의 번호를 낮춥니다. 30초 안에 새 버전이 나옵니다.
   ```powershell
   $u = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall'
   Set-ItemProperty "$u\AI Battery" DisplayVersion 0.0.1
   Set-ItemProperty "$u\Memos" DisplayVersion 0.0.1
   ```
   - [ ] AI Battery가 켜져 있을 때와 꺼져 있을 때: 켜져 있던 것만 다시 켜지고, 꺼 둔 자동 실행이 그대로다
   - [ ] Memos가 켜져 있을 때: 저장하고 닫혔다가 다시 켜지고, 메모가 그대로다
   - [ ] Memos의 환경설정을 저장하지 않고 열어 둔 채: "Memos를 닫으면 업데이트할게요"가 나오고, 닫으면 이어서 한다
   - [ ] 파일을 확인하지 못했다고 나오면 릴리스의 파일 이름이나 `assets[].digest`를 본다
   - [ ] 스마트 앱 컨트롤이나 백신이 받은 설치 파일을 막지 않는다
6. **트레이 메뉴.** `함께 쓰면 좋은 앱`에 안 깔린 앱만 나온다. 다 깔려 있으면 그 줄이 없다. 누르면 GitHub의 받는 곳이 열린다.
7. **되돌리기.** 세 앱을 종료하고 0.12.0으로 돌립니다. 메모와 설정은 이상이 있을 때만 백업에서 되돌립니다. 시험하는 동안 쓴 메모가 사라질 수 있습니다.
   ```powershell
   Remove-Item "$env:LOCALAPPDATA\Programs\Peddy" -Recurse -Force
   Copy-Item "$b\Programs\Peddy" "$env:LOCALAPPDATA\Programs\Peddy" -Recurse
   foreach ($n in 'Peddy', 'AI Battery', 'Memos', 'Run', 'Approved') { if (Test-Path "$b\$n.reg") { reg import "$b\$n.reg" } }
   ```
   AI Battery와 Memos는 시험이 끝나면 지금 릴리스가 깔려 있습니다. 이상하면 Peddy처럼 폴더를 되돌립니다. 백업은 Addy가 괜찮다고 할 때까지 지우지 않습니다.

자세한 까닭은 `~\.peddy\peddy.log`에 남습니다. 결과는 `docs/기록-home.md`에 적습니다.

**빌드가 PC를 가리던 것** (집 PC에서 찾음)

`build.py`가 Python 문서의 원문(`Doc/html/_sources/license.rst.txt`)을 꼭 찾았는데, 집 PC의 Python 3.13.3에는 `license.html`만 있어 멈췄습니다. 이제 `packaging/licenses.py`가 원문, html, 저장소의 사본 순서로 찾습니다. `LICENSE.txt`와 Tk의 `license.terms`도 같습니다. 찾는 일은 몇 분 걸리는 빌드보다 먼저 합니다.

- [ ] Python에 든 라이브러리의 글은 3.12.3의 사본만 있음. 3.13 문서가 있는 PC(집 PC)에서 `python packaging/licenses.py`를 실행해 3.13의 사본을 더하기

**릴리스하기 전에**

- [ ] 빌드 끝에 `NOTE:`가 나오지 않는지. 나오면 다른 버전의 라이선스 글이 들어간 것
- [ ] `docs/images/menu.png`에는 새 메뉴 두 줄이 아직 없음: 다시 만들기
- [ ] `peddy/__init__.py`의 버전과 CHANGELOG의 "다음 버전" 고치기. README와 `install.ps1`에 적힌 0.13.0도 그 번호와 맞는지
