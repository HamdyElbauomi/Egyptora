# syntax=docker/dockerfile:1
# The web app (DEV-001): Vite builds static files, nginx serves them and passes /api, /uploads and /health to
# the API, so the browser sees one origin (no CORS) exactly as in development (vite.config.ts).
# API_UPSTREAM (default http://api:8000) says where the API runs.

FROM public.ecr.aws/docker/library/node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM public.ecr.aws/nginx/nginx-unprivileged:1.27-alpine
# Links the GHCR package to the repository (its page, and access for the repository's workflows).
LABEL org.opencontainers.image.source="https://github.com/HamdyElbauomi/Egyptora"
# Alpine security fixes published after the base image was built (the CI image scan fails on fixable HIGH/CRITICAL).
USER root
RUN apk upgrade --no-cache
USER 101
ENV API_UPSTREAM=http://api:8000
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
