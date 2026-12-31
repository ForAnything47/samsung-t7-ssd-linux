# Linux용 Samsung T7 SSD 관리자

[English](../README.md) · **한국어**

[설치](#설치) · [대시보드](#대시보드) · [CLI](#cli) · [잠금 해제](#잠금-해제와-비밀번호-관리) · [자주 묻는 질문](#자주-묻는-질문)

[![Offline checks](https://github.com/ForAnything47/samsung-t7-ssd-linux/actions/workflows/offline.yml/badge.svg?branch=main)](https://github.com/ForAnything47/samsung-t7-ssd-linux/actions/workflows/offline.yml)
![Linux](https://img.shields.io/badge/platform-Linux-334155)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
[![MIT](https://img.shields.io/badge/license-MIT-16865D)](https://github.com/ForAnything47/samsung-t7-ssd-linux/blob/main/LICENSE)

여러 대의 Samsung T7 중 원하는 SSD를 시리얼 번호로 선택하고 저장 공간과 온도,
수명 소모율을 확인하세요. 잠금 해제와 비밀번호 관리도 가능합니다. 한국어와 영어를
지원하는 비공식 Linux용 데스크톱 앱과 CLI입니다.

![가상 T7 Shield의 저장 공간 사용률 62%, 예상 잔여 수명 96%, 온도 36°C를 표시한 대시보드](images/dashboard-ko.png)

*패키지 설치 후 `t7-gui --preview --lang ko`를 실행하면 SSD 연결이나 관리자 인증 없이 예시 화면을 볼 수 있습니다.*

## 모델별 지원 범위

| 모델 | 목록 및 장치 정보 | SMART 및 잠금 상태 | 잠금 해제 및 비밀번호 관리 |
| --- | --- | --- | --- |
| T7 Shield | 가능 | 2TB 제품 한 대에서 확인 | 같은 제품에서 확인 |
| T7 | 가능 | 실기 미검증, 별도 동의 필요 | 실기 미검증, 별도 동의 필요 |
| T7 Touch | 가능 | 실기 미검증, 별도 동의 필요 | 실기 미검증, 별도 동의 필요. 지문 관리 미지원 |

T7과 T7 Touch에서 장치 작업을 하려면 GUI의 **실기기 검증이 끝나지 않은 모델에서 작업 허용**을
선택해야 합니다. CLI에서는 `diagnostics probe`를 제외한 장치 명령에
`--allow-unverified-model`이 필요합니다. 호환성 검사가 성공해도 비밀번호 작업까지
보장되지는 않습니다. 중요한 자료의 유일한 사본으로 시험하지 마세요.
[검증 범위와 제한](#검증-범위와-제한)도 확인하세요.

## 설치

**Arch 또는 CachyOS 패키지를 이미 설치했다면** 일반 사용자로 `t7-gui`를 실행하거나
터미널에서 `t7 list`로 장치를 확인하세요. 처음이라면 아래에서 배포판을 선택하세요.
패키지 이름은 각 배포판의 공식 목록과 대조했습니다. 실제 SSD 동작은 CachyOS에서만 확인했습니다.

<details>
<summary><strong>Arch Linux / CachyOS</strong> · 로컬 패키지 빌드 및 설치</summary>

일반 사용자로 실행하세요. 설치 단계에서 패키지 관리자가 관리자 인증을 요청합니다.
앱 메뉴 항목과 Bash, Zsh, Fish 자동완성이 함께 설치됩니다.

```bash
sudo pacman -S --needed base-devel git python sg3_utils util-linux udisks2 smartmontools pyside6 polkit
git clone https://github.com/ForAnything47/samsung-t7-ssd-linux.git
cd samsung-t7-ssd-linux
build_dir=$(mktemp -d)
python3 scripts/prepare_arch.py --out "$build_dir" &&
  (cd "$build_dir" && makepkg -i)
```

설치 후 `t7-gui --preview --lang ko`로 미리보기를 실행하세요.
패키지 검사, 업데이트, 삭제 절차는 [패키지 안내](PACKAGING.md)에 있습니다.

</details>

<details>
<summary><strong>Ubuntu 24.04 / Debian 13</strong> · 의존성 설치</summary>

```bash
sudo apt update
sudo apt install git python3 python3-venv sg3-utils util-linux udisks2 smartmontools pkexec polkitd libxcb-cursor0
```

Ubuntu에서 `python3-venv` 또는 `libxcb-cursor0`을 찾지 못하면 **Universe** 저장소가
활성화되어 있는지 확인하세요. 이어서 [소스에서 실행](#소스에서-실행)을 따라 하세요.

</details>

<details>
<summary><strong>Fedora 44</strong> · 의존성 설치</summary>

```bash
sudo dnf install git python3 python3-pip sg3_utils util-linux-core udisks2 smartmontools polkit xcb-util-cursor
```

이어서 [소스에서 실행](#소스에서-실행)을 따라 하세요.

</details>

### 소스에서 실행

Linux와 Python 3.10 이상이 필요합니다. CLI는 Python 표준 라이브러리만 사용합니다.
아래 명령은 SSD에 명령을 보내지 않고 시스템 도구와 연결된 장치 목록을 확인합니다.

```bash
git clone https://github.com/ForAnything47/samsung-t7-ssd-linux.git
cd samsung-t7-ssd-linux
python3 t7.py diagnostics doctor
python3 t7.py list
```

데스크톱 앱을 사용하려면 가상 환경에 PySide6를 설치하세요. 실제 SSD를 사용할 때는
마지막 명령에서 `--preview`를 빼세요.

```bash
python3 -m venv .venv-gui
.venv-gui/bin/python -m pip install -r requirements-gui.txt
.venv-gui/bin/python t7_gui.py --preview --lang ko
```

**GUI는 일반 사용자로 실행하세요.** 관리자 인증 창에는 시스템 비밀번호를, 별도의
SSD 비밀번호 입력 창에는 SSD 비밀번호를 입력합니다. 두 인터페이스 모두 기본적으로
시스템 언어를 따르며 `--lang ko` 또는 `--lang en`으로 바꿀 수 있습니다.

<details>
<summary>시스템 도구 및 배포판별 패키지 정보</summary>

장치 작업에는 `sg_raw`, `findmnt`, `udisksctl`을 사용합니다. SMART 조회에는
smartmontools의 `smartctl`이 필요합니다. CLI에는 Qt가 필요 없으며 GUI 미리보기는
polkit이나 실제 SSD 없이 실행할 수 있습니다.

[Arch Linux](https://archlinux.org/packages/extra/x86_64/sg3_utils/) · [Ubuntu 24.04](https://packages.ubuntu.com/noble/sg3-utils) · [Debian 13](https://packages.debian.org/trixie/sg3-utils) · [Fedora](https://packages.fedoraproject.org/pkgs/sg3_utils/sg3_utils/)

</details>

## 대시보드

T7이 한 대면 자동으로 선택됩니다. 여러 대라면 상단 목록에서 모델과 시리얼 번호를
확인하세요. 재연결하거나 볼륨을 마운트한 뒤에는 **장치 새로고침**을 누르세요.
**설정**에서 테마와 선택한 SSD의 관리자 인증 유지 시간을 변경할 수 있습니다.

- **저장 공간**은 마운트된 볼륨의 사용량을 표시합니다. **장치 정보**에서 시리얼 번호,
  디스크 경로, 용량, USB 연결 속도를 확인할 수 있습니다.
- **S.M.A.R.T. → 조회하기**는 마운트 상태에서도 사용할 수 있습니다. **상세 창 열기**는
  마지막 측정값을 보여 줍니다. 누적 쓰기에는 나중에 삭제한 파일도 포함됩니다.
  예상 잔여 수명은 SSD가 보고한 소모율로 계산한 값이며 고장 시점을 예측할 수 없습니다.
- **작업 기록**에서 현재 세션과 저장된 기록을 확인합니다. **저장된 기록 → 저장된 기록 조회**를
  누르면 선택한 장치의 이전 작업과 SMART 측정값을 볼 수 있습니다.

<details>
<summary>예시 화면 · S.M.A.R.T. 측정값</summary>

![통과 판정과 온도 센서, 미디어 오류가 표시된 SMART 탭](images/smart-ko.png)

</details>

<details>
<summary>예시 화면 · 비밀번호 보호가 켜진 상태</summary>

상단의 **보호 상태 예시**는 미리보기에서만 표시됩니다.

![보호 끄기와 비밀번호 변경이 표시된 보안 탭](images/security-ko.png)

</details>

<details>
<summary>예시 화면 · 작업 기록과 결과 요약</summary>

![현재 세션에서 선택한 SMART 작업의 결과 요약](images/logs-ko.png)

</details>

설정과 관리자 인증, 기록 내보내기는 [GUI 사용법](GUI-USAGE.md)을 참고하세요.

## CLI

일반 사용자로 `t7 list`를 실행하세요. 소스에서 실행할 때는 `t7` 대신
`python3 t7.py`를 사용합니다. 아래는 가상 장치 두 대를 연결한 예시입니다.

<details>
<summary>두 대 중 첫 번째 SSD의 사용량 확인</summary>

```console
$ t7 list
1. PSSD T7 Shield  /dev/demo1  2000 GB  DEMO-3456
2. PSSD T7 Shield  /dev/demo2  1000 GB  DEMO-9012
호스트 목록 조회 완료 · 장치 명령 전송 없음

$ t7 info -d 1
장치: PSSD T7 Shield (/dev/demo1)
일련번호: DEMO-3456
용량 2000.00 GB
USB 10000 Mbps
/dev/demo1p1 exFAT
사용 중 1240.00 GB
남은 공간 760.00 GB
호스트 조회 · 장치 명령 전송 없음
```

</details>

`SERIAL`을 실제 목록에 표시된 전체 시리얼 번호로 바꾸세요. 전체 디스크 경로(`-d /dev/sdb`)나
필터 없이 조회한 최근 목록의 번호(`-d 1`)로도 선택할 수 있습니다. 번호는 5분간 유효하며
재연결 후에는 목록을 새로 조회해야 합니다. 스크립트에서는 전체 시리얼 번호와 `--json`을 권장합니다.

| 작업 | 명령 |
| --- | --- |
| 시스템 도구 점검 | `t7 diagnostics doctor` |
| 용량과 마운트된 볼륨 조회 | `t7 info -s SERIAL` |
| 지원하는 SMART 항목 전체 조회 | `sudo t7 smart -s SERIAL --all --execute` |
| 최근 기록 5건 확인(SSD 재조회 없음) | `sudo t7 logs -s SERIAL --last 5 -v` |

실제 SSD에 명령을 보내려면 작업 이름과 `--execute`를 모두 지정해야 합니다.
장치 명령에서 `--execute`를 생략하면 실행 계획만 표시합니다. `list`, `info`, `logs`,
`diagnostics doctor`는 컴퓨터에 있는 정보만 읽습니다.
추가 옵션과 비밀번호 하위 명령은 [CLI 사용법](CLI-USAGE.md)을 참고하세요.

## 잠금 해제와 비밀번호 관리

중요한 파일을 백업하고 프로그램과 로그는 대상 SSD 외부에 두세요. 잠금 상태 조회,
잠금 해제, 호환성 검사, 비밀번호 관리 전에는 **데이터 파티션을 정상적으로 마운트 해제**하세요.

1. **잠금 해제** — **보안 → 잠금 해제**를 누르고 안내에 따라 SSD 비밀번호를 입력하세요.
   작은 안내용 볼륨이 마운트되어 있다면 **잠금 상태 조회**는 건너뛰세요. 장치 사용 중 오류가 날 수 있습니다.
   잠금 해제 과정에서만 안내용 볼륨인지 확인한 뒤 자동으로 마운트 해제할 수 있습니다.
2. **보호 상태 확인** — 잠금이 풀려 있어도 다시 연결하면 비밀번호가 필요할 수 있습니다.
   잠금을 해제하고 SSD가 사용 중이 아닐 때 **보호 상태 확인**을 누르세요.
3. **비밀번호 관리** — 보호가 꺼져 있으면 **보호 켜기**, 켜져 있으면 **비밀번호 변경**과
   **보호 끄기**가 표시됩니다. 보호를 끄려면 추가 확인이 필요합니다.

터미널에서는 `t7 unlock -s SERIAL --dry-run`으로 계획을 먼저 확인하세요.
아래에서 필요한 작업만 선택하세요.

| 작업 | 명령 |
| --- | --- |
| 잠금 상태 확인 | `sudo t7 status -s SERIAL --execute` |
| 잠금 해제 | `sudo t7 unlock -s SERIAL --execute` |
| 비밀번호 보호 상태 확인 | `sudo t7 status --protection -s SERIAL --execute` |
| 비밀번호 관리 메뉴 | `sudo t7 password -s SERIAL --execute` |

잠금을 해제한 뒤에는 파티션 경로를 다시 확인하고 데이터 볼륨을 마운트해 중요한 파일이
열리는지 확인하세요. 분리하기 전에는 마운트를 해제하세요. SSD가 이미 받은 요청은
Ctrl+C로 취소할 수 없습니다. 결과가 불분명하면 재시도 전에 [작업 기록](OPERATION-LOGS.md)과
현재 상태를 확인하세요.

## 자주 묻는 질문

<details>
<summary>예시 장치만 보이거나 실제 SSD가 목록에 없어요.</summary>

`--preview`와 `--demo` 없이 다시 실행하세요. 일반 사용자로 `t7 list`를 실행해 보세요.
`lsblk`에 장치가 보이면 **장치 새로고침**을 누르고 모델과 시리얼 번호를 확인하세요.
여러 대를 연결했다면 사용할 장치를 직접 선택하세요.

</details>

<details>
<summary>SMART 값이 비어 있거나 조회가 안 돼요.</summary>

탭을 여는 것만으로는 조회가 시작되지 않습니다. **S.M.A.R.T. → 조회하기**를 누르고
`t7 diagnostics doctor`에서 `smartctl`을 찾았는지 확인하세요. 일부 USB 브리지는 NVMe
건강 정보를 전달하지 않습니다. 대시는 읽을 수 없는 값입니다. 조회가 완료돼도 건강
판정은 실패일 수 있으므로 결과를 따로 확인하세요.

</details>

<details>
<summary>장치가 사용 중이거나 목록 번호가 만료됐다고 나와요.</summary>

장치가 사용 중이면 파일 전송을 마치고 데이터 볼륨을 정상적으로 마운트 해제하세요.
잠긴 SSD의 안내용 볼륨만 보이면 [잠금 해제 절차](#잠금-해제와-비밀번호-관리)를 따르세요.
`stale_device_list` 오류가 표시되면 `t7 list`로 다시 조회하고 시리얼 번호를 확인한 뒤 새 번호를 사용하세요.

</details>

<details>
<summary>비밀번호를 두 번 묻는 이유가 뭔가요?</summary>

데스크톱 인증 창은 Linux에서 관리자 권한을 얻기 위해 열립니다. SSD 비밀번호 창은
잠금을 풀거나 보호 설정을 변경할 때 열립니다. 관리자 인증 창이 나타나지 않으면
polkit과 데스크톱 인증 에이전트가 실행 중인지 확인하세요.

</details>

## 검증 범위와 제한

CachyOS에서 T7 Shield 2TB 한 대로 CLI와 설치된 GUI의 잠금 해제, 비밀번호 설정·변경·제거를
확인했습니다. 재연결 후 잠금과 파일 읽기도 확인했습니다. 전체 디스크 무결성 비교, 전원 차단,
실제 통신 장애 복구는 검증하지 않았습니다. [검증 기록](VALIDATION.md)에 자세한 내용이 있습니다.

비밀번호는 공백을 제외한 인쇄 가능한 ASCII 문자 4~16자를 지원합니다. 비밀번호 복구,
보안 우회, 공장 초기화, 지문 관리, 즉시 다시 잠그기는 지원하지 않습니다.

## 기록과 문제 보고

실제 장치 작업을 시작하면 `--save-results`와 관계없이 관리자 소유의 JSON 로그가
남습니다. 패키지 설치 시 `/var/opt/samsung-t7-ssd-linux/state/`, 소스 실행 시 저장소의
`state/`에 보관합니다. 비밀번호와 원시 인증 패킷은 로그에 저장하지 않습니다.

문제를 보고할 때는 모델과 용량, Linux 버전, USB 연결 방식과 드라이버, 실행한 명령,
오류 코드와 발생 단계, 마지막으로 확인한 상태를 알려주세요. **시리얼 번호와 로컬 경로를
가리고** 비밀번호, 인증 정보, 원시 패킷, 파일 목록, 로그 폴더 전체는 공유하지 마세요.

[검증 기록](VALIDATION.md) · [개발 및 테스트](../README.md#development) · [변경 이력](../CHANGELOG.md) · [MIT 라이선스](https://github.com/ForAnything47/samsung-t7-ssd-linux/blob/main/LICENSE)
