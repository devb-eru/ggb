# 실행 환경, 상태, 저장과 검증

## 게임 진입과 세션 연결

| 작업 | 확인할 요소 |
| --- | --- |
| 프로젝트 실행 | [project.godot](../../game/project.godot)의 `run/main_scene`이 [main.tscn](../../game/scenes/main/main.tscn)을 가리킨다. 루트 `GGBMain`에 [bootstrap.gd](../../game/scripts/systems/bootstrap.gd)가 붙고, `InputRouter`, `InteractionRouter`, `StartScreen`이 자식으로 놓인다. `[autoload]`의 공통 실행 구성은 `GameState`, `SaveManager`, `EventManager`다. |
| 초기 화면과 서비스 | `GGBMain._ready()`가 `NotebookScreen`, `GameAudio`, `SavePresentation`을 추가한다. `StartScreen.audio_settings_changed`를 `_apply_audio_settings()`에 연결하고 `GameAudio.request_cue()`에 `BGM_TITLE`을 보낸다. [화면과 입력](interface.md), [오디오 코드](../../game/scripts/systems/game_audio.gd) |
| 새 게임 | `StartScreen.new_game_requested` → `_on_new_game_requested()` → `StateWriter.install_snapshot()` → `SaveManager.save_snapshot(..., "SAVE_NEW_GAME", ...)` → `_launch_prologue(..., "P1_ENTRY")`. 저장 실패 시 이전 snapshot으로 롤백하고 `show_save_error()`로 표시한다. |
| 이어하기와 전환 | `StartScreen.load_game_requested` → `_on_load_game_requested()` → `LoadCoordinator.load_and_install()` → `_launch_prologue()`. 진행 상태에 따라 [prologue.tscn](../../game/scenes/prologue/prologue.tscn)을 생성하거나 `_launch_campaign()`에서 컨트롤러를 선택한다. `configure_session()`에 슬롯과 재개 지점을 넘긴다. 세션의 `campaign_requested`는 지연 연결과 발신자 검사로 전환을 요청하고, `return_to_title_requested`는 저장 표시 세션과 오디오를 정리한다. |
| 개발 시점과 미리보기 | 디버그에서 F10을 열거나 `--dev-jump=C4`를 사용한다. [DeveloperCheckpoints](../../game/scripts/systems/developer_checkpoints.gd), [시점 데이터](../../game/data/development/checkpoints.json), `--developer-checkpoint-smoke`의 [검사 코드](../../game/scripts/tests/developer_checkpoint_smoke.gd)를 함께 확인한다. 디버그 대화 효과 미리보기와 제품 실행에서의 배포 경계는 [개발자 시점 이동](../developer_checkpoints.md)에 있다. |

Godot 에디터, Git과 Git LFS, import, 로컬 빌드 폴더의 기준은 [개발 환경](../dev_environment.md)과 [Godot 작성 규칙](../godot_conventions.md)을 따른다. `project.godot`에서 뷰포트 1920×1080, 창 크기 기본값 1280×720, `canvas_items`/`expand`, `gl_compatibility`, 입력 액션을 확인한다. 게임 화면의 실시간 옵션은 [화면과 입력](interface.md)에서 찾는다.

## 상태 읽기와 쓰기

| 작업 | 확인할 요소 |
| --- | --- |
| 현재 상태 읽기 | [GameState](../../game/scripts/autoload/game_state.gd)의 `get_value()` 또는 `get_snapshot()`을 사용한다. `_make_default_state()`, [state_path_registry.json](../../game/data/states/state_path_registry.json), [데이터 계약](../data_contract.md)에서 경로·유형·초기값·소유자를 확인한다. |
| 상태 쓰기 | [StateWriter](../../game/scripts/systems/state_writer.gd)의 `commit_atomic(requests, expected_revision, transaction_id)`로 선언된 경로에 쓴다. 전체 상태 설치에는 `install_snapshot()`을 쓴다. [StateSnapshotValidator](../../game/scripts/systems/state_snapshot_validator.gd)에서 정규화와 검증을 확인한다. 반영 및 저장 실패 복구 시 `GameState.state_committed`와 `state_rolled_back`의 발행 조건을 확인한다. |
| 리셋 이후 보존 | `meta_progress`는 슬롯에 유지되는 진행, `loop_state`는 회차 중 상태, `fracture_state`는 파열과 세계 단계, `reset_state`는 재개 가능한 리셋 진행, `ending_run`은 현재 결말의 진행을 담는다. 상태 추가 시 초기값, 저장·불러오기, 정상·파열 리셋에서의 보존 여부를 함께 확인한다. [상태와 리셋 계약](../data_contract.md) |
| 기반 사건 연결 | `InteractionRouter.request_interaction()`은 같은 프레임 중복과 진행 중 입력을 걸러 [EventManager.request_event()](../../game/scripts/autoload/event_manager.gd)에 넘긴다. 현재 선언 레지스트리에는 [FOUNDATION_SMOKE](../../game/data/events/system/event_foundation_smoke.tres)가 있으며 `event_started`, `event_completed`, `event_rejected`와 트랜잭션 흐름을 확인할 수 있다. 챕터별 실제 진입점과 상태·화면 연결은 [플레이 진행과 상호작용](gameplay.md)에 있다. |

## 진행 저장, 프로필과 화면용 정보

| 작업 | 확인할 요소 |
| --- | --- |
| 진행 슬롯과 시점 설정 | [SaveManager](../../game/scripts/autoload/save_manager.gd)의 `save_snapshot()`, `load_slot()`, `inspect_slot()`의 입력·결과와 `save_completed`, `save_failed`, `load_recovered`를 확인한다. 진행 파일은 `user://saves/{slot_id}/progress.json`이며 임시·백업 파일이 같은 슬롯에 놓인다. 새 저장 지점은 [save_point_registry.json](../../game/data/registries/save_point_registry.json)의 `build_flavors`, `resume_event_id`, `resume_node_id`에 연결한다. |
| 호환과 복구 | `SaveManager`가 저장 checksum·스키마와 백업을 검사한다. 통합 수첩 archive가 있는 snapshot은 저장 스키마 2를 쓰며, 기존 스키마 1을 읽을 수 있다. `design_revision`은 기획 상태 모델 개정을 나타낸다. [LoadCoordinator](../../game/scripts/systems/load_coordinator.gd)의 `load_and_install()`이 헤더 경계와 재개 지점을 확인하고 `load_installed` 또는 `load_rejected`를 발행한다. [저장 fixture](../../game/data/states/fixtures/)와 [수첩 이관 smoke](../../game/scripts/tests/notebook_migration_smoke.gd)에서 구형 입력과 이관 결과의 적용 범위를 확인한다. |
| 수면·리셋과 재개 | `GGBMain.request_sleep_transition()` 또는 `request_sleep_transition_async()`가 [ResetCoordinator](../../game/scripts/systems/reset_coordinator.gd)에 진입한다. `request_normal_reset()`, `request_broken_reset()`, `resume_pending_reset()` 및 비동기 경로에서 `reset_phase_committed`, `reset_completed`, `reset_rejected`를 확인한다. 중단된 단계, 재개 위치, 영구 지식 보존, 이중 확정 방지는 [수면 전환 검증](../d6_sleep_transition_validation.md)과 [리셋 감사](../../scripts/run_notebook_reset_process_audit.ps1)를 참고한다. |
| 데모에서 본편으로 | `SaveManager`의 `ggb/build_flavor` 설정 기본값은 `demo`다. `inspect_demo_import()`와 `import_demo_to_new_slot()`은 진행을 새 슬롯으로 옮기는 경로다. `SAVE_D5_COMPLETE`의 데모 재개 지점은 `DEMO_END_SCREEN`이다. 본편 인계는 승인된 데모 저장의 복사, 원본 유지, 충돌·손상 오류, 재개 화면을 함께 확인한다. [인계 계약](../decisions/GGB-DEC-2026-0009_데모_종료와_저장_승계.md), [화면 검증](../demo_import_ui_validation.md) |
| 슬롯 카드 표시 | [SavePresentation](../../game/scripts/systems/save_presentation.gd)의 `configure()`가 `SaveManager.save_display_committed`와 `RenderingServer.frame_post_draw`를 연결한다. bootstrap의 `begin_session()`·`end_session()` 호출과 슬롯의 `presentation.json`, `thumbnail_*.png`에 사용되는 `run_id`·표시 식별자를 확인한다. 카드 표시가 없거나 오래된 경우에도 실제 진행 복구는 `LoadCoordinator`가 맡는다. [저장·불러오기 화면 설계](../design/gui-ux-2026-10-24-save-load.md) |
| 공통 설정과 열람 위치 | [AccessibilityProfileStore](../../game/scripts/systems/accessibility_profile_store.gd)의 `load_profile()`·`save_profile()`이 `user://profile/accessibility.json`에서 배율·패턴·감소 모션·자막·볼륨·키·디스플레이를 읽고 쓴다. [NotebookViewStore](../../game/scripts/systems/notebook_view_store.gd)는 `user://profile/notebook_views` 아래의 수첩 열람 편의를 맡는다. 엔딩 완료 플래그는 [EndingMetaStore](../../game/scripts/systems/ending_meta_store.gd)의 `ending_meta.json`, 재열람 보관본은 [EndingGalleryStore](../../game/scripts/systems/ending_gallery_store.gd)의 `user://profile/ending_gallery`에 있다. |

## 변경별 검증과 빌드

| 바꾼 대상 | 실행과 확인 |
| --- | --- |
| Markdown·ID·참조·제작 대장 | 저장소 루트에서 `./scripts/validate_docs.ps1`을 실행한다. [CI](../../.github/workflows/validate-docs.yml)도 PR과 `develop`·`main` 푸시에서 같은 검사기를 실행한다. UTF-8, Markdown 로컬 링크, ID·에셋 대장, Godot `res://` 참조 등의 적용 범위는 [검증 계획](../validation_plan.md)을 본다. |
| 프로젝트 설정, `.gd`, `.tscn`, `.tres` | LFS 에셋을 받은 뒤 `./scripts/run_godot_foundation.ps1 -GodotPath 'C:/path/to/godot.exe'`를 실행한다. 격리 복사본에서 import하고 로그 오류와 기능별 PASS 마커를 검사한다. 테스트 구성과 플래그는 [로컬 러너](../../scripts/run_godot_foundation.ps1)와 [bootstrap](../../game/scripts/systems/bootstrap.gd)에 있다. |
| 저장과 로드 | `--foundation-smoke`의 [기반 테스트](../../game/scripts/tests/foundation_smoke_runner.gd)에서 트랜잭션, 백업 복구, 미래 스키마 거부를 확인한다. 변경한 경계에 따라 [데모 인계](../demo_import_validation.md), [수첩 저장 선검사](../../scripts/run_notebook_save_preflight_audit.ps1), 해당 챕터의 실패 후 재개 시나리오를 추가한다. |
| 진행과 실제 조작 | `--full-campaign-smoke`의 [캠페인 테스트](../../game/scripts/tests/full_campaign_smoke.gd)와 [완주 검증](../full_campaign_playthrough_validation.md)을 확인한다. 필요한 경로는 새 프로필에서 마우스·키보드 각각, 한국어·영어 각각으로 확인한다. 표시 변경은 실창에서 포커스 손실·복귀, 크기·DPI, 고대비·감소 모션과 무음에서의 정보 전달까지 확인한다. [Windows 입력 검증](../windows_input_playthrough_validation.md), [제품 계약](../product_contract.md) |
| 성능과 렌더링 | [기술 성능 예산](../technical_performance_budget.md)에서 대상 장치·해상도·측정 기준을 확인한다. 수첩의 입력·프레임·저장 성능은 [프로브](../../scripts/measure_notebook_performance.ps1)와 [측정 기록](../notebook_performance_validation.md)을 참고한다. |
| Windows export와 출시 | [export_presets.cfg](../../game/export_presets.cfg)의 `Windows Desktop Debug` 프리셋은 `assets/ui/design_2026_10/manifest.json`과 `data/ui/discovered_map.json`을 include하고 대화 효과 개발 미리보기를 제외한다. 엔진과 일치하는 Windows 템플릿으로 격리 프로젝트를 내보내고, 실행·저장·재개·종료와 출력 로그를 확인한다. [템플릿 일치 기준](../dev_environment.md), [릴리스 후보 러너](../../scripts/run_windows_release_candidate.ps1), [출시 기능표](../release_feature_matrix.md), [Steam 출시 계획](../steam_release_plan.md) |

`V0_DOCS`의 CI 설정, 로컬 Godot smoke, Windows 실행 증거, 제품 출시 게이트는 각각 실행 범위가 다르다. 검증 기록에는 실행한 명령, 빌드·언어·입력 방식, 결과와 재현 위치를 함께 남긴다. [구현·검증 현황](../full_game_implementation_status.md), [완성본 기준](../full_game_definition.md)
