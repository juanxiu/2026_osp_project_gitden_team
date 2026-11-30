# Firebase 키 넣는 곳

예전 프로젝트(`osp_tp/2026_osp_project_gitden/authentication`)의 `serviceAccountKey.json`을
이 폴더에 그대로 복사하면 Firebase(`opensw-f8acb`)에 연결된다.

- 파일 이름: `serviceAccountKey.json`
- 이 파일은 `.gitignore`에 들어 있어 GitHub에 올라가지 않는다. 절대 커밋하지 않는다.
- 파일이 없으면 서버는 `backend/data/local_db.json`에 저장한다.
