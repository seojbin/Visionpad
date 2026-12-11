"""Launch an iPhone-compatible Windows camera client; never use Android ADB."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_URL = "https://www.e2esoft.com/ivcam/"
USB_HELP_URL = "https://www.e2esoft.com/ivcam-connect-via-usb/"


def find_client(explicit=""):
    if explicit:
        path = Path(os.path.expandvars(explicit)).expanduser()
        if not path.is_absolute():
            path = ROOT / path
        if path.is_dir():
            path /= "iVCam.exe"
        if not path.is_file():
            raise RuntimeError(f"iVCam 실행 파일을 찾지 못했습니다: {path}")
        return path.resolve()
    candidates = []
    located = shutil.which("iVCam.exe")
    if located:
        candidates.append(Path(located))
    for variable in (
        "ProgramW6432",
        "ProgramFiles",
        "ProgramFiles(x86)",
        "LOCALAPPDATA",
    ):
        value = os.environ.get(variable)
        if value:
            for tail in (
                "e2eSoft/iVCam/iVCam.exe",
                "iVCam/iVCam.exe",
                "Programs/e2eSoft/iVCam/iVCam.exe",
            ):
                candidates.append(Path(value) / tail)
    for path in candidates:
        if path.is_file():
            return path.resolve()
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-path", default="", help="Custom path to iVCam.exe")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    print("아이폰 USB 카메라 연결 — scrcpy / ADB / USB 디버깅을 사용하지 않습니다.")
    print("1. 아이폰에 iVCam 앱, PC에 iVCam Windows 클라이언트를 설치하세요.")
    print("2. USB로 연결하고 아이폰 잠금을 푼 뒤 '이 컴퓨터를 신뢰'를 허용하세요.")
    print("3. PC와 아이폰에서 iVCam을 실행하고 PC 창에서 움직이는 영상을 확인하세요.")
    print(
        "   USB 연결이 안 되면 IPHONE_USB_GUIDE_KO.md의 Apple 드라이버 안내를 확인하세요."
    )
    client = find_client(args.client_path)
    if client is None:
        print(
            f"\niVCam PC 클라이언트를 찾지 못했습니다. 공식 설치 안내: {DOWNLOAD_URL}"
        )
        print("설치 후 START_WINDOWS.bat를 다시 실행하세요. 다른 위치에 이미 설치했다면:")
        print('python launcher\\phone_iphone.py --client-path "D:\\Apps\\iVCam\\iVCam.exe"')
        if not args.no_browser:
            webbrowser.open(DOWNLOAD_URL)
        return 2
    print(f"\niVCam 실행: {client}", flush=True)
    subprocess.Popen([str(client)], cwd=client.parent)
    print(
        "\n클라이언트 실행만 요청했습니다. 아이폰 연결이나 영상 수신 성공을 뜻하지 않습니다."
    )
    print("PC iVCam 창에서 실제 영상이 보이면 START_WINDOWS.bat를 실행하세요.")
    print("아이폰이 연결되어 있으면 iVCam 카메라를 자동으로 고릅니다. 다른 영상이 나오면")
    print("게임(Tracking camera)이나 손 추적 화면 http://127.0.0.1:8766 (카메라) 목록에서 iVCam을 고르세요.")
    print("이번 연결에는 OBS 가상 카메라를 켜지 않아도 됩니다.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        print(f"아이폰 카메라 준비 실패: {error}", file=sys.stderr)
        raise SystemExit(1)
