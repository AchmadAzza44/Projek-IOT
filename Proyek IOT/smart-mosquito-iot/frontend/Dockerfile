FROM node:22-alpine AS builder

WORKDIR /app

ARG VITE_API_BASE_URL=""
ARG VITE_USE_MOCK_API="false"
ARG VITE_POLLING_INTERVAL_MS="2500"

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_USE_MOCK_API=$VITE_USE_MOCK_API
ENV VITE_POLLING_INTERVAL_MS=$VITE_POLLING_INTERVAL_MS

COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:1.27-alpine

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80 443
CMD ["nginx", "-g", "daemon off;"]

