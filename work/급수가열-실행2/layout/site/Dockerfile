# 배치도 성과품 정적 사이트. Coolify: Build Pack = Dockerfile, Base Directory = 이 폴더, Ports Exposes = 80
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html axo.html /usr/share/nginx/html/
COPY files/ /usr/share/nginx/html/files/
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1/healthz || exit 1
