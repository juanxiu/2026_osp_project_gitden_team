# 깃든마켓

오픈소프트웨어플랫폼 팀 프로젝트입니다. 저장소를 내려받아 `product_list.html`을 브라우저에서 열면 화면을 확인할 수 있습니다.

| 화면 | 파일 |
| --- | --- |
| 상품 목록 | [product_list.html](product_list.html) |
| 상품 등록 | [templates/product_register.html](templates/product_register.html) |
| 상품 상세 | [templates/product_detail.html](templates/product_detail.html) |
| 등록 결과 | [templates/product_result.html](templates/product_result.html) |
| 리뷰 목록 | [review_list.html](review_list.html) |
| 리뷰 작성 | [review_write.html](review_write.html) |
| 리뷰 상세 | [review_detail.html](review_detail.html) |
| 회원가입 | [signup.html](signup.html) |
| 로그인 | [templates/login.html](templates/login.html) |
| 커미션 요청 | [commission_request.html](commission_request.html) |
| 룰렛 | [templates/roulette.html](templates/roulette.html) |
| 내 방 꾸미기 | [templates/character.html](templates/character.html) |

상품 카드를 누르면 해당 작품의 상세를 볼 수 있습니다. 상품 상세의 **리뷰** 탭에서 리뷰 목록을 보거나 바로 리뷰를 작성할 수 있고, **커미션 신청하기**로 해당 작품의 요청 화면을 엽니다.

커미션 요청을 작성한 뒤 완료 팝업을 열 수 있습니다. 룰렛 당첨 팝업에서 **내 방에서 꾸미기**를 누르면 획득한 아이템을 배치하거나 치울 수 있습니다.

룰렛과 방이 같은 브라우저 저장소를 사용하도록 로컬 시연 시 저장소 루트에서 `python3 -m http.server 8000 --bind 127.0.0.1`을 실행한 뒤 [상품 목록](http://127.0.0.1:8000/product_list.html)을 엽니다. 같은 브라우저와 주소에서 다시 열면 수집한 아이템과 배치를 복원합니다.

## 라이선스

깃든마켓 기여자가 작성한 소스 코드는 [MIT 라이선스](LICENSE)로 배포합니다. 외부 저작물에는 원저작자의 이용 조건이 적용됩니다.

캐릭터 방의 배경과 캐릭터는 [팀 Figma의 방 꾸미기 레퍼런스](https://www.figma.com/design/TxCc4F90Kv4q5b0r8GB81X/gitden?node-id=607-1825)에 있는 이미지의 일부를 표시합니다.
