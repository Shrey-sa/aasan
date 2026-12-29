# Used by "make check" and "make contracts". The source code is mounted, not copied.
FROM node:24-trixie-slim
WORKDIR /repo
COPY package.json package-lock.json ./
COPY packages/contracts/package.json packages/contracts/
RUN npm ci --ignore-scripts --no-audit --no-fund
USER node
