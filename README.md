# Discord 개인 음성방 봇



유저가 지정한 음성 채널에 입장하면 `서버 별명님의 개인 방`을 자동 생성하고, 설정한 대기 시간 뒤 유저를 개인방으로 이동시키는 Python 봇입니다. 개인방이 비면 자동 삭제되며, 방 소유자는 음성방 채팅의 관리 패널에서 방과 이용자를 관리할 수 있습니다.



## 주요 기능



- `/방생성설정 음성채널 이동대기초`로 생성 트리거 음성 채널과 이동 대기 시간(0~60초)을 설정합니다. 서버 관리 권한이 필요합니다.
- 
- 새 방은 트리거 채널과 같은 카테고리에 생성되며, 방 이름은 `서버 별명님의 개인 방`입니다.
- 
- 새 방 생성 후 대기 시간이 끝나면 아직 트리거 채널에 있는 유저를 새 방으로 이동시킵니다.
- 
- 마지막 유저가 나가면 봇이 만든 개인방을 자동 삭제합니다.
- 
- 패널에서 최대 인원, 방 이름, 방 잠금/해제를 조정합니다.
- 
- 유저 선택 메뉴에서 서버 마이크 음소거/해제, 서버 헤드셋 음소거/해제, 개별 입장 차단/해제를 적용합니다. 장치 자체가 아닌 Discord 서버 음성 상태를 변경합니다.
- 
- `/개인방패널`로 패널을 다시 게시할 수 있습니다. 패널 조작은 방 소유자만 가능합니다.
- 
- 서버별 설정은 `data/settings.json`에 저장됩니다.
- 


## 준비물



- Python 3.10 이상
- 
- Discord 애플리케이션 및 봇 토큰
- 
- 봇 권한: 채널 보기, 채널 관리, 채널 입장, 메시지 보내기, 메시지 기록 보기, 멤버 이동, 멤버 음소거, 멤버 헤드셋 음소거
- 


## Discord 봇 만들기



1. [Discord Developer Portal](https://discord.com/developers/applications)에서 **New Application**을 선택합니다.
2. 
2. **Bot** 메뉴에서 봇을 생성하고 토큰을 발급합니다. 토큰은 비밀번호와 같으므로 `.env`에만 저장하세요.
3. 
3. **Bot → Privileged Gateway Intents**에서 **Server Members Intent**를 켭니다. 봇의 기본 Guilds 및 Voice States 인텐트도 사용합니다.
4. 
4. **OAuth2 → URL Generator**에서 `bot`과 `applications.commands`를 선택합니다. `View Channels`, `Manage Channels`, `Move Members`, `Mute Members`, `Deafen Members`, `Send Messages`, `Read Message History`, `Connect` 권한을 선택해 만든 URL로 봇을 서버에 초대합니다.
5. 
5. 봇 역할이 생성 대상 채널보다 높은지, 대상 카테고리에서 필요한 권한이 있는지 확인합니다.
6. 


## 로컬 실행



```bash

git clone https://github.com/solomon2319731/discord-private-voice-bot.git

cd discord-private-voice-bot

python -m venv .venv

# macOS / Linux: source .venv/bin/activate

# Windows PowerShell: .venv\\Scripts\\Activate.ps1

python -m pip install -r requirements.txt

cp .env.example .env

```



Windows에서는 `.env.example`을 복사해 `.env`로 이름을 바꿉니다. `.env`에 발급받은 토큰을 넣으세요.



```dotenv

DISCORD_TOKEN=여기에_봇_토큰

LOG_LEVEL=INFO

```



실행:



```bash

python bot.py

```



## 서버 설정 및 사용



1. 봇을 켠 뒤 서버에서 `/방생성설정`을 입력합니다.
2. 
2. `음성채널`에서 입장 트리거로 사용할 음성 채널을 고르고, `이동대기초`에 0~60초를 지정합니다.
3. 
3. 유저가 트리거 채널에 들어오면 개인방이 만들어집니다. 대기 시간이 지난 뒤에도 트리거 채널에 있으면 개인방으로 이동합니다.
4. 
4. 생성된 음성방의 **음성방 채팅**에 게시된 패널을 사용합니다. 패널이 필요하면 해당 개인방에서 `/개인방패널`로 다시 올릴 수 있습니다.
5. 


명령어가 보이지 않으면 봇이 실행 중인지 확인하고 잠시 기다린 뒤 Discord 클라이언트를 새로고침하세요. 명령어 동기화에 시간이 걸릴 수 있습니다.



## 권한과 동작 참고



- `/방생성설정`은 서버 관리 권한이 필요합니다. 설정은 서버별로 저장됩니다.
- 
- 봇 역할보다 높은 역할을 가진 유저는 Discord 제한 때문에 음소거/헤드셋 음소거를 변경하지 못할 수 있습니다.
- 
- 개별 입장 차단은 해당 유저의 `Connect` 권한을 거부합니다. 해제하면 개별 덮어쓰기를 허용 상태로 복구합니다.
- 
- 방 잠금은 `@everyone`의 `Connect`를 거부하고, 잠금 해제는 해당 개별 덮어쓰기를 초기화합니다. 다른 역할의 권한이 있으면 접근 결과가 다를 수 있습니다.
- 
- 자동 삭제는 봇이 생성한 개인방에만 적용됩니다. 트리거 채널이나 다른 음성 채널은 삭제하지 않습니다.
- 
- 봇이 오프라인이면 생성·이동·삭제 이벤트를 처리하지 못합니다. 상시 운영하려면 계속 실행되는 서버/호스팅 환경이 필요합니다.
- 
- 공개 저장소에는 소스 코드와 예시 설정만 포함됩니다. 실제 토큰과 서버 설정 데이터는 포함되지 않습니다.
- 


## 확인



```bash

python -m compileall -q bot.py

```



## 라이선스



MIT License. 자세한 내용은 [LICENSE](LICENSE)를 확인하세요.




























