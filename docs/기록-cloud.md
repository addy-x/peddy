# 작업 기록: 클라우드에서 한 일

## 2027-01-01 Teams 이모티콘과 업데이트 뒤 말풍선 (브랜치 `teams-emoticons`, main 99fc218에서 시작)

집 PC의 시험판(`experiments`)을 받아 앱에 넣었습니다. 릴리스할지는 Addy가 정합니다.

**한 일**

- `peddy/teams`: 버튼(`button.py`), 메뉴(`menu.py`), 기억하는 것(`book.py`), 붙여 넣기(`paste.py`), 아이콘(`icons.py`). 화면과 쓰는 법은 시험판 그대로입니다.
- `peddy/teams/__init__.py`: Teams의 창이 있으면 `Peddy.exe --teams`를 켭니다. 오류로 끝나면 10초, 1분, 10분, 1시간 뒤에 다시 켜 봅니다.
- 버튼 쪽은 Peddy가 끝나거나, 트레이 메뉴에서 끄거나, Teams의 창이 30초 동안 없으면 스스로 끝납니다.
- 설정은 `~/.peddy/teams.json`, 오류는 `~/.peddy/teams.log`. 시험판의 `~/.peddy-teams-test.json`은 처음 한 번 이어받고 지우지 않습니다.
- `peddy/emoticons`: 320px WebP를 240px로 줄임. 1800장이 45.5MB에서 26.7MB.
- `peddy/whatsnew.py`: 새 버전으로 처음 켜졌을 때 할 말. `업데이트` 버튼으로 했을 때도, 직접 덮어 설치했을 때도 한 번 말합니다. `updates.json`의 `ran`에 마지막으로 돈 버전을 적어 압니다.

**확인한 것**

- 자동 시험은 리눅스에서 돌렸습니다. `-transparentcolor`를 쓰는 시험 하나는 리눅스에서 전부터 안 됩니다.
- Windows용 Python과 PyInstaller를 Wine에서 돌려 설치 파일을 만들었고(133.5MB, 0.13.0은 108.7MB), 만든 `Peddy.exe`를 켰습니다. Teams를 흉내 낸 창이 생기면 버튼 프로그램이 켜지고, 메뉴에서 끄거나 Peddy를 강제로 끝내면 따라 끝납니다.
- 흉내 낸 Teams에서 메뉴 열기, 넣기(160px, 200px, 투명한 배경), 클립보드 되돌리기, 글자, 크기, 압정, 별, 순서 끌기. 입력칸에 온 키는 Ctrl과 V뿐이었습니다. 일부러 오류를 내도 계속 돌았습니다.
- 0.13.0이 남기는 `updates.json`으로 켜면 말풍선이 한 번 나옵니다.

**못 본 것**: 진짜 Windows와 진짜 Teams. Wine에는 UI Automation이 모자라 버튼 자리 찾기만 흉내로 바꿨습니다(그 코드는 시험판에서 그대로 옮김). `install.ps1`은 바뀌지 않았고 여기서 돌리지 않았습니다.

**집 PC에서 확인할 순서**

PowerShell 창에 그대로 붙여 넣습니다. 쓰던 저장소는 건드리지 않고 새 폴더를 씁니다.

1. 시험판 버튼이 켜져 있으면 끕니다.
   ```powershell
   Get-CimInstance Win32_Process | Where-Object CommandLine -like '*teams_button.py*' | ForEach-Object { Stop-Process -Id $_.ProcessId }
   ```
2. 받아서 설치 파일을 만듭니다.
   ```powershell
   cd $HOME
   git clone --depth 1 -b teams-emoticons https://github.com/addy-x/peddy peddy-0.14.0
   cd peddy-0.14.0
   py -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
   .venv\Scripts\python.exe packaging\build.py
   ```
3. 설치합니다. 쓰던 Peddy는 저절로 꺼지고 바뀝니다.
   ```powershell
   .\dist\Peddy-Setup.exe
   ```
4. 눈으로 봅니다.
   - [ ] Peddy가 켜지고 몇 초 뒤 "Peddy 0.14.0으로 업데이트했어요" 말풍선이 나온다
   - [ ] Teams에서 나와의 채팅을 열면 서식 버튼 왼쪽에 버튼이 하나만 뜬다
   - [ ] 메뉴에 시험판에서 쓰던 즐겨찾기와 순서가 그대로 있다
   - [ ] 이모티콘을 누르면 입력칸에 들어가고, 보내지지는 않는다
   - [ ] 트레이 메뉴 `Teams 이모티콘 버튼`을 끄면 버튼이 사라지고, 켜면 다시 나온다
   - [ ] 따로 띄운 채팅 창과 스레드 답글 칸에서도 버튼이 제자리에 뜬다
   - [ ] Peddy를 종료하면 버튼도 사라진다
5. 되돌리고 싶으면 [Releases](https://github.com/addy-x/peddy/releases)의 0.13.0을 덮어 설치합니다.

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

**집 PC에서 시험한 결과** (2026-12-27, 집 PC 세션의 보고. 자세한 것은 집 PC의 `docs/기록-home.md`)

- 자동 시험 1040개 통과. 고친 `build.py`로 `NOTE:` 없이 빌드됨.
- Peddy, AI Battery, Memos가 모두 업데이트됨. 옷, 자동 실행, 메모는 쓰던 그대로. `취소`, `다운로드`, `다음에`도 확인.
- 찾은 문제: 백신 같은 것이 파일을 1.5초만 잡아도 업데이트가 실패함. PowerShell 5.1의 `Move-Item`이 실패하면서 빈 폴더를 남겨 다음 시도도 다 막혔고, 새 버전의 파일이 잡히면 쓰던 Peddy가 한 칸 안쪽으로 되돌아와 켜지지 않았음.
- 고친 방법: `install.ps1`이 폴더의 이름을 한 번에 바꿈(`[IO.Directory]::Move`). 되돌릴 때도 다시 해 봄. 집 PC에서는 파일을 1.5초와 3초 잡았다 놓으면 업데이트되고, 끝까지 잡으면 쓰던 버전이 남았음.
- 못 본 것: `함께 쓰면 좋은 앱`에 앱이 나오는 모습(네 앱이 다 깔려 있었음), 인터넷이 끊기거나 디스크가 부족할 때, 고친 다음 `업데이트` 버튼으로 하면서 파일이 잡힌 경우.

**되살린 수정** (2026-12-28)

집 PC의 커밋 df9f323을 올리지 못해, 그 세션의 기록에서 같은 내용을 되살려 이 브랜치에 넣었습니다. 되살린 커밋은 Windows에서 아직 돌려 보지 않았습니다. 리눅스에서는 전체 시험과, 폴더 바꾸기가 잠깐 또는 끝까지 막히는 경우를 PowerShell 7로 흉내 낸 것만 통과했습니다. `tests/test_install_script.py`는 Windows에서만 돕니다.

집 PC의 `peddy-update-test` 폴더에는 같은 수정이 다른 커밋으로 남아 있습니다. 합치면 겹치니 GitHub의 것을 기준으로 하고, 거기서는 `docs/기록-home.md`만 가져옵니다.

**노트북(S_PC)에서 확인할 순서**

앱은 이제 노트북에서만 작업합니다. AI Battery와 Memos는 집 PC에서 확인했으니 다시 하지 않아도 됩니다. 명령은 아래 "Windows에서 시험하기"에 있습니다.

- [ ] 1번 준비, 2번 백업(노트북에서는 Peddy만 바꿉니다)
- [ ] `pytest -q tests/test_install_script.py`: 7개 통과. 그다음 전체 `pytest -q`
- [ ] 3번 빌드, 4번 Peddy가 자신을 바꾸기
- [ ] 4번에서 한 번 더: 설치 폴더의 파일을 잡아 두고 `업데이트`를 누른 다음, 펫이 사라지면 2초 뒤 놓기. 0.12.2로 돌아온다
- [ ] 6번 트레이 메뉴. 노트북에 안 깔린 앱이 있으면 `함께 쓰면 좋은 앱`의 모습도 보기
- [ ] 7번 되돌리기. 결과는 `docs/기록-notebook.md`에 적기

**Windows에서 시험하기**

명령은 진짜 PowerShell 창에서 합니다. Claude 앱 안의 명령창은 앱 전용으로 나뉜 레지스트리를 봐서 깔린 버전이 다르게 나올 수 있습니다(집 PC에서 겪음).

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
5. **AI Battery와 Memos.** 켜져 있는 0.12.2는 진짜 GitHub에 묻습니다. 4번의 답이 "오늘 물었음"으로 남아 있으니, Peddy를 종료하고 `~\.peddy\updates.json`을 지운 다음 다시 켭니다. 그 파일에 네 앱의 진짜 번호가 적힌 다음, 설치된 앱의 번호를 낮춥니다. 30초 안에 새 버전이 나옵니다.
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

- [ ] Python에 든 라이브러리의 글은 3.12.3의 사본만 있음. 집 PC의 3.13.3에는 문서가 있어 사본 없이 빌드됨. 3.13 문서가 있는 PC에서 `python packaging/licenses.py`를 실행하면 3.13의 사본이 더해짐

**0.13.0 준비** (2026-12-28)

- 노트북에서 자동 시험 1040개와 시험판 빌드가 통과함(Python 3.14.6, `NOTE:` 없음). 자세한 것은 `docs/기록-notebook.md`.
- 버전을 0.13.0으로, README에 버전 기록 표, 트레이 메뉴 그림을 새 메뉴로 바꿈.
- Hotzone Converter 0.4.0의 설치 파일을 `업데이트`로 설치함(`hotzone-converter`의 `setup-installer` 브랜치 98f2681의 기록대로). 아이콘도 새것으로. 0.4.0이 나오기 전에 이 버전을 쓰면 전처럼 `다운로드`만 나오므로 문제는 없음.
- 설치 프로그램이 "켜져 있다"(코드 2)고 하는데 Peddy에는 안 보이는 경우(예: 압축을 풀어 쓰던 0.3.0이 따로 켜져 있음), 끝없이 다시 하지 않고 두 번째에 실패로 알림.
- 시험판의 번호(0.12.1, 0.12.2)는 0.13.0보다 낮음. 다음에 또 시험하려면 `packaging/try_update.py`의 `OLD`와 `NEW`를 그때 나온 버전보다 높게 고침.

**릴리스하는 순서** (Addy: "핫존컨버터까지 끝나면 한번에 릴리즈 까지 최신화해서 올리자")

- [ ] Hotzone Converter 0.4.0을 먼저 릴리스. 릴리스에 `Hotzone-Converter-Setup.zip`이 있는지 보기
- [ ] 나온 날이 2026-12-28이 아니면 CHANGELOG와 README 표의 날짜 고치기
- [ ] Windows에서 전체 `pytest`와 `packaging/build.py`. 빌드 끝에 `NOTE:`가 나오지 않는지(나오면 다른 버전의 라이선스 글이 들어간 것)
- [ ] main에 합치고 태그 `v0.13.0`, 릴리스에 `dist/Peddy-Setup.zip`과 `Peddy-Setup.exe`(전 버전처럼 둘 다). 태그나 zip의 이름이 다르면 업데이트가 안 됨
- [ ] 나온 뒤: API의 `assets[].digest`에 `sha256:`이 있는지(0.12.0의 릴리스에는 있음), 새 Peddy가 Hotzone Converter 0.4.0을 찾는지
