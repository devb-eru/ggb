# GGB 보안 점검

비밀값이 노출됐다면 먼저 키나 웹훅을 폐기하고 다시 발급한다. 커밋에서 지워도 이전 기록에 남을 수 있다. 저장소 관리자에게 비공개로 알리고 공개 이슈·PR·Discord에는 비밀값, 재현 절차, 검사 보고서를 올리지 않는다. 비공개 연락처를 모르면 관리자에게 연락 방법만 문의한다.

## CI 판정

[Security checks](.github/workflows/security.yml)는 공개 저장소의 표준 Ubuntu 러너에서 실행한다. PR을 열거나 갱신하면 대상 브랜치의 기준 커밋과 GitHub가 만든 병합 결과를 비교한다. `develop`·`main`에 푸시하면 푸시 직전과 직후 커밋을 비교한다. 보안 검사는 저장소 읽기 권한만 쓰며 API 키나 Discord 웹훅을 받지 않는다.

| 결과 | 의미와 조치 |
| --- | --- |
| `blocked` | 이번 변경에서 새로 확인한 위반이다. 한 건이라도 있으면 종료 코드 1로 실패한다. |
| `review` | 새로 발견했지만 맥락을 살펴야 한다. 담당자가 입력 출처와 권한이 필요한 이유를 확인한다. |
| `existing` | 변경 전부터 같은 파일에 있던 문제다. 줄을 옮기거나 Git이 파일명 변경으로 인식한 경우도 포함한다. |
| `skipped` | 변경된 파일 중 검사에서 빠진 바이너리, Git LFS 포인터, 심볼릭 링크, 서브모듈 수다. |
| `unreadable_base` | 이전 워크플로를 해석하지 못해 새 버전만 검사한 파일 수다. |

`review`와 `existing`만 있으면 통과한다. 비교할 커밋이 없거나 현재 워크플로를 읽지 못하는 등 검사 자체가 끝나지 않으면 비교 도구가 종료 코드 2를 반환한다. 브랜치 보호와 병합 규칙은 바꾸지 않는다.

## 점검 범위

- [Gitleaks](https://github.com/gitleaks/gitleaks)는 변경한 텍스트에서 비밀값을 찾는다. GitHub 토큰, OpenAI API 키, Discord 인증 정보와 웹훅, 개인 키는 형식이 일치하면 실패로 판정한다. 다른 후보는 검토 대상으로 남긴다.
- [zizmor](https://docs.zizmor.sh/usage/)는 `.github/workflows/`의 YAML을 오프라인으로 검사한다. 워크플로나 개별 작업에 `write-all` 권한을 부여하거나 심각도와 신뢰도가 모두 높은 템플릿 주입이 있으면 실패로 판정한다. 외부 Action의 커밋 고정 여부는 기존 문서 검사에서 확인한다.
- `game/`과 `scripts/`에서 GDScript가 `user://` 파일의 바이트를 직접 객체로 복원하거나 파일을 열자마자 객체 읽기를 허용하면 실패로 판정한다. PowerShell에서 웹 요청의 인증서 검사를 끄거나 내려받은 응답을 바로 명령으로 실행해도 실패한다.

두 커밋 사이에 추가했다가 지운 값, 변수나 동적 호출을 거친 데이터 흐름, 실제 배포 환경의 권한은 이 비교만으로 확인할 수 없다. 담당자는 저장 파일의 출처, 배포 산출물에 들어가는 파일, PR의 접근 권한을 따로 검토한다.

## 로컬에서 확인하고 다시 검사하기

Windows x64 또는 Linux x64에서 Python 3.11 이상과 PowerShell 7을 사용한다. 검토한 브랜치의 저장소 루트에서 실행한다. 설치 스크립트는 두 도구의 SHA-256을 확인하고 `outputs/security-tools/`에 실행 파일만 둔다.

```sh
python scripts/security/install_tools.py
python -m unittest discover -s scripts/security
python scripts/security/check.py origin/develop HEAD --details
```

마지막 명령은 두 커밋을 비교한다. CI를 재현할 때는 첫 번째 인수에 해당 실행의 기준 커밋 SHA를 넣는다. 두 번째 인수에는 PR이면 병합 결과의 SHA를, 푸시라면 푸시 직후 커밋의 SHA를 넣는다. 신뢰할 수 없는 PR의 코드를 실행하지 않는다. 로컬에서 `--details`를 붙이면 규칙명과 파일 위치를 볼 수 있다. CI에는 건수만 표시한다.

발견한 문제의 근거를 확인하고 실제 비밀값이 없는 회귀 테스트를 추가한다. 수정 내용을 커밋한 뒤 같은 기준 커밋으로 다시 검사한다. 오탐이면 정상 사례를 테스트에 넣고 규칙을 좁힌다.

## Codex Security 선택 검토

[공식 CLI](https://github.com/openai/codex-security/blob/main/docs/project-configuration.md)를 설치했다면 아래 명령으로 [로컬 설정](codex-security.yaml)을 오프라인에서 확인한다. 기본 대상은 아직 커밋하지 않은 변경이다.

```sh
codex-security scan . -c codex-security.yaml --dry-run --json
```

설정은 ChatGPT 로그인을 사용한다. 현재 계정에 포함된 사용량으로 추가 과금 없이 실행할 수 있는지 확인한다. 이 조건을 충족할 때만 `--dry-run`을 빼고 검토한다. 비용이 불확실하면 미리보기에서 멈춘다. 실제 검토에는 모델 사용량이 들며 제외 경로의 파일도 문맥으로 읽을 수 있다. 보고서는 저장소 밖에 보관한다. CI에서는 Codex Security를 실행하지 않는다.
