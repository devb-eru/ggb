# GGB 개발 요소

GGB에서 기능을 추가하거나 수정할 때 편집할 위치와 함께 바뀌는 요소를 찾는 문서다. 파일과 심볼은 저장소 기준으로 표시한다. Godot의 `res://`는 저장소의 `game/`에 해당한다. [확정한 작성 범위](../intent/ggb-development-elements.md)

| 변경하려는 작업 | 찾아볼 위치 |
| --- | --- |
| 방·이동·핫스폿, 획득·도구 사용, 퍼즐·힌트 | [플레이 진행과 상호작용](gameplay.md) |
| 사건·사용인 반응, 리셋 전후 진행, 결산·선택·엔딩 | [플레이 진행과 상호작용](gameplay.md), [실행 환경, 상태, 저장과 검증](platform.md) |
| 제목·메뉴·저장 슬롯·설정, HUD·지도·인벤토리, 대화·선택·수첩·갤러리 | [화면과 입력](interface.md) |
| 조작 방식, 포커스·입력 잠금, 배율·자막·감소 모션 | [화면과 입력](interface.md) |
| 대사·선택·사건·관찰 데이터, 콘텐츠 시트와 한국어·영어 원문 | [콘텐츠와 에셋](content-and-assets.md) |
| 배경·오브젝트·캐릭터·UI 아트, 폰트·효과, 음악·효과음, 반입·크레딧 | [콘텐츠와 에셋](content-and-assets.md) |
| 프로젝트 설정, 시작·세션 전환, 상태 경로, 저장·복구·인계 | [실행 환경, 상태, 저장과 검증](platform.md) |
| 디버그 시점 이동, smoke·CI, Windows export와 출시 검증 | [실행 환경, 상태, 저장과 검증](platform.md) |

## 기능을 변경할 때

- [ ] **호출과 연결**을 따라간다. 입력을 받는 씬·노드, 받는 함수, 이어서 호출하는 함수, 시그널 발신부와 `connect()` 또는 씬 연결을 확인한다.
- [ ] **상태와 데이터**를 확인한다. 읽는 조건, 쓰는 상태 경로와 소유자, 콘텐츠 ID와 등록 위치, 초기값, 실패·취소·리셋·재개 시의 상태를 확인한다.
- [ ] **화면과 에셋**을 확인한다. 기본·성공·실패·차단 표시, 포커스와 조작, 문구·자막·현지화, 연결된 아트·오디오·애니메이션을 확인한다. [오브젝트 인벤토리](../game_object_inventory.md), [에셋 매니페스트](../asset_manifest.md)
- [ ] **설정과 패키징**을 확인한다. 입력 맵, 프로필, 대상 빌드·콘텐츠 경계, JSON·리소스 import·export 경로 중 해당하는 것을 확인한다.
- [ ] **검증**을 선택한다. 연결과 데이터는 정적 확인과 smoke로, 실제 조작·화면·음향·재개는 해당 플레이 경로로 확인한다. [변경별 검증과 빌드](platform.md#변경별-검증과-빌드)

## 항목별 전체 목록

| 항목 | 정본 |
| --- | --- |
| 게임 규칙과 범위 | [v0.4 기획](../../ideas/md/v04/README.md), [제품 계약](../product_contract.md), [공개 데모](../demo_definition.md), [완성본](../full_game_definition.md) |
| 전체 오브젝트·제작 부품 | [오브젝트 ID 대장](../game_object_catalog.csv), [제작 오브젝트 인벤토리](../game_object_inventory.md) |
| 런타임 데이터와 ID | [데이터 계약](../data_contract.md), [상태 경로](../../game/data/states/state_path_registry.json), [런타임 레지스트리](../../game/data/registries/) |
| 원문·아트·오디오 | [제작 의뢰](../requests/), [에셋 ID 대장](../asset_manifest.csv), [제작 규격](../content_pipeline_specs.md), [현지화 계약](../localization.md) |
| 제품 기능과 증거 | [실제 구현 현황](../full_game_implementation_status.md), [검증 단계](../validation_plan.md), [출시 기능표](../release_feature_matrix.md) |
