# Dashboard image. NEXT_PUBLIC_API_URL is baked in at build time (it is a public URL, not a secret).
FROM node:22-slim AS build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
RUN npm run build

FROM node:22-slim
WORKDIR /web
ENV NODE_ENV=production
COPY --from=build /web ./
RUN chown -R node /web
USER node
EXPOSE 3000
CMD ["npm", "run", "start"]
