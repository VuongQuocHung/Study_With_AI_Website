FROM node:22-alpine AS build

WORKDIR /app

COPY package.json yarn.lock ./
RUN corepack enable && yarn install --frozen-lockfile

COPY . .

ARG VITE_API_BASE_URL=/ai
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

ARG VITE_BACKEND_URL=/backend
ENV VITE_BACKEND_URL=$VITE_BACKEND_URL

RUN yarn build

FROM nginx:1.27-alpine AS runtime

ENV VITE_API_BASE_URL=/ai \
    VITE_BACKEND_URL=/backend \
    NGINX_AI_PROXY_PASS= \
    NGINX_BACKEND_PROXY_PASS=

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY docker-entrypoint.d/ /docker-entrypoint.d/
RUN chmod +x /docker-entrypoint.d/*.sh
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1/ >/dev/null && wget -qO- http://127.0.0.1/runtime-config.js >/dev/null || exit 1

CMD ["nginx", "-g", "daemon off;"]
