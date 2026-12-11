# 실행 안내 (Windows / Linux)

실행 파일은 하나입니다. Windows는 `START_WINDOWS.bat`, Linux는 `START_LINUX.sh`. 둘 다 `launcher/start.py`를 실행하며 64비트 Python 3.12 또는 3.11이 필요합니다.

1. 처음 실행이면 손 추적과 게임의 Python 환경을 설치합니다(인터넷 필요).
2. 연결된 카메라에 따라 준비합니다.
   - **안드로이드 폰**(USB 디버깅 허용, `adb devices`에 표시): scrcpy를 실행합니다. scrcpy가 없으면 공식 배포본을 `tools/`에 자동으로 내려받습니다(SHA-256 확인). 폰 설정은 `launcher/phone.toml`.
     - Windows: OBS에서 `HCI-PhoneCam` 창을 캡처하고 **가상 카메라 시작**을 누르세요.
     - Linux: v4l2loopback `/dev/video10`으로 바로 들어갑니다. 장치가 없으면 sudo 비밀번호를 물어봅니다(`v4l2loopback-dkms` 필요).
   - **아이폰**: Windows는 iVCam PC 클라이언트를 실행합니다(자세한 내용은 `IPHONE_USB_GUIDE_KO.md`). Linux는 iVCam이 없어 웹캠을 사용합니다.
   - **둘 다 없음**: 웹캠을 사용합니다.
3. 손 추적 서버와 게임을 같은 창에서 실행합니다. 로그 앞에 `[tracking]`, `[game]`, `[phone]`이 붙습니다.
   - 카메라: http://127.0.0.1:8766
   - 게임: http://127.0.0.1:8003 (손 추적은 카메라가 정상 동작하면 자동으로 한 번 연결)
   - 게임의 손 추적 주소: ws://127.0.0.1:8765

**끄기**: 이 창에서 Ctrl+C를 누르거나 창을 닫으면 손 추적, 게임, scrcpy가 모두 꺼집니다. 손 추적이나 게임 중 하나가 멈춰도 전부 꺼집니다. OBS와 iVCam은 별도 앱이라 그대로 남습니다.

손 추적이 여는 카메라는 연결된 장치를 따릅니다. Windows는 안드로이드면 **OBS Virtual Camera**, 아이폰이면 **iVCam**, 그 외에는 두 가상 카메라가 아닌 첫 카메라(웹캠)를 이름으로 찾아 DirectShow 번호로 엽니다. 시작할 때 카메라 목록과 고른 번호를 출력합니다. Linux는 안드로이드면 `/dev/video10`(scrcpy 출력), 그 외에는 `config.linux.toml`의 `index = 0`(영상이 나오는 첫 카메라)을 엽니다. 찾지 못하면 설정 파일의 0번을 씁니다. 폰 영상이 늦게 나와도 3초마다 다시 시도합니다.

게임(**Tracking camera**)이나 손 추적 화면(**카메라**)의 카메라 목록에서 카메라를 고르면 바로 바뀌고, 이름으로 `hand-input-backend/camera_choice.json`에 저장되어 다음 실행에서 위의 자동 선택보다 먼저 쓰입니다. 단, 휴대폰이 연결되어 있고 저장한 카메라가 그 휴대폰의 카메라가 아니면 휴대폰을 열고 `Phone connected: ignoring saved camera "…"`를 출력합니다. 저장한 카메라가 연결되어 있지 않으면 자동 선택으로 실행하고 그 사실을 출력합니다. 런처 없이 손 추적 서버만 실행해도(`windows_runner.py`, `python -m hand_input`) 저장한 카메라를 먼저 열고, 없으면 설정 파일의 카메라를 씁니다. 목록의 **Reset to automatic** / **자동 선택으로 되돌리기**로 저장을 지웁니다.

이전 안드로이드 안내는 `WINDOWS_ANDROID_REFERENCE_KO.md`에 보관했습니다. 예전의 `0_`~`3_` 번호 bat 파일과 `windows/` 폴더는 `START_WINDOWS.bat`, `START_LINUX.sh`, `launcher/`로 바뀌었습니다.
