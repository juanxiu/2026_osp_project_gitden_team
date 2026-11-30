"""상품 파트: 목록 · 등록 · 상세 · 등록 결과.

routes.py         주소와 화면 연결 (Flask Blueprint)
product_form.py   등록 폼 검사, 사진 저장
seed_products.py  예시 작품 데이터
"""

from .routes import bp

__all__ = ["bp"]
