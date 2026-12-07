# 깃든마켓

오픈소프트웨어플랫폼 팀 프로젝트입니다. 회원가입, 룰렛, 내 방, 리뷰는 Flask와 Firebase Realtime Database를 사용합니다.

| 화면 | 파일 |
| --- | --- |
| 상품 목록 | [product_list.html](product_list.html) |
| 상품 등록 | [templates/product/product_register.html](templates/product/product_register.html) |
| 상품 상세 | [templates/product/product_detail.html](templates/product/product_detail.html) |
| 등록 결과 | [templates/product/product_result.html](templates/product/product_result.html) |
| 리뷰 목록 | [templates/review_list.html](templates/review_list.html) |
| 리뷰 작성 | [templates/review_write.html](templates/review_write.html) |
| 리뷰 상세 | [templates/review_detail.html](templates/review_detail.html) |
| 회원가입 | [templates/auth/signup.html](templates/auth/signup.html) |
| 로그인 | [templates/auth/login.html](templates/auth/login.html) |
| 커미션 요청 | [templates/commission_request.html](templates/commission_request.html) |
| 룰렛 | [templates/roulette.html](templates/roulette.html) |
| 내 방 꾸미기 | [templates/character.html](templates/character.html) |

상품 카드를 누르면 해당 작품의 상세를 볼 수 있습니다. 상품 상세의 **리뷰** 탭에서 리뷰 목록을 보거나 바로 리뷰를 작성할 수 있고, **커미션 신청하기**로 해당 작품의 요청 화면을 엽니다.

커미션 요청을 작성한 뒤 완료 팝업을 열 수 있습니다. 로그인하면 상품 목록이 열립니다. 신규 회원은 가입할 때 뽑기권 3장을 받고, 첫 로그인 때 상품 목록의 가입 선물 배너에서 **룰렛 돌리기**를 선택할 수 있습니다. 이후에는 상품 목록 상단의 **오늘의 룰렛**으로 들어갑니다. 룰렛을 한 번 돌리면 당첨 여부와 관계없이 1장이 차감되고, 잔액이 0장이면 추첨이 중단됩니다. 당첨 팝업에서 **내 방에서 꾸미기**를 누르면 획득한 아이템을 배치하거나 치울 수 있습니다.

## 로컬에서 실행하기

1. 저장소 루트에서 `python3 -m pip install -r requirements.txt`를 실행합니다.
2. 팀 Firebase 서비스 계정 키를 `authentication/serviceAccountKey.json`에 두거나 `GOOGLE_APPLICATION_CREDENTIALS`로 지정한 뒤 `python3 app.py`를 실행합니다.
3. [상품 목록](http://127.0.0.1:5000/)에서 회원가입 후 로그인합니다. [오늘의 룰렛](http://127.0.0.1:5000/roulette)과 [내 방](http://127.0.0.1:5000/room)은 같은 계정을 사용합니다.

운영 DB와 분리해 테스트하려면 Firebase Realtime Database 에뮬레이터를 실행한 뒤 `FIREBASE_DATABASE_EMULATOR_HOST=127.0.0.1:9000 python3 app.py`로 시작합니다. 포트는 에뮬레이터 설정에 맞추며 서비스 계정 키는 필요하지 않습니다. 배포 환경에서는 `FLASK_SECRET_KEY`를 설정합니다.

잔액, 당첨 아이템, 방 배치는 Firebase의 `user/<아이디>`에 저장합니다. 다른 브라우저에서도 같은 계정으로 로그인하면 이어집니다.

## 상품 등록 · 상세

로그인한 뒤 [상품 등록](http://127.0.0.1:5000/products/new)에서 작품을 올립니다. 판매자 ID는 로그인한 아이디로 저장됩니다.

| 주소 | 내용 |
| --- | --- |
| `GET /products/new` | 상품 등록 화면 (로그인 필요) |
| `POST /products` | 상품 저장 → 등록 결과로 이동 |
| `GET /item/<상품 이름>` | 상품 상세 |
| `GET /item/<상품 이름>/result` | 등록 결과 |
| `GET /api/products` | 등록된 상품 목록 JSON (최신순, 목록 화면 연동용) |

- 상품은 Firebase의 `item/<상품 이름>`에 저장합니다. 칸: `seller`, `price`, `addr`, `status`, `img_path`, `addr_detail`, `lat`, `lng`, `description`, `commission`, `img_paths`, `created_at`
- 같은 이름은 한 건만 저장됩니다. 동시에 등록해도 트랜잭션으로 먼저 저장한 상품을 지킵니다.
- 예시 상품 별칭(`linen`, `vase` 등)은 리뷰·커미션 화면의 예전 주소에서 쓰이므로 상품 이름으로 등록할 수 없습니다.
- 올린 사진은 긴 쪽 1200px JPEG로 줄여 Firebase의 `item_images/<사진 ID>`에 저장하고, 상품에는 `static/item-images/<사진 ID>.jpg` 주소를 적습니다. 서버가 이 주소의 사진을 Firebase에서 꺼내 보여 주므로 어느 팀원 컴퓨터에서 켜도 같은 사진이 보입니다. (리뷰·커미션 화면에서도 그대로 쓸 수 있습니다)
- 상품 목록(`/`)의 '책상 위 작은 물건'(최신순)과 '가방에 넣고 다니는 것들'(낮은 가격순)은 둘 다 Firebase의 상품 전체를 6개씩 보여 주고, 묶음마다 페이지를 따로 넘깁니다. (`?desk=2&bag=3`)
- 예전 방식(`static/uploads/…`)으로 저장되어 다른 팀원 컴퓨터에서 사진이 안 보이는 상품은, 그 사진을 올린 컴퓨터에서 `python -m routes.product_migrate`로 확인한 뒤 `python -m routes.product_migrate --apply`로 Firebase `item_images`에 옮깁니다.
- 목록 화면의 예시 작품을 Firebase에 넣으려면 `python -m routes.product_seed`를 한 번 실행합니다.
- 거래 장소 지도는 카카오맵을 씁니다. 카카오 JavaScript SDK 도메인에 `http://127.0.0.1:5000`이 등록되어 있어야 합니다.
- 테스트: `python -m unittest discover tests`

## 리뷰 사진

- 리뷰 사진도 상품 사진과 똑같이 `shrink_pictures`로 긴 쪽 1200px JPEG로 줄여 Firebase의 `item_images/<사진 ID>`에 저장하고, 리뷰의 `img_paths`에는 `static/item-images/<사진 ID>.jpg` 주소를 적습니다. 어느 팀원 컴퓨터에서 켜도 같은 사진이 보입니다.
- 예전 방식(`static/uploads/review/…`)으로 저장되어 다른 팀원 컴퓨터에서 사진이 안 보이는 리뷰는, 그 리뷰를 쓴 컴퓨터에서 `python -m routes.review_migrate`로 확인한 뒤 `python -m routes.review_migrate --apply`로 Firebase `item_images`에 옮깁니다.

## 라이선스

깃든마켓 기여자가 작성한 소스 코드는 [MIT 라이선스](LICENSE)로 배포합니다. 외부 저작물에는 원저작자의 이용 조건이 적용됩니다.

캐릭터 방의 배경과 캐릭터는 [팀 Figma의 방 꾸미기 레퍼런스](https://www.figma.com/design/TxCc4F90Kv4q5b0r8GB81X/gitden?node-id=607-1825)에 있는 이미지의 일부를 표시합니다.
