# 기기 배치도 — 코드 기반 성과품

`layout_site.py` 가 layout.json · equipment.json 으로 만든 정적 웹 성과품이다. 다시 만들 때는 이 폴더를 손으로 고치지 말고 스크립트를 다시 돌린다.

- `index.html` — 인터랙티브 배치도: 평면(확대·이동·레이어·기기 상세·거리 측정·순간격 치수), 입체, 일람표, 검사, 원본 다운로드
- `axo.html` — 입체 배치도 한 장 (diagram-design axonometric plan)
- `files/` — layout.dxf · layout.svg · layout.json · equipment.json · check.txt

## Coolify 로 배포

1. 이 `site/` 폴더를 Git 저장소(GitHub·GitLab·Gitea 등)에 올린다. 프로젝트 저장소 안에 둘 거면 경로를 기억해 둔다.
2. Coolify → Projects → 프로젝트 → **+ New → Resource → Private/Public Repository**.
3. **Build Pack: Dockerfile**, **Base Directory**: `site/` 폴더 경로, **Ports Exposes: 80**.
4. Domains 에 도메인을 넣고 **Deploy**. 상태 확인 주소는 `/healthz`.
5. Docker Compose 로 올리려면 Build Pack 을 **Docker Compose** 로 고르고 `docker-compose.yml` 을 쓴다.
6. 성과품을 다시 만들면 커밋·푸시 → Coolify 자동 배포(웹훅) 또는 Redeploy.

로컬 확인: `docker build -t layout-site . && docker run --rm -p 8080:80 layout-site` → http://localhost:8080
