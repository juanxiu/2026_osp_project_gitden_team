"""예전 방식으로 저장된 리뷰 사진을 Firebase로 옮긴다. (리뷰 파트)

예전에는 리뷰 사진을 그 컴퓨터의 static/uploads/review/ 폴더에 파일로 저장했다.
그래서 리뷰를 쓴 사람의 컴퓨터에서만 사진이 보이고, 다른 팀원 컴퓨터에서는 깨졌다.
이 스크립트는 이 컴퓨터에 남아 있는 리뷰 사진을 지금 방식(상품 사진과 같은 Firebase item_images)으로 옮기고,
리뷰의 img_paths를 새 주소(static/item-images/<사진 ID>.jpg)로 바꾼다.

저장소 맨 위에서:

    python -m routes.review_migrate           # 바뀔 내용만 보여 줌 (Firebase는 그대로)
    python -m routes.review_migrate --apply   # 실제로 옮김

- 사진 파일이 이 컴퓨터에 없는 리뷰는 건드리지 않고 목록만 보여 준다.
  그 리뷰를 쓴 팀원이 자기 컴퓨터에서 같은 명령을 실행하면 된다.
- 이미 Firebase 방식(static/item-images/…)인 사진은 그대로 둔다.
"""

import os
import sys

from routes.product_form import shrink_pictures

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")


class _LocalPicture:
    """업로드 파일처럼 보이게 하는 감싸개 (stream, filename)"""

    def __init__(self, path):
        self.filename = os.path.basename(path)
        self.stream = open(path, "rb")


def _local_upload(path, static_dir):
    """옮겨야 하는 예전 사진이면 이 컴퓨터의 파일 경로를, 아니면 None을 돌려준다."""
    if not isinstance(path, str):
        return None
    relative = path.lstrip("/").removeprefix("static/")
    if not relative.startswith("uploads/"):
        return None  # 이미 item-images/… 이거나 저장소에 들어 있는 사진
    return os.path.join(static_dir, *relative.split("/"))


def plan(reviews, static_dir=STATIC_DIR):
    """리뷰마다 옮길 수 있는지 살펴서 (옮길 리뷰, 사진 파일이 없는 리뷰) 목록을 돌려준다."""
    ready, missing = [], []
    for review_id, review in reviews:
        paths = list(review.get("img_paths") or [])
        files = {path: _local_upload(path, static_dir) for path in paths}
        old = [path for path, file in files.items() if file]
        if not old:
            continue
        absent = [path for path in old if not os.path.isfile(files[path])]
        if absent:
            missing.append((review_id, review, absent))
        else:
            ready.append((review_id, review, paths, files))
    return ready, missing


def migrate(db, apply=False, static_dir=STATIC_DIR, out=print):
    ready, missing = plan(db.get_reviews(), static_dir)
    for review_id, review, paths, files in ready:
        old = [path for path in paths if files[path]]
        label = f"{review.get('product_id', '')} · {review.get('title', '')} ({review.get('user_id', '')})"
        out(f"{'옮김' if apply else '옮길 예정'}: {label} 사진 {len(old)}장")
        if not apply:
            continue
        pictures = [_LocalPicture(files[path]) for path in old]
        try:
            images, new_paths = shrink_pictures(pictures)
        finally:
            for picture in pictures:
                picture.stream.close()
        replaced = dict(zip(old, new_paths))
        db.insert_item_images(images)
        db.update_review_photos(review_id, [replaced.get(path, path) for path in paths])
    for review_id, review, absent in missing:
        out(f"이 컴퓨터에 사진 파일이 없음: {review.get('title', review_id)} ({review.get('user_id', '')}) "
            f"→ 리뷰를 쓴 팀원이 실행해야 해요")
    if not ready and not missing:
        out("옮길 예전 리뷰 사진이 없어요.")
    elif ready and not apply:
        out("실제로 옮기려면: python -m routes.review_migrate --apply")
    return ready, missing


if __name__ == "__main__":
    from review_db import ReviewDB

    migrate(ReviewDB(), apply="--apply" in sys.argv[1:])
