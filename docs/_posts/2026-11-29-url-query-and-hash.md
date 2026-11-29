---
layout: post
title: "URL의 쿼리 스트링(?)과 프래그먼트(#)란?"
date: 2026-11-29
categories: [Concept]
---

## Context

깃든마켓은 대학생 작가들의 핸드메이드 작품을 사고파는 마켓이다. 아직 백엔드를 붙이기 전이라, 지금은 HTML·CSS와 약간의 JavaScript로 만든 **정적 페이지**로 화면 흐름을 먼저 완성했다.

그런데 서버가 없으니 곤란한 일이 생겼다. 상품 목록에서 "린넨 스트링 파우치"를 눌렀을 때, 상세 페이지는 **어떤 상품을 눌렀는지** 어떻게 알 수 있을까? 리뷰를 등록하면 완료 팝업을 띄워야 하는데, 페이지를 새로 열어도 **팝업이 열린 상태**를 어떻게 기억할 수 있을까?

우리 팀은 이 두 가지를 모두 **URL**로 해결했다. 이 글에서는 URL의 두 부분인 쿼리 스트링(`?`)과 프래그먼트(`#`)가 무엇이고, 깃든마켓에서 어떻게 쓰고 있는지 정리한다.

<br>

## Goal

- URL이 어떤 부분으로 이루어져 있는지 이해한다.
- `?product=linen` 같은 **쿼리 스트링**으로 "어떤 데이터를 보여 줄지"를 다음 페이지에 넘긴다.
- `#review-done` 같은 **프래그먼트**로 "페이지 안의 어떤 상태를 보여 줄지"를 표시한다.
- 둘의 차이를 알고, 나중에 Flask 백엔드를 붙일 때 무엇이 달라지는지 정리한다.

<br>

## URL은 어떻게 생겼을까?

깃든마켓 상품 상세 주소를 예로 들어 보자.

```text
https://example.com/templates/product_detail.html?product=linen#reviews
\___________________/\_________________________/\_____________/\______/
     출처(origin)              경로(path)          쿼리 스트링    프래그먼트
```

| 부분 | 예시 | 하는 일 | 서버로 전송될까? |
|---|---|---|---|
| 경로 | `/templates/product_detail.html` | 어떤 **파일(페이지)** 을 열지 | O |
| 쿼리 스트링 | `?product=linen` | 그 페이지에 **어떤 값**을 넘길지 (`이름=값`, 여러 개는 `&`로 연결) | O |
| 프래그먼트 | `#reviews` | 페이지 **안의 어느 위치나 상태**를 가리킬지 | **X** (브라우저 안에서만 쓰임) |

가장 중요한 차이는 마지막 열이다. **쿼리 스트링은 서버까지 가지만, 프래그먼트는 브라우저 밖으로 나가지 않는다.** 그래서 쿼리 스트링은 "어떤 데이터를 달라"는 요청에, 프래그먼트는 "이미 받은 페이지에서 어디를 보여 줘"라는 표시에 어울린다.

<br>

## Steps

### 1. 쿼리 스트링으로 "어떤 상품인지" 넘기기

상품 목록의 카드는 모두 같은 상세 페이지로 연결되지만, 뒤에 붙는 값이 다르다.

```html
<!-- product_list.html -->
<a class="catalog-product" href="templates/product_detail.html?product=linen">...</a>
<a class="catalog-product" href="templates/product_detail.html?product=vase">...</a>
<a class="catalog-product" href="templates/product_detail.html?product=bookmark">...</a>
```

상세 페이지 파일은 `product_detail.html` 하나뿐이다. 상품마다 파일을 만드는 대신, `?product=` 뒤의 값만 바꿔서 **같은 틀에 다른 내용**을 채운다.

### 2. 받은 페이지에서 쿼리 스트링 읽기: `URLSearchParams`

상세 페이지에서는 JavaScript로 주소의 `?` 뒷부분을 읽는다.

```js
// static/js/product-preview.js
const requestedProduct = new URLSearchParams(window.location.search).get("product");
const productId = requestedProduct ?? "flower-keyring";

if (!Object.hasOwn(products, productId)) {
  window.location.replace("product_not_found.html");
  return;
}
const product = products[productId];
```

- `window.location.search`는 현재 주소의 `?product=linen` 부분이다.
- `URLSearchParams`가 이 글자를 `이름 → 값` 형태로 나눠 주고, `.get("product")`를 쓰면 `"linen"`이 나온다. 값이 없으면 `null`이다.
- `??`는 값이 없을 때 쓸 기본값이다. 주소에 `?product=`가 없으면 대표 작품인 뜨개 꽃 키링을 보여 준다.
- 목록에 없는 값(예: `?product=abc`)이 들어오면 "작품을 찾을 수 없어요" 페이지로 보낸다. 사용자가 주소를 직접 고칠 수 있으니 **들어온 값을 그대로 믿지 않는 것**이 중요하다.

### 3. 다음 페이지로 같은 값을 이어 주기

상세 페이지에서 "커미션 신청하기"를 누르면, 요청 화면도 같은 상품을 알아야 한다. 그래서 링크의 쿼리 스트링을 현재 상품으로 바꿔 준다.

```js
// static/js/product-preview.js
for (const link of document.querySelectorAll("[data-product-link]")) {
  const url = new URL(link.href);
  url.searchParams.set("product", productId);
  link.href = url.href;
}
```

- `new URL(link.href)`로 링크 주소를 다루기 쉬운 객체로 만든다.
- `searchParams.set("product", productId)`는 `product` 값이 있으면 바꾸고, 없으면 새로 붙인다.
- 결과적으로 린넨 파우치 상세에서 누르면 `commission_request.html?product=linen`으로 이동한다. 서버나 저장소 없이도 **목록 → 상세 → 커미션 요청**까지 "어떤 작품인지"가 계속 전달된다.

### 4. 프래그먼트로 "페이지 안의 상태" 표시하기: CSS `:target`

리뷰 작성 화면의 완료 팝업과 나가기 확인 팝업은 JavaScript 없이 CSS만으로 열린다. 핵심은 `:target` 선택자다.

```html
<!-- review_write.html -->
<a href="#leave-confirm" class="btn">취소</a>

<div class="modal" id="leave-confirm" role="dialog" aria-modal="true">
  <div class="modal-box">
    ...
    <a href="#" class="pill">계속 작성하기</a>
  </div>
</div>
```

```css
/* css/review.css */
.review-page .modal { display: none; /* 평소에는 숨김 */ }
.review-page .modal:target { display: flex; /* 주소가 #leave-confirm일 때만 보임 */ }
```

- `:target`은 **주소의 `#` 뒤 이름과 `id`가 같은 요소**를 가리키는 CSS 선택자다.
- "취소"를 누르면 주소 끝에 `#leave-confirm`이 붙고, `id="leave-confirm"`인 팝업이 `:target`이 되어 나타난다.
- "계속 작성하기"는 `href="#"`라서 `#leave-confirm`이 지워지고, 팝업은 다시 숨는다.
- 리뷰 등록 폼은 `action="review_write.html#review-done"`으로 되어 있다. 그래서 제출하면 같은 페이지가 `#review-done`을 달고 열리면서 완료 팝업이 뜬다.

### 5. 프래그먼트 바뀜을 JavaScript로 감지하기: `hashchange`

CSS만으로 부족할 때는 JavaScript에서 `#` 값을 읽는다. 리뷰 목록에서 "작품 보러 가기"를 눌러 상품 상세로 가면, 상세 정보 탭이 아니라 **리뷰 탭**이 바로 열려 있어야 한다. 그래서 링크를 `product_detail.html#reviews`로 만들었다.

```js
// static/js/product-preview.js
const showReviewTab = () => {
  if (window.location.hash === "#reviews") {
    document.querySelector("#tab-review").checked = true;
  }
};
showReviewTab();
window.addEventListener("hashchange", showReviewTab);
```

- `window.location.hash`는 현재 주소의 `#reviews` 부분이다.
- 페이지를 처음 열 때 한 번 확인하고, 이후 `#`만 바뀔 때도 `hashchange` 이벤트로 다시 확인한다.
- 프래그먼트만 바뀌면 **페이지를 새로 불러오지 않는다.** 그래서 탭 전환처럼 같은 페이지 안의 상태를 바꿀 때 가볍게 쓸 수 있다.
- 이 링크에도 3단계의 `data-product-link`가 붙어 있다. 그래서 실제 주소는 `product_detail.html?product=flower-keyring#reviews`가 된다. **`?`로 어떤 작품인지, `#`로 어떤 탭인지**를 한 주소에 함께 담은 셈이다.

<br>

## Result

| 하고 싶은 일 | 사용한 것 | 깃든마켓 예시 |
|---|---|---|
| 같은 틀의 페이지에 다른 데이터 보여 주기 | 쿼리 스트링 `?` | `product_detail.html?product=linen` |
| 다음 페이지로 값 이어 주기 | `URL.searchParams.set()` | 상세 → `commission_request.html?product=linen` |
| JavaScript 없이 팝업 열고 닫기 | 프래그먼트 `#` + CSS `:target` | `review_write.html#review-done` |
| 들어오자마자 특정 탭 열기 | 프래그먼트 `#` + `hashchange` | `product_detail.html#reviews` |

![상품 목록에서 린넨 파우치를 눌러 ?product=linen으로 열린 상세 화면]({{ "/assets/url-state/01-query-detail.png" | relative_url }})

![주소 끝이 #review-done일 때 열린 리뷰 등록 완료 팝업]({{ "/assets/url-state/02-hash-modal.png" | relative_url }})

주소창만 보고도 지금 어떤 상품의 어떤 상태인지 알 수 있다. 또 그 주소를 복사해 팀원에게 보내면 **똑같은 화면**이 열린다. 서버 없이도 화면 흐름을 시연하고 검토할 수 있었던 이유다.

<br>

## 백엔드를 붙이면 무엇이 달라질까?

곧 Flask로 백엔드를 구현할 예정이라, 이 개념이 어떻게 이어지는지도 정리해 두었다.

- **쿼리 스트링은 서버가 읽을 수 있다.** 지금은 JavaScript가 `URLSearchParams`로 읽지만, Flask에서는 `request.args.get("product")`로 같은 값을 읽는다. 리뷰 목록의 `?page=2`처럼 페이지 번호도 이렇게 넘긴다.
- **"무엇을 보여 줄지"는 경로로 옮길 수도 있다.** 수업 자료처럼 `/view_detail/<name>`으로 만들면 `?product=` 대신 주소의 경로 자체가 상품을 가리킨다. 이때 상품 데이터는 JavaScript 객체가 아니라 데이터베이스에서 꺼낸다.
- **프래그먼트는 그대로 브라우저 몫이다.** `#review-done`, `#reviews`는 서버로 가지 않는다. 그래서 백엔드를 붙여도 팝업과 탭 코드는 바꾸지 않아도 된다. 대신 "리뷰가 실제로 저장됐는지"처럼 서버가 판단해야 하는 일은 `#`만으로 표시하면 안 된다.

<br>

## What I learned

처음에는 URL을 "페이지 주소" 정도로만 생각했다. 그런데 `?`와 `#`을 나눠 보니 URL은 **화면의 상태를 담는 그릇**이었다. 쿼리 스트링은 "어떤 데이터를 보여 줄지", 프래그먼트는 "그 페이지 안에서 무엇을 보여 줄지"를 맡는다. 이 둘을 구분하면 상태를 어디에 담을지 쉽게 정할 수 있다.

특히 "프래그먼트는 서버로 가지 않는다"는 한 줄이 가장 중요했다. 이 차이를 알고 나니 백엔드를 붙일 때 바꿔야 할 부분(쿼리 스트링, 경로)과 그대로 둘 부분(프래그먼트)이 미리 보였다.

<br>

## References

- [MDN – URL의 구조 (What is a URL?)](https://developer.mozilla.org/docs/Learn/Common_questions/What_is_a_URL)
- [MDN – URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams)
- [MDN – :target](https://developer.mozilla.org/en-US/docs/Web/CSS/:target)
- [MDN – Window: hashchange event](https://developer.mozilla.org/en-US/docs/Web/API/Window/hashchange_event)
- [Flask 공식 문서 – The Request Object (`request.args`)](https://flask.palletsprojects.com/en/stable/quickstart/#the-request-object)
- 깃든마켓 팀 저장소: [juanxiu/2026_osp_project_gitden_team](https://github.com/juanxiu/2026_osp_project_gitden_team)
