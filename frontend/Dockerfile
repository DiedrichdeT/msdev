# --- Stage 1: build de Vite/React-app ---
FROM node:22 AS build

WORKDIR /src

# Dependencies eerst voor betere layer-caching
COPY package.json package-lock.json* ./
RUN npm ci

COPY . .
RUN npm run build

# --- Stage 2: serveer statisch met nginx ---
FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist/ /usr/share/nginx/html/

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
