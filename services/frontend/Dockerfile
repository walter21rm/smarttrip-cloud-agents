FROM node:22.14.0-alpine AS build

WORKDIR /src
COPY services/frontend/package.json services/frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY services/frontend/ ./
RUN npm run build

FROM nginx:1.27.4-alpine AS runtime

COPY services/frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --link --from=build /src/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
