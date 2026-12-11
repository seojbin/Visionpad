# HCI PBL — Windows / 휴대폰 USB 카메라 실행 안내

이 패키지는 기존 Visionpad 게임과 hand-input-backend를 Windows에서 함께 실행하도록 수정한 전체본입니다. 기본 입력은 **Android 휴대폰 USB 카메라**입니다. 기존 게임 콘텐츠, 마커 좌표, 스와이프·주먹 판정 규칙은 유지합니다.

## 1. 바뀐 연결 구조

기존 Ubuntu: 휴대폰 → USB/ADB → scrcpy → v4l2loopback `/dev/video10` → 손 추적.

Windows: 휴대폰 → USB/ADB → scrcpy의 `HCI-PhoneCam` 창 → OBS Virtual Camera → OpenCV DirectShow → 손 추적 → Visionpad 중계.

scrcpy의 `--v4l2-sink`는 Linux 전용이라 Windows에서 그대로 사용할 수 없습니다. **scrcpy만 켜서는 Windows 카메라 목록에 나타나지 않습니다.** OBS의 가상 카메라를 시작해야 합니다. Windows용 실행 경로는 sudo, modprobe, `/dev/video10`을 사용하지 않습니다.

## 2. 처음 한 번 준비

1. 압축을 완전히 풀어 둡니다. 예: `C:\HCI_PBL`. ZIP 안에서 배치를 직접 실행하지 마세요. 기존 Ubuntu `.venv`는 옮겨 사용하지 않습니다.
2. **Python 3.12 또는 3.11, 64비트**를 설치합니다. 설치 시 Python launcher와 PATH 옵션을 활성화합니다. 이 패키지의 설치 배치는 두 버전 중 3.12를 우선 선택합니다.
3. **Windows용 scrcpy**를 공식 배포 페이지에서 받습니다. ZIP의 모든 내용(ADB, DLL, server 포함)을 `HCI PBL\tools\scrcpy\`에 풀어 `tools\scrcpy\scrcpy.exe`가 존재하게 합니다. 이미 PATH에 설치한 scrcpy도 사용 가능합니다. 다른 위치라면 `launcher\phone.toml`의 `scrcpy_path`를 수정합니다. 어디에도 없으면 `START_WINDOWS.bat`가 공식 배포본을 `tools\`에 내려받습니다(SHA-256 확인).
4. **OBS Studio**를 Windows에 설치합니다. 가상 카메라 구성 요소를 포함한 일반 설치를 사용합니다. 도구 실행 파일 자체는 이 패키지에 재배포하지 않았습니다.
5. 루트의 **`START_WINDOWS.bat`**를 실행합니다. 처음 실행이면 손 추적과 게임의 가상환경을 각각 만들고 라이브러리·음성 모델을 준비합니다. 인터넷 연결이 필요합니다. 손 모델은 첨부본에 포함되어 있고, 없을 때 공식 모델을 내려받습니다. 게임 설치 완료까지 기다립니다. 설치가 끝나면 이어서 손 추적과 게임을 실행합니다.

다운로드:

- Python: https://www.python.org/downloads/windows/
- scrcpy 공식 Windows 설치 안내: https://github.com/Genymobile/scrcpy/blob/master/doc/windows.md
- OBS Studio: https://obsproject.com/download

scrcpy는 터미널에서 `winget install --exact Genymobile.scrcpy`로 설치해도 됩니다. 이 경우 설치가 끝나면 터미널을 닫고 실행 배치를 다시 여세요. PATH가 갱신되지 않으면 위의 `tools\scrcpy` 방식으로 사용하세요.

게임은 이미 설치되어 있고 카메라만 준비하려면 명령 프롬프트에서 `python launcher\setup.py --camera-only`를 실행할 수 있습니다.

## 3. 휴대폰 USB 연결

1. **Android 12 이상** 휴대폰에서 개발자 옵션 → USB 디버깅을 켭니다. scrcpy 카메라 캡처 요구 조건입니다.
2. 데이터 전송 가능한 USB 케이블로 연결합니다. 휴대폰 잠금을 풀고 PC의 USB 디버깅 허용 대화상자를 승인합니다. 연결되지 않으면 USB 모드를 파일 전송으로 바꾸고 제조사 USB 드라이버를 확인합니다.
3. **`START_WINDOWS.bat`**를 실행합니다. 안드로이드 휴대폰이 인식되면 scrcpy를 실행하고, 기본 후면 카메라가 `HCI-PhoneCam`이라는 창에 표시됩니다. 일반 설치 경로에서 OBS를 찾으면 OBS도 엽니다. 안 열리면 직접 OBS를 실행합니다.
4. 휴대폰을 패드 위에 고정하고, 네 마커와 손이 모두 보이는지 확인합니다. `HCI-PhoneCam` 창은 최소화하지 마세요.

기존 Ubuntu 스크립트는 휴대폰의 `camera-id=2`를 사용했습니다. 번호는 휴대폰마다 달라 이 버전은 기본 후면 카메라를 선택합니다. 기존 렌즈를 사용하려면 명령 프롬프트에서 `python launcher\phone_usb.py --list-cameras`로 목록을 확인하고 `launcher\phone.toml`에서 `camera_id = '2'`로 지정합니다.

`phone.toml`의 설정:

| 항목 | 기본값 / 의미 |
|---|---|
| `scrcpy_path` | 빈 문자열: `tools\scrcpy` 또는 PATH에서 검색 |
| `serial` | 빈 문자열: 연결된 USB 휴대폰이 한 대일 때 자동 선택 |
| `camera_id` | 빈 문자열: 첫 후면 카메라. 특정 렌즈면 목록의 ID 입력 |
| `size` | `1280x720`. 휴대폰이 지원하지 않으면 지원 해상도로 변경 |
| `fps` | `30` |

Windows 경로는 `scrcpy_path = 'C:\Tools\scrcpy\scrcpy.exe'`처럼 **작은따옴표**로 작성하세요. 휴대폰의 카메라 ID와 OpenCV의 카메라 index는 다른 번호입니다.

## 4. OBS에서 최초 한 번 설정 — 필수

1. 새 장면 `HCI_Phone`을 만듭니다.
2. 소스의 **+ → 윈도우 캡처(Window Capture)**를 추가합니다. 이름은 `PhoneVideo`로 지정합니다.
3. 캡처할 창에서 **`HCI-PhoneCam` / scrcpy.exe**를 선택합니다. 커서 캡처는 끄고, 가능하면 클라이언트 영역만 캡처합니다. 검은 화면이면 캡처 방식을 Windows Graphics Capture 또는 BitBlt로 변경해 확인합니다.
4. 휴대폰 영상이 실제로 갱신되는지 손을 움직여 확인합니다. 필요하면 소스 우클릭 → 변환 → 화면에 맞추기를 사용합니다. 영상에 필터나 좌우 반전을 적용하지 마세요.
5. 설정 → 비디오에서 기본·출력 해상도를 `1280×720`, FPS를 `30`으로 맞춥니다. 원본이 세로 영상이면 검은 여백을 줄이고 네 마커가 잘리지 않게 배치합니다.
6. 가상 카메라 옆 설정 버튼에서 출력 대상을 **Source(소스) → PhoneVideo**로 선택하는 것을 권장합니다. 이 설정은 다른 OBS 장면으로 바꿨을 때 게임에 다른 영상이 전달되는 것을 방지합니다. Source를 사용하지 않으면 Scene → HCI_Phone을 선택합니다.
7. **가상 카메라 시작(Start Virtual Camera)**을 누릅니다. 방송 시작이나 녹화 시작은 필요하지 않습니다.

OBS 설정은 OBS가 보관하므로 다음에는 scrcpy 창을 띄우고 가상 카메라를 시작하면 됩니다. 기존 OBS 장면·프로필은 실행 도구가 덮어쓰지 않습니다.

## 5. 카메라 선택 — 첫 실행 / 장치 변경 시

`START_WINDOWS.bat`는 안드로이드 휴대폰이 연결되어 있으면 이름이 **OBS Virtual Camera**인 카메라를 자동으로 고릅니다. 다른 카메라를 쓰려면 실행 중에 카메라 목록에서 고릅니다. 서버를 끄고 다시 켤 필요가 없습니다.

1. `START_WINDOWS.bat`가 실행 중인 상태에서 다음 중 한 곳의 카메라 목록을 엽니다. OBS와 scrcpy는 계속 켜 둡니다.
   - 게임 http://127.0.0.1:8003: **Physical pad and hand tracking → Tracking camera**
   - 손 추적 화면 http://127.0.0.1:8766: **카메라**
2. 목록에서 카메라를 고릅니다. index 대신 Windows 카메라 이름(예: `OBS Virtual Camera`)이 표시되고, 고르면 실행 중인 카메라가 바로 바뀝니다. 카메라를 새로 연결했다면 **Refresh camera list** / **목록 새로고침**을 누릅니다.
3. 손 추적 화면에서 **휴대폰 영상이 맞는지, 손 움직임이 반영되는지, 네 마커가 보이는지** 확인합니다. 다른 카메라·OBS 기본 로고라면 목록에서 다른 항목을 고릅니다.
4. 고른 카메라의 이름과 연결 방식(DirectShow)은 `hand-input-backend\camera_choice.json`에 저장되어 다음 실행에도 사용합니다. 이 파일은 PC마다 따로 두며 저장소에 올리지 않습니다. `config.windows.toml`과 `config.linux.toml`은 바뀌지 않습니다.

번호가 아니라 이름으로 저장하므로 USB 포트를 바꾸거나 장치 구성이 바뀌어도 다시 고를 필요가 없습니다. 휴대폰이 연결되어 있는데 저장한 카메라가 그 휴대폰의 카메라(안드로이드: OBS Virtual Camera)가 아니면 휴대폰을 열고 `Phone connected: ignoring saved camera "…"`를 출력합니다. 저장한 카메라가 연결되어 있지 않으면 자동 선택(안드로이드: OBS Virtual Camera, 아이폰: iVCam, 그 외: 웹캠)으로 실행하고 그 사실을 창에 출력합니다. 자동 선택으로 돌아가려면 목록에서 **Reset to automatic** / **자동 선택으로 되돌리기**를 고릅니다. 지금 쓰는 카메라는 다음 실행까지 그대로입니다.

## 6. 게임과 손 추적 실행

**`START_WINDOWS.bat`**를 실행하면 손 추적 서버와 게임이 한 창에서 함께 실행됩니다.

| 용도 | 주소 |
|---|---|
| 카메라·마커 보정 화면 | http://127.0.0.1:8766 |
| Visionpad 게임 | http://127.0.0.1:8003 |
| 게임의 손 추적 WebSocket | ws://127.0.0.1:8765 |

카메라는 자동으로 시작합니다. 카메라 화면에서 네 ArUco 마커가 보정된 뒤 **배열 영역 설정**으로 활성 도트 배열의 네 모서리를 지정합니다. 이전에 저장한 보정 파일이 있더라도 설치 위치가 바뀌었다면 영상을 확인하세요.

게임의 손 추적 설정에서 주소를 `ws://127.0.0.1:8765`로 두고 **Connect hand tracking**을 누릅니다. 닷패드 USB/Bluetooth 연결은 기존 게임의 연결 버튼을 사용합니다. 연결 중계 서버가 실행된 것과 브라우저에서 연결 버튼을 누른 것은 별개입니다.

기존 Visionpad 내장 `engine\tracking\tracking_server.bat`를 동시에 실행하지 마세요. 이 패키지의 중계 서버가 8765 포트를 사용합니다.

카메라만 실행하려면 `hand-input-backend`에서 `.venv\Scripts\python windows_runner.py --config config.windows.toml`을 실행합니다. 새 Windows 실행은 `config.windows.toml`을 읽습니다. 원래의 `python -m hand_input --config config.toml` 독립 실행 API도 유지했습니다.

## 7. 매번 사용할 때의 순서

1. 휴대폰 USB 연결 → `START_WINDOWS.bat`(scrcpy `HCI-PhoneCam` 창이 열림).
2. OBS의 PhoneVideo 영상 확인 → **가상 카메라 시작**.
3. 마커 보정 확인 → 게임에서 손 추적 연결.
4. 끝나면 `START_WINDOWS.bat` 창에서 Ctrl+C(손 추적·게임·scrcpy가 함께 종료) → OBS 가상 카메라 중지.

카메라 목록에서 고른 카메라는 이름으로 저장되므로 매번 다시 고를 필요가 없습니다.

## 8. 문제 해결

| 증상 | 확인할 내용 |
|---|---|
| `unauthorized` / 휴대폰이 없음 | USB 디버깅·잠금 해제·허용 대화상자·데이터 케이블·제조사 드라이버 확인 |
| scrcpy 창이 바로 닫힘 | 창에 남은 오류 확인. Android 12+, 렌즈 ID와 해상도 지원 여부 확인 |
| scrcpy 영상은 보이지만 카메라 목록에 없음 | OBS **가상 카메라 시작** 여부 확인. scrcpy 자체는 Windows 웹캠 장치가 아님 |
| OBS 로고 / 검은 화면 | OBS 출력 소스 PhoneVideo와 캡처 창 확인. scrcpy 최소화 해제. Window Capture 방식 변경 |
| `Cannot open` / `Camera ... failed` | 다른 화상회의·카메라 앱 종료. Windows 설정 → 개인정보 및 보안 → 카메라 → 데스크톱 앱의 카메라 액세스 허용. 카메라 목록에서 다시 선택 |
| `Address already in use` | 기존 손 추적 창 / 이전 8765 추적 서버 종료. 실행 도구는 기존 프로세스를 임의로 종료하지 않음 |
| 카메라 시작 후 `stopping`에 머묾 | 드라이버 read가 멈춘 상태일 수 있음. 해당 손 추적 서버 창을 닫고 USB·OBS 영상 복구 후 다시 실행 |
| USB를 뺐는데 마지막 영상이 남음 | OBS가 마지막 프레임을 계속 출력할 수 있음. 손 추적 화면에서 **중지** 후 USB·scrcpy 복구, 실제 움직임 확인 후 **카메라 시작**. 자동 재시도는 정지 영상 판별을 보장하지 않음 |
| 카메라 영상은 정상인데 좌표가 없음 | 네 마커 ID 0·1·2·3, 배치·방향, 오른손 선택, 배열 영역 보정 확인 |
| `.venv` 관련 오류 | Ubuntu 가상환경을 옮겼다면 이름을 바꾸어 보관하고 Windows 설치 재실행 |
| 모델 / 게임 음성 다운로드 실패 | 설치 창의 네트워크 오류 확인 후 `START_WINDOWS.bat` 재실행. 완료된 다운로드는 재사용 |

카메라 작업이 오류로 종료되면 서버가 재시도합니다. 사용자가 누른 **중지**는 유지합니다. 카메라 서버·중계·재시도 작업은 하나의 프로세스에 들어 있어 서버를 닫을 때 함께 종료됩니다. USB 연결 복구는 scrcpy·OBS 영상이 실제로 돌아오는지 확인해야 합니다.

## 9. 검증 범위

검증 결과는 `WINDOWS_VALIDATION.txt`에 기록했습니다. 자동 테스트는 Linux 검증 환경에서 Windows 백엔드 선택을 모의하고, 기존 좌표·제스처·API 테스트 및 실제 첨부 모델 추론을 실행했습니다. **Windows 실물 PC, 휴대폰 USB, OBS 가상 카메라, 실제 닷패드를 연결한 종단간 검증은 이 환경에서 수행하지 못했습니다.** 실제 장치 영상은 손 추적 화면(http://127.0.0.1:8766)에서 직접 확인하세요.

OBS를 거치므로 Ubuntu의 직접 v4l2 연결과 지연이 같다고 보장하지 않습니다. 실험에서는 장치·해상도·FPS를 고정하고 실제 반응 지연을 측정하세요.

## 공식 참고

- scrcpy 카메라 캡처 / Android 요구 조건: https://github.com/Genymobile/scrcpy/blob/master/doc/camera.md
- Linux 전용 V4L2: https://github.com/Genymobile/scrcpy/blob/master/doc/v4l2.md
- OBS 가상 카메라 / Source·Scene 출력: https://obsproject.com/kb/virtual-camera-guide
- OpenCV 카메라 백엔드: https://docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html
