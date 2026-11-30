# 깃든마켓

오픈소프트웨어플랫폼 팀 프로젝트입니다.

## 실행하기

```bash
pip install -r requirements.txt
python backend/app.py    # 저장소 맨 위 폴더에서 실행, http://localhost:5000
```

- `backend/authentication/serviceAccountKey.json`(서비스 계정 키)이 있으면 Firebase Realtime Database(`opensw-f8acb`)에 저장합니다. 예전 프로젝트의 키 파일을 그대로 복사해 넣으세요. 이 파일은 git에 올라가지 않습니다.
- 상품은 예전과 같이 `item/<상품 이름>`에 저장합니다. (`seller`, `price`, `addr`, `status`, `email`, `img_path` + 이번에 추가한 `addr_detail`, `lat`, `lng`, `description`, `commission`, `img_paths`)
- 올린 사진은 예전과 같이 `static/uploads/`에 저장합니다. (git 제외)
- 키 파일이 없으면 `backend/data/local_db.json`에 저장하고, 처음 실행할 때 예시 작품 7개를 넣어 둡니다.
- Firebase에 예시 작품을 넣으려면 `python backend/products/seed_products.py`를 한 번 실행합니다.
- 테스트: `python -m pytest backend -q`

### 상품 파트 폴더 구조

```text
backend/
├── app.py                  # Flask 앱 생성, Blueprint 등록, 팀원 정적 화면 연결
├── database.py             # DBhandler (Firebase Realtime DB / 로컬 JSON)
├── authentication/         # serviceAccountKey.json을 넣는 곳 (git에 올리지 않음)
├── products/               # 상품 파트 Blueprint
│   ├── routes.py           #   주소와 화면 연결
│   ├── product_form.py     #   등록 폼 검사, 사진 저장
│   └── seed_products.py    #   예시 작품 데이터
└── tests/test_products.py
templates/product/          # product_list · product_register · product_detail · product_result · product_not_found · market_header
static/product/
├── css/                    # product · product-list · product-register · market-header
├── js/                     # product-detail · product-register · trade-location-map
└── images/                 # product_1~5 · product-list/ · product-register/
static/uploads/             # 올린 사진 (예전 프로젝트와 같은 위치, git 제외)
```

### 상품 파트 주소

| 주소 | 내용 |
| --- | --- |
| `GET /` | 상품 목록 (`?q=` 검색, `?page=` 전체 작품 페이지) |
| `GET /products/new` | 상품 등록 폼 |
| `POST /products` | 상품 저장 → 등록 결과로 이동 |
| `GET /products/<id>` | 상품 상세 |
| `GET /products/<id>/result` | 등록 결과 |
| `GET /api/products/<id>` | 리뷰·커미션 화면이 쓰는 상품 정보(JSON) |

예전 정적 주소(`templates/product_detail.html?product=...` 등)는 새 주소로 자동 이동합니다.

| 화면 | 파일 |
| --- | --- |
| 상품 목록 | [templates/product/product_list.html](templates/product/product_list.html) |
| 상품 등록 | [templates/product/product_register.html](templates/product/product_register.html) |
| 상품 상세 | [templates/product/product_detail.html](templates/product/product_detail.html) |
| 등록 결과 | [templates/product/product_result.html](templates/product/product_result.html) |
| 리뷰 목록 | [review_list.html](review_list.html) |
| 리뷰 작성 | [review_write.html](review_write.html) |
| 리뷰 상세 | [review_detail.html](review_detail.html) |
| 회원가입 | [signup.html](signup.html) |
| 로그인 | [templates/login.html](templates/login.html) |
| 커미션 요청 | [commission_request.html](commission_request.html) |
| 룰렛 | [templates/roulette.html](templates/roulette.html) |

상품 카드를 누르면 해당 작품의 상세를 볼 수 있습니다. 상품 상세의 **리뷰** 탭에서 리뷰 목록을 보거나 바로 리뷰를 작성할 수 있고, **커미션 신청하기**로 해당 작품의 요청 화면을 엽니다.

커미션 요청을 작성한 뒤 완료 팝업을 열 수 있습니다. 룰렛을 돌리면 추첨 결과가 표시됩니다.

## 라이선스

깃든마켓 기여자가 작성한 소스 코드는 [MIT 라이선스](LICENSE)로 배포합니다. 외부 저작물에는 원저작자의 이용 조건이 적용됩니다.
