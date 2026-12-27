# Peddy

작업 표시줄 위를 날아다니거나 뛰어다니는 작은 펫입니다. 처음 만나는 펫은 가오리 Manto입니다. 시각을 알려 주고 Claude Code의 답변을 말풍선으로 띄웁니다. Windows 전용입니다.

**[⬇ 설치 파일 내려받기 (Peddy-Setup.zip)](https://github.com/addy-x/peddy/releases/latest/download/Peddy-Setup.zip)** · [변경 기록](CHANGELOG.md) · [모든 버전](https://github.com/addy-x/peddy/releases)

![Peddy의 캐릭터 18가지. 위는 날아다니는 Manto, Twirl, Mochi, Echo, Bloop, Zip, 아래는 땅에서 다니는 Bonk, Donut, Tank, Lotl, Maple, Nimbus, Pip, Yuzu, Inky, Coco, Hugo, Lime](docs/images/characters.png)

| | |
|---|---|
| **캐릭터 18가지** | 가오리 Manto를 비롯해 나는 여섯과 땅에서 다니는 열둘, 저마다 다른 재주, 내 그림도 넣기 |
| **작업 표시줄이 놀이터** | 모니터가 여러 대면 모두 오가고, 마우스로 집어 옮기기 |
| **시각 알림** | 정각마다 재주와 함께 알림, 누르면 날짜와 시각(AI Battery를 함께 쓰면 남은 사용량) |
| **Claude Code 답변** | 새 답변을 말풍선으로, 우클릭하면 마지막 답변 전체 보기 |
| **달마다 갈아입는 옷** | 새해부터 산타까지 열네 벌, 그달이 되면 저절로 갈아입고 직접 고르기도 |
| **내 취향대로** | 여덟 가지 파스텔 색과 저절로 바뀌는 색, 도트 모양, 세 단계 크기, 다섯 단계 속도 |
| **새 버전 알림** | 설치한 내 앱들의 새 버전을 알려 주고, 누르면 업데이트까지 |
| **AI 사용량** ([AI Battery](https://github.com/addy-x/ai-battery) 필요) | Gemini·Claude의 남은 사용량과 초기화 시각 |

마지막 줄만 AI Battery가 있어야 하고, 나머지는 Peddy만 설치하면 됩니다.

## 목차

1. [시작하기](#시작하기)
2. [펫과 놀기](#펫과-놀기)
3. [말풍선](#말풍선)
4. [새 버전 알림](#새-버전-알림)
5. [AI Battery와 함께 쓰기](#ai-battery와-함께-쓰기)
6. [트레이 메뉴](#트레이-메뉴)
7. [자주 묻는 질문](#자주-묻는-질문)
8. [개발](#개발)
9. [라이선스](#라이선스)

## 시작하기

64비트 Windows에서 씁니다. 관리자 권한도 Python도 필요 없습니다.

1. [Peddy-Setup.zip](https://github.com/addy-x/peddy/releases/latest/download/Peddy-Setup.zip)을 내려받아 압축을 풉니다. (우클릭 → `압축 풀기`)
2. 안에 있는 `Peddy-Setup.exe`를 실행합니다. "Windows의 PC 보호" 창이 뜨면 `추가 정보` → `실행`을 누릅니다. 서명하지 않은 파일이라 나오는 안내입니다.
3. `확인`을 누르고 달마다 갈아입는 옷도 설치할지 고릅니다. 옷까지 설치하면 약 70MB를 더 씁니다. 두 경우의 용량이 그 창에 나옵니다.
4. 설치가 끝나면 바로 켤 수 있습니다. 다음부터는 시작 메뉴에서 `Peddy`를 찾습니다.

설치하면 Windows에 로그인할 때 저절로 켜집니다. 트레이 메뉴의 `Windows 시작 시 자동 실행`에서 끌 수 있습니다.

**새 버전**이 나오면 [Peddy가 알려 주고 업데이트합니다](#새-버전-알림). 0.12.0까지는 이 기능이 없으니 처음 한 번은 같은 방법으로 덮어 설치합니다. 설정은 그대로 남습니다. 옷을 나중에 넣거나 빼고 싶을 때도 다시 설치하면서 고르면 됩니다. 옷을 빼도 내려받는 파일의 크기는 같습니다.

**지울 때**는 Windows 설정 → 앱 → 설치된 앱에서 Peddy를 제거합니다. `~/.peddy`의 설정과 내 그림은 남으니 필요 없으면 그 폴더도 지웁니다.

## 펫과 놀기

![가오리 Manto가 날고, 자고, 마우스에 들리고, 재주를 부리는 모습. 가운데는 원래 색과 여덟 가지 색, 도트 모양, 아래는 검정, 치즈, 고등어 무늬의 고양이 Inky](docs/images/looks.png)

- **캐릭터:** 처음에는 Manto가 나옵니다. 트레이 메뉴 `캐릭터`에서 그림을 보고 바꿉니다.
- **옮기기:** 마우스로 끌어다 놓으면 한동안 그 근처에 머뭅니다.
- **제자리에 두기:** 트레이 메뉴에서 켜면 돌아다니지 않고 그 자리에서 걷고 재주를 부립니다. 끌어다 놓으면 새 자리에 머물고, 다시 켜도 그 자리에 있습니다. 펫을 마우스로 잡은 채 스페이스바를 눌러도 켜지고, 한 번 더 잡고 누르면 꺼집니다.
- **재주:** 캐릭터마다 서너 가지가 있고, 그중 하나가 무작위로 나옵니다. [아래](#캐릭터마다-다른-재주)에 따로 적었습니다. 트레이 메뉴 `재주 부리기`로 시킬 수 있습니다.
- **잠:** 가끔 졸고, 3분 동안 컴퓨터를 쓰지 않으면 잡니다. 트레이 메뉴 `재우기`로 재울 수도 있습니다.
- **색과 모양:** 트레이 메뉴 `색`에서 고르거나 저절로 바뀌게 하고, `모양`에서 도트로 바꿉니다. 몸 색만 파스텔톤으로 바뀝니다. Inky에는 `치즈`와 `고등어` 무늬도 있습니다.
- **옷:** 열네 벌을 달마다 갈아입습니다. [아래](#달마다-갈아입는-옷)에 따로 적었습니다.
- **크기:** 트레이 메뉴 `크기`에서 1부터 3까지 고릅니다. 처음에는 1이고, 2는 1.5배, 3은 두 배입니다.
- **숨기기:** 트레이 메뉴 `펫 보이기`를 끕니다. 전체 화면으로 쓰는 동안에는 저절로 숨습니다.

### 달마다 갈아입는 옷

![Manto, Echo, Maple, Inky, Hugo, Lime이 입은 열네 벌. 새해, 설날 한복, 병아리 책가방, 벚꽃, 카네이션, 우비, 물놀이, 수박 모자, 추석 한복, 핼러윈, 단풍 목도리, 빼빼로데이, 산타, 루돌프](docs/images/outfits.png)

캐릭터 18가지 모두 열네 벌이 있습니다. 트레이 메뉴 `옷`이 `자동`이면 때에 맞춰 저절로 갈아입습니다.

- **1월~11월:** 달마다 한 벌씩 있습니다.
- **빼빼로데이:** 11월 5일부터 11일까지는 단풍 목도리 대신 빼빼로데이 옷을 입습니다.
- **12월:** 산타와 루돌프 중 하나를 날마다 새로 고릅니다.
- **직접 고르기:** `옷`에서 고른 옷은 그달 동안 입고, 달이 바뀌면 `자동`으로 돌아갑니다. `안 입음`은 다시 바꿀 때까지 그대로입니다.

하마 Hugo는 바지까지 갖춰 입고, 몸이 자유롭게 늘어나는 Lime은 옷 대신 모자나 꽃 같은 액세서리를 합니다. 고래 Echo의 설날 옷은 갓과 색동 목도리입니다. 직접 넣은 그림은 옷을 입지 않습니다. 옷 없이 설치했다면 펫은 늘 원래 모습이고 `옷` 메뉴도 나오지 않습니다.

### 캐릭터마다 다른 재주

| 캐릭터 | 재주 |
|---|---|
| Manto | 공중제비, 거품 고리, 물 위로 뛰어오르기 |
| Bloop | 부풀어 오르기, 빛나기, 공 던지기 |
| Echo | 물 위로 솟구치기, 물줄기로 공 띄우기, 무지개 만들기 |
| Mochi | 춤추기, 반짝이 가루 뿌리기, 전등 구경 |
| Twirl | 빙글빙글 돌기, 땅에서 싹 틔우기, 물 털기 |
| Zip | 공중제비, 도토리 까기, 볼 채우기 |
| Bonk | 공중제비, 콩나무 타기, 줄넘기 |
| Coco | 뒷발로 뛰기, 비눗방울 놀이, 춤추기 |
| Donut | 구르기, 훌라후프, 설탕 털기 |
| Inky | 기지개, 상자 놀이, 털실 놀이 |
| Lotl | 신나서 뛰기, 거품 목욕, 바가지 쓰기 |
| Maple | 덮치기, 낙엽 속으로 뛰어들기, 꼬리잡기 |
| Nimbus | 구르기, 부풀어 떠오르기, 비 맞고 털기 |
| Pip | 배로 미끄러지기, 알 품기, 생선 받아먹기 |
| Tank | 껍질에 숨기, 공놀이, 뼈다귀 찾기 |
| Yuzu | 과일 얹고 쉬기, 온천, 풀 먹기 |
| Hugo | 근육 자랑, 덤벨 들기, 낮잠, 선글라스 쓰기 |
| Lime | 몸 늘이기, 미끄러지기, 구르기, 물구나무서기와 저글링 |

옷을 입고 있을 때 두 번째나 세 번째 재주를 부리면 구름이 펑 하고 나오면서 옷을 벗고, 재주가 끝나면 다시 펑 하고 입습니다. 첫 번째 재주와 Hugo, Lime의 재주는 옷을 입은 채로 합니다.

### 내 그림 넣기

트레이 메뉴 `캐릭터` → `캐릭터 그림 폴더 열기…`로 연 폴더(`~/.peddy/pets`)에 그림을 넣으면 3초 안에 메뉴에 나타납니다.

- 파일 이름이 `run-말.png`면 뛰고, `crawl-젤리.png`면 기어가고, `fly-드래곤.png`면 납니다.
- 오른쪽을 보는 그림이어야 합니다.
- 배경이 투명한 PNG가 가장 깔끔합니다. 단색 배경은 알아서 지우지만 고리 가운데처럼 막힌 곳은 남습니다.

동작 그림을 넣으면 기본 캐릭터처럼 움직입니다. 같은 이름의 PNG를 그 폴더 안의 `frames` 폴더에 넣습니다(예: `frames/crawl-젤리.png`).

- 340×340칸 16개를 가로로 잇습니다. 배경은 투명하게, 발은 칸 위에서 300픽셀 높이에 맞춥니다.
- 1~8번은 움직임, 9~10번은 잠, 11번은 들렸을 때, 12번은 재주, 13~16번은 옆에서 앞으로 도는 모습입니다.
- `crawl-`의 1~8번은 몸을 모은 모습에서 앞으로 늘어나고(5번이 가장 긴 모습) 뒤가 따라붙어 다시 모이는 순서입니다.
- 아래에 같은 크기의 줄을 더하면 줄마다 재주 하나가 됩니다. 재주를 부릴 때 그중 하나가 나옵니다.
- 더 부드럽게 움직이게 하려면 `frames/crawl-젤리-moves.png`처럼 이름 뒤에 `-moves`를 붙인 파일을 더합니다. 움직임 한 바퀴를 원하는 장수로 이어 그립니다.

## 말풍선

![펫을 누르면 나오는 시각, 우클릭하면 나오는 Claude의 마지막 답변, AI Battery를 함께 쓸 때 누르면 나오는 사용량](docs/images/bubbles.png)

- **누르기:** AI Battery를 함께 쓰면 남은 사용량이 나오고, 보여 줄 사용량이 없으면 날짜와 시각이 나옵니다. 8초 뒤에 닫히고, 다시 눌러도 닫힙니다. 새 버전이 있으면 그 위에 버튼이 나오고, 이때는 15초 동안 열려 있습니다. 업데이트하는 동안에는 끝날 때까지 열려 있습니다.
- **우클릭:** Claude의 마지막 답변 전체가 큰 말풍선으로 나옵니다. 표도 칸에 맞춰 보입니다. 아직 답변이 없으면 누를 때와 같은 말풍선이 나옵니다.

새 소식은 펫이 먼저 말합니다.

![정각 알림, Claude 답변, 사용량 알림 말풍선](docs/images/news.png)

- **정각 알림:** 정각이 되면 재주를 부리고 시각을 알려 줍니다.
- **Claude 답변:** Claude Code가 하는 말을 600자까지 띄웁니다. 작업 중간에 하는 말도 나옵니다. 길면 전광판처럼 흘러가고, 누르면 Claude 앱이 앞으로 나옵니다.

Claude 답변은 이 PC의 대화 기록(`~/.claude/projects`)을 읽기만 합니다. 어디에도 저장하거나 보내지 않습니다.

## 새 버전 알림

![켰을 때 새 버전이 나왔다고 말하는 Manto, 누르면 나오는 업데이트와 다운로드 버튼, 트레이 메뉴의 함께 쓰면 좋은 앱](docs/images/updates.png)

Peddy와 함께 설치한 [AI Battery](https://github.com/addy-x/ai-battery), [Memos](https://github.com/addy-x/Memos), [Hotzone Converter](https://github.com/addy-x/hotzone-converter)의 새 버전을 알려 줍니다. 설치하지 않은 앱은 알리지 않습니다.

- **켰을 때:** 새 버전이 있으면 펫이 한 번 말하고 저절로 닫힙니다. 여러 개면 하나로 묶습니다.
- **업데이트:** 펫을 누르면 나오는 말풍선에서 누르면 Peddy가 새 버전을 내려받아 설치합니다. 켜져 있던 앱은 새 버전으로 다시 켭니다. 여러 앱을 누르면 차례로 하고 Peddy는 마지막에 합니다.
- **다운로드:** GitHub의 받는 곳만 엽니다. 직접 설치하고 싶을 때 씁니다. 압축을 풀어 쓰는 Hotzone Converter는 이 버튼만 나옵니다.
- **다음에:** 그 버전은 다시 알리지 않습니다. 더 새 버전이 나오면 알립니다.
- **함께 쓰면 좋은 앱:** 아직 없는 앱은 트레이 메뉴 맨 아래에서만 소개합니다. 설치하면 목록에서 빠지고 새 버전 알림이 저절로 켜집니다. 다 있으면 이 메뉴도 사라집니다.

업데이트는 버튼을 눌렀을 때만 합니다.

- 받은 파일의 크기와 SHA-256이 GitHub가 알려 준 값과 같을 때만 실행합니다. 다르거나 확인할 값이 없으면 실행하지 않고 받는 곳을 엽니다.
- 인터넷이 끊기거나 설치하지 못하면 쓰던 버전이 그대로 남습니다.
- 설정, `Windows 시작 시 자동 실행`, 옷을 뺀 설치는 쓰던 그대로입니다.
- Peddy를 업데이트할 때는 펫이 잠깐 사라졌다가 새 버전으로 돌아옵니다.
- Memos는 글을 저장하고 스스로 닫혔다가 다시 켜집니다. 저장하지 못한 글이 있어 닫히지 않으면 억지로 끄지 않고 기다렸다가, 직접 닫으면 이어서 합니다.

확인은 하루에 한 번, 설치된 앱의 최신 버전 번호를 GitHub에 묻는 것뿐입니다. 이 PC나 사용자에 대한 정보는 보내지 않습니다. 트레이 메뉴 `새 버전 알림`을 끄면 아무것도 묻지 않습니다. 인터넷이 안 되면 조용히 있다가 나중에 다시 확인합니다.

## AI Battery와 함께 쓰기

[AI Battery](https://github.com/addy-x/ai-battery)는 Gemini와 Claude의 남은 사용량을 보여 주는 별도의 위젯입니다. 사용량 말풍선과 사용량 알림에는 AI Battery가 필요합니다. Peddy는 AI Battery가 저장해 둔 값을 읽기만 하고 직접 조회하지 않습니다.

- **사용량 칸:** 링은 5시간, 옆의 세로 막대는 주간 몫에서 남은 양입니다. 30% 이하는 노란색, 10% 이하는 빨간색입니다.
- **사용량 알림:** 남은 %가 바뀌면 그 항목만 알리고, 초기화 10분 전에 한 번 더 알립니다.
- **펫의 속도:** 가장 적게 남은 값에 맞춰 느려집니다. 0%가 되면 멈춰서 쉽니다.

AI Battery 1.1.0 이상이면 말풍선에는 거기서 연결된 것으로 나오는 항목만 나옵니다. 로그인이 만료된 항목에는 느낌표와 "다시 로그인이 필요해요"가 나오고, 펫의 속도에는 영향을 주지 않습니다. 1.0.5까지는 연결 상태를 저장하지 않으므로 저장된 값이 있는 항목이 나옵니다.

## 트레이 메뉴

작업 표시줄 오른쪽의 펫 아이콘을 우클릭합니다. 가운데는 `캐릭터`, 오른쪽은 `색`을 연 모습입니다.

![트레이 메뉴와 캐릭터 메뉴, 색 메뉴](docs/images/menu.png)

`펫 속도`와 `글자 흐르는 속도`는 다섯 단계에서 고릅니다. 글자 속도는 다음 말풍선부터 바뀝니다.

## 자주 묻는 질문

<details>
<summary><b>펫이 안 보여요</b></summary>

<br>

1. 시작 메뉴에서 Peddy를 한 번 더 실행합니다. 숨겨 둔 펫이면 다시 나옵니다.
2. 전체 화면으로 쓰는 프로그램이 있으면 끝날 때까지 숨어 있습니다.
3. 모니터가 여러 대면 다른 모니터의 작업 표시줄에 있을 수 있습니다.
4. 직접 넣은 그림을 열지 못하면 펫이 숨습니다. 트레이 메뉴 `캐릭터`에서 다른 캐릭터를 고릅니다.

그래도 안 보이면 `~/.peddy/peddy.log`에 이유가 남아 있는지 봅니다.

</details>

<details>
<summary><b>트레이에 아이콘이 없어요</b></summary>

<br>

작업 표시줄 오른쪽의 `^`를 눌러 봅니다. 늘 보이게 하려면 Windows 설정 → 개인 설정 → 작업 표시줄 → 기타 시스템 트레이 아이콘에서 Peddy를 켭니다.

</details>

<details>
<summary><b>사용량이 안 나와요</b></summary>

<br>

- [AI Battery](https://github.com/addy-x/ai-battery)가 설치되어 있고 켜져 있는지 봅니다. Peddy 혼자서는 사용량을 조회하지 않습니다.
- AI Battery에 그 항목이 보이는지 확인합니다. 거기에 없으면 Peddy에도 나오지 않습니다.
- AI Battery의 `표시할 항목`에서 숨긴 항목은 Peddy에서도 빠집니다.
- 알림만 안 온다면 트레이 메뉴 `사용량 알림`이 켜져 있는지 봅니다.

</details>

<details>
<summary><b>Claude에 "오래된 값"이라고 나와요</b></summary>

<br>

AI Battery가 20분 넘게 새 값을 읽지 못했다는 뜻입니다. AI Battery가 꺼져 있거나 Claude 로그인이 끝났을 때 나옵니다.

</details>

<details>
<summary><b>Claude 답변이 안 나와요</b></summary>

<br>

이 PC에서 쓰는 Claude Code의 답변만 나옵니다. claude.ai 웹의 대화는 읽지 못합니다. Peddy를 켜기 전에 나온 답변도 보여 주지 않으니 새 답변을 기다려 보세요. 트레이 메뉴 `Claude 답변 보여 주기`가 켜져 있는지도 확인합니다.

</details>

<details>
<summary><b>답변이 화면에 보이는 게 싫어요</b></summary>

<br>

트레이 메뉴 `Claude 답변 보여 주기`를 끕니다. 화면을 공유하거나 발표할 때는 꺼 두는 편이 좋습니다.

</details>

<details>
<summary><b>업데이트하지 못했다고 나와요</b></summary>

<br>

- **인터넷이 끊겼어요, 디스크에 자리가 부족해요:** 고친 다음 `업데이트`를 다시 누릅니다. 자리는 내려받는 파일의 여섯 배(Peddy는 약 650MB)가 잠깐 필요합니다.
- **그 밖의 이유:** `다운로드`로 받아 직접 설치합니다. 스마트 앱 컨트롤이 켜진 PC에서는 서명하지 않은 설치 파일이 막힐 수 있습니다.

자세한 이유는 `~/.peddy/peddy.log`에 남습니다.

</details>

<details>
<summary><b>새 버전이 나왔는데 알림이 없어요</b></summary>

<br>

- 확인은 하루에 한 번이라 그날 이미 확인했다면 다음 날 알립니다.
- `다음에`를 누른 버전은 다시 알리지 않습니다. 트레이 메뉴 `새 버전 알림`이 켜져 있는지도 봅니다.
- 회사 네트워크처럼 GitHub가 막힌 곳에서는 확인하지 못합니다. `~/.peddy/peddy.log`에 `no answer about new versions`라고 남습니다.
- Hotzone Converter는 압축을 풀어 쓰는 앱이라, `Windows 시작 시 자동 실행`을 한 번이라도 켠 적이 있거나 `C:\Tools\HotzoneConverter`에 있어야 찾습니다.
- 4.0.0보다 오래된 Memos는 몇 버전인지 알 수 없어 알리지 않습니다.

</details>

<details>
<summary><b>설치 파일이 실행되지 않아요</b></summary>

<br>

"Windows의 PC 보호" 창에서는 `추가 정보` → `실행`을 누릅니다. 스마트 앱 컨트롤이 켜진 PC에서는 서명하지 않은 파일이 막힐 수 있습니다.

</details>

## 개발

### 실행과 빌드

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller pytest
.venv\Scripts\python.exe -m peddy               # 소스에서 실행
.venv\Scripts\python.exe -m pytest              # 테스트
.venv\Scripts\python.exe packaging\build.py     # dist\Peddy\Peddy.exe, dist\Peddy-Setup.exe와 zip
powershell -ExecutionPolicy Bypass -File packaging\install.ps1   # 빌드한 것을 이 PC에 설치
```

`Peddy-Setup.exe /S`는 묻지 않고 옷까지 설치하고, `/S /NoOutfits`는 옷을 뺍니다. `/Update`는 Peddy가 스스로 업데이트할 때 쓰는 것으로, 옷과 자동 실행을 쓰던 그대로 두고 끝나면 Peddy를 다시 켭니다. 바꾸다 실패하면 쓰던 버전으로 되돌립니다.

설정, 로그, 내 그림은 `~/.peddy`에, 프로그램은 `%LOCALAPPDATA%\Programs\Peddy`에 있습니다.

### 다른 앱 붙이기

앱마다 `peddy/sources/`에 파일 하나를 둡니다. `read()`가 `Item` 목록을 돌려주는 클래스를 쓰고 `peddy/sources/__init__.py`의 `SOURCES`에 더하면 끝입니다.

```python
class Memos:
    name = "Memos"

    def read(self) -> list[Item]:
        return [Item("오늘 할 일", ("3개 남았어요",))]
```

- `lines`는 말풍선에 나오는 글, `energy`(0~1)는 펫의 속도입니다. 속도와 상관없는 앱은 `energy`를 비워 둡니다.
- 펫을 누르면 `gauge`(남은 양, 링과 막대)가 있는 항목만 나옵니다. 그런 항목이 하나도 없을 때 나머지가 시각과 함께 나옵니다.
- 보여 줄 값이 없으면 빈 목록을 돌려줍니다. 그러면 말풍선에 칸이 생기지 않습니다.
- 새 일이 생겼을 때 펫이 먼저 말하게 하려면 `news()`를 쓰고 `NEWS`에도 더합니다.
- `read()`는 3초마다 불립니다. 그 앱이 저장해 둔 파일만 읽고, 쓰거나 네트워크를 쓰지 않습니다.
- 한 앱을 읽다가 오류가 나도 나머지는 그대로 나옵니다.

새 버전을 알릴 앱은 `peddy/updates.py`의 `APPS`에 한 줄로 적고, 아이콘을 `peddy/apps`에 넣습니다. Windows의 설치된 앱 목록(`HKCU\...\Uninstall\<앱 이름>`)에 `DisplayVersion`과 `InstallLocation`이 있으면 찾는 코드는 더 쓰지 않아도 됩니다. GitHub 릴리스의 태그는 `v1.2.3`처럼 숫자여야 하고, 미리 보기 릴리스는 알리지 않습니다. `업데이트` 버튼까지 나오게 하려면 `setup`에 설치 파일 이름을 적습니다. 릴리스에 `<이름>.zip`이 있고 그 안에 `/S`로 묻지 않고 설치하는 `<이름>.exe`가 있어야 합니다. 내려받아 설치하는 코드는 `peddy/installer.py`입니다. 답과 미룬 버전은 `~/.peddy/updates.json`에 둡니다.

AI Battery에서는 `~/.claude`의 `jam-usage.json`, `claude-usage.json`, 연결 상태가 적힌 `ai-battery-status.json`, 숨긴 항목을 알기 위한 `ai-battery.json`을 읽습니다. 연결됐는지는 AI Battery만 정하고 Peddy는 따로 판단하지 않습니다.

### 그림

기본 캐릭터의 동작 그림은 Gemini가 그린 `design/pet-motion`의 원본으로 `packaging/make_pets.py`가 만듭니다. Maple, Yuzu, Inky, Coco의 원본은 걷는 모습과 색 등을 손본 것입니다. Hugo는 `design/pet-motion/hugo.png`의 그림 한 장을 관절 인형처럼 움직여 `packaging/make_hugo.py`가 만듭니다. Lime은 완성된 그림을 `peddy/pets`와 `peddy/frames`에 바로 넣은 것입니다. 처음 시안은 `design/pet-concepts`에 있습니다.

옷을 입은 그림은 같은 원본에 Gemini가 옷을 입혀 다시 그린 것이고, `packaging/make_outfits.py`가 `peddy/frames/outfits`로 만듭니다. 원본은 커서 `winter-art` 브랜치의 `docs/winter-art`에만 있습니다. 옷을 더하려면 `peddy/art.py`의 `OUTFITS`에 메뉴 이름, 폴더 이름, 입을 달(며칠만 입을 옷이면 첫날과 끝날도)을 한 줄 적고 `docs/winter-art` 폴더를 주어 실행합니다. Hugo는 팔을 벌린 몸 옷, 머리에 쓰는 것, 앞모습을 따로 그린 한 장(`hugo.png`)을 관절마다 나눠 입히고, Lime은 `lime-accessories.png`의 액세서리를 모든 칸에서 눈의 자리와 기울기에 맞춰 얹습니다.

```powershell
.venv\Scripts\python.exe packaging\make_outfits.py ..\winter-art\docs\winter-art
.venv\Scripts\python.exe packaging\make_hugo_outfits.py ..\winter-art\docs\winter-art
.venv\Scripts\python.exe packaging\make_lime_outfits.py ..\winter-art\docs\winter-art
```

캐릭터마다 두 번째와 세 번째 재주는 같은 브랜치의 `docs/winter-art/tricks`에 있는 그림으로 `packaging/make_tricks.py`가 `peddy/frames/tricks`에 만듭니다. 이 스크립트에는 numpy도 필요합니다. 공이나 낙엽처럼 몸이 아닌 부분은 `-props.png`에 따로 적어 두어, 색을 골라도 물들지 않습니다.

```powershell
.venv\Scripts\python.exe packaging\make_tricks.py ..\winter-art\docs\winter-art\tricks
```

이 README의 그림은 앱의 그리기 코드에 예시 값을 넣어 만든 것입니다.

Gemini 웹에서 그림을 몇 장씩 뽑을 수 있는지와 시키는 요령은 [docs/image-making.md](docs/image-making.md)에 적어 둡니다.

## 라이선스

Peddy는 [MIT License](LICENSE)입니다. (Copyright (c) 2026 ADER) 저작권 표시와 라이선스 글만 남기면 누구나 쓰고, 고치고, 나눠 줄 수 있습니다.

함께 쓰는 라이브러리는 각자의 라이선스를 따릅니다. 전체 목록은 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)에 있고, 전문은 설치 폴더의 `licenses`에 들어 있습니다.

| 라이브러리 | 쓰는 곳 | 라이선스 |
|---|---|---|
| [pystray](https://github.com/moses-palmer/pystray) | 트레이 아이콘과 메뉴 | LGPL-3.0 |
| [Pillow](https://github.com/python-pillow/Pillow) | 그림 | MIT-CMU |
| [six](https://github.com/benjaminp/six) | pystray가 씀 | MIT |
